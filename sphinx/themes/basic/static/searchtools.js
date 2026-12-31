/*
 * Sphinx JavaScript utilities for the full-text search.
 */
"use strict";

/**
 * Simple result scoring code.
 */
if (typeof Scorer === "undefined") {
  var Scorer = {
    // Implement the following function to further tweak the score for each result
    // The function takes a result array [docname, title, anchor, descr, score, filename]
    // and returns the new score.
    /*
    score: result => {
      const [docname, title, anchor, descr, score, filename, kind] = result
      return score
    },
    */

    // query matches the full name of an object
    objNameMatch: 11,
    // or matches in the last dotted part of the object name
    objPartialMatch: 6,
    // Additive scores depending on the priority of the object
    objPrio: {
      0: 15, // used to be importantResults
      1: 5, // used to be objectResults
      2: -5, // used to be unimportantResults
    },
    //  Used when the priority is not in the mapping.
    objPrioDefault: 0,

    // query found in title
    title: 15,
    partialTitle: 7,
    // query found in terms
    term: 5,
    partialTerm: 2,
  };
}

// Global search result kind enum, used by themes to style search results.
// prettier-ignore
class SearchResultKind {
  static get index() { return "index"; }
  static get object() { return "object"; }
  static get text() { return "text"; }
  static get title() { return "title"; }
}

// Global search option enum. The values are the names of the checkboxes in
// searchoptions.html, and so also the names in the address of the page.
// prettier-ignore
class SearchOption {
  static get regex() { return "regex"; }
  static get wholeWord() { return "word"; }
  static get caseSensitive() { return "case"; }
  static get stemmer() { return "stemmer"; }
}

/**
 * Global record of the search options that are on. These are the values for a
 * new search. The search page changes them to those that the reader has set, or
 * else to the values in its address.
 */
var SearchOptions = {
  [SearchOption.regex]: false,
  [SearchOption.wholeWord]: false,
  [SearchOption.caseSensitive]: false,
  [SearchOption.stemmer]: true,
};

// A copy of the first values, for options that are not in the address.
const _defaultSearchOptions = { ...SearchOptions };

const _removeChildren = (element) => {
  while (element && element.lastChild) element.removeChild(element.lastChild);
};

/**
 * See https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Regular_Expressions#escaping
 */
const _escapeRegExp = (string) =>
  string.replace(/[.*+\-?^${}()|[\]\\]/g, "\\$&"); // $& means the whole matched string

// A search of the full text that takes longer is stopped.
const _TEXT_SEARCH_TIMEOUT_MS = 3000;
// An exact search shows this many results at first, and for each "Show More".
const _TEXT_SEARCH_BATCH_SIZE = 100;
// The keyboard goes through this many matches, and then only through the results.
const _TEXT_SEARCH_MAX_MATCHES = 2000;

/**
 * Search the full text. This runs in a worker, which is separate from the
 * page: the page still reacts during a slow search, and can stop it.
 *
 * The worker is made from the source text of this function. So it must not use
 * anything from outside, except _escapeRegExp, which is given to it.
 *
 * 1. The page sends { query, options, text, docnames, titles, maxMatches }.
 *    text is the full text of all documents. After maxMatches matches, only one
 *    is located in each section, but all sections are still found.
 * 2. The worker answers { isStarted: true } when it has received them.
 * 3. The worker answers { progress } during the search, from 0 to 1.
 * 4. The worker answers { isInvalid, hits } when it has finished.
 */
const _textSearchWorker = (escapeRegExp) => {
  // The characters of words in all languages: letters, accents, digits and "_".
  // "_" is not at an end, so that "-" next to them, as in "[\w-z]", is no range.
  const wordChars = "\\p{L}_\\p{M}\\p{N}";
  const word = `[${wordChars}]`;
  // The part of a text to show for a result, in characters.
  const summaryBefore = 120;
  const summaryLength = 240;
  // The text in a link, for the page to find a match again, in characters.
  const maxMatchLength = 100;
  const contextLength = 30;
  // Tell the progress this many times, because every message takes some time.
  const progressSteps = 50;

  /**
   * Adapt a typed regular expression to the "u" flag of JavaScript:
   * 1. "\w" and "\b" know the letters of all languages, and not only a-z.
   * 2. "\" is allowed before all punctuation, as in "\-" or "\,".
   */
  const adaptRegExp = (pattern) => {
    // Inside "[...]", some of these have another meaning or are not allowed.
    let isInBrackets = false;
    // Go through every "\" with the character after it, and every "[" and "]".
    return pattern.replace(/\\[^]|[[\]]/g, (token) => {
      if (token === "[" || token === "]") isInBrackets = token === "[";
      else if (token === "\\w") return isInBrackets ? wordChars : word;
      else if (token === "\\W" && !isInBrackets) return `[^${wordChars}]`;
      else if (token === "\\b" && !isInBrackets)
        return `(?:(?<=${word})(?!${word})|(?<!${word})(?=${word}))`;
      else if (token === "\\B" && !isInBrackets)
        return `(?:(?<=${word})(?=${word})|(?<!${word})(?!${word}))`;
      else if (/^\\[ !"#%&',\-:;<=>@_`~]$/.test(token))
        // Remove the "\", except from "\-" in "[...]", where "-" is a range.
        return isInBrackets && token === "\\-" ? token : token[1];
      return token;
    });
  };

  /**
   * Make the regular expression that finds the query. If isRegex is true, the
   * query is a regular expression itself, and a mistake in it is an error.
   */
  const makePattern = (query, isRegex, options) => {
    // The query and the stored text both keep their uppercase letters.
    // "i" ignores the difference between uppercase and lowercase letters.
    // "g" finds all matches in a text, and not only the first one.
    // "u" is needed for "\p", which knows the letters of all languages.
    const flags = options.isCaseSensitive ? "gu" : "giu";
    let pattern;
    if (isRegex) {
      pattern = adaptRegExp(query);
      // Check it alone, because "a)|(b" would be valid in the brackets below.
      new RegExp(pattern, flags);
    } else {
      // Characters such as "." and "(" have no special meaning here. With the
      // "u" flag, "-" must not be escaped.
      pattern = escapeRegExp(query).replaceAll("\\-", "-");
    }
    if (options.isWholeWord) {
      // Do not start or end inside a word: at least one of the two characters
      // at each end of the match, outside and inside it, is not part of a word.
      const start = `(?:(?<!${word})|(?!${word}))`;
      const end = `(?:(?!${word})|(?<!${word}))`;
      pattern = `${start}(?:${pattern})${end}`;
    }
    return new RegExp(pattern, flags);
  };

  /**
   * Return the first match in a text, or null. A match without any characters
   * does not count: "x*" finds one in every text.
   */
  const findMatch = (pattern, text) => {
    for (const match of text.matchAll(pattern)) if (match[0]) return match;
    return null;
  };

  /**
   * Split the part of a text from start to end into [piece, isMatch] pairs.
   */
  const splitMatches = (pattern, text, start = 0, end = text.length) => {
    const pieces = [];
    // Everything before this position is done.
    let position = start;
    // Search the whole text, because "^" or a whole word depends on what is
    // before and after the part.
    for (const match of text.matchAll(pattern)) {
      // the piece of the match that is inside the part
      const from = Math.max(match.index, start);
      const to = Math.min(match.index + match[0].length, end);
      if (from >= to) continue;
      // the text between the last match and this one
      pieces.push([text.slice(position, from), false]);
      pieces.push([text.slice(from, to), true]);
      position = to;
    }
    // the text after the last match
    pieces.push([text.slice(position, end), false]);
    return pieces;
  };

  /**
   * Return the pieces of the text around its first match.
   */
  const summarize = (pattern, text) => {
    // There is no match if only the heading matches. Then start at 0.
    const position = findMatch(pattern, text)?.index ?? 0;
    const start = Math.max(position - summaryBefore, 0);
    const end = start + summaryLength;
    return [
      [start > 0 ? "..." : "", false],
      ...splitMatches(pattern, text, start, end),
      [end < text.length ? "..." : "", false],
    ];
  };

  /**
   * Return the text of the page in a block. If the block is translated, this is
   * the translated text, and the original text follows.
   */
  const blockTexts = (block) => (Array.isArray(block) ? block : [block]);

  /**
   * Return what the page needs to find a match again: some text before it, the
   * match, and some text after it. A long match is cut, to keep the link short.
   * If the same text is in the section before, its number follows. For this,
   * previousText has the text of the blocks before this one, as the page joins it.
   */
  const locate = (text, start, length, previousText) => {
    // Split into whole characters, because an emoji has two parts.
    const matched = [...text.slice(start, start + length)];
    const before = text.slice(Math.max(start - 2 * contextLength, 0), start);
    const isCut = matched.length > maxMatchLength;
    const end = start + length;
    const after = isCut ? "" : text.slice(end, end + 2 * contextLength);
    const place = [
      [...before].slice(-contextLength).join(""),
      matched.slice(0, maxMatchLength).join(""),
      [...after].slice(0, contextLength).join(""),
    ];
    const context = place.join("");
    // A translation can be empty, and then there is nothing to highlight.
    if (!context) return place;
    const textBefore =
      previousText
      + text.slice(0, start - place[0].length + context.length - 1);
    let count = 0;
    for (let i = -1; (i = textBefore.indexOf(context, i + 1)) !== -1; ) count++;
    return count ? [...place, String(count)] : place;
  };

  /**
   * Search the blocks of a section. Return the first block with a match, and the
   * places of all matches up to a limit, or null if there is no match.
   */
  const searchBlocks = (pattern, blocks, limit) => {
    const places = [];
    let previousText = "";
    let first = null;
    for (const [blockIndex, block] of blocks.entries()) {
      const [text, original = ""] = blockTexts(block);
      let isFound = false;
      for (const match of text.matchAll(pattern)) {
        // An empty match does not count, see findMatch.
        if (!match[0]) continue;
        isFound = true;
        first ??= { blockIndex, isOriginal: false };
        places.push(locate(text, match.index, match[0].length, previousText));
        if (places.length >= limit) return { ...first, places };
      }
      // The original text is only used if the translated text has no match. The
      // page does not show it, so the place is the whole translated text.
      if (!isFound && findMatch(pattern, original)) {
        first ??= { blockIndex, isOriginal: true };
        places.push(locate(text, 0, text.length, previousText));
        if (places.length >= limit) return { ...first, places };
      }
      previousText += `${text} `;
    }
    return first && { ...first, places };
  };

  /**
   * Find the sections with text that matches the pattern.
   */
  const findSections = (pattern, { text, docnames, titles, maxMatches }) => {
    const hits = [];
    let matchCount = 0;
    const step = Math.ceil(docnames.length / progressSteps);
    docnames.forEach((docName, file) => {
      if (file % step === 0)
        self.postMessage({ progress: file / docnames.length });
      // A section is [anchor, heading, block, block, ...], see _collect_sections.
      const sections = text[docName] || [];
      sections.forEach(([anchor, ...blocks], sectionIndex) => {
        // A section is listed once, for its first block with a match.
        const limit = Math.max(maxMatches - matchCount, 1);
        const found = searchBlocks(pattern, blocks, limit);
        if (!found) return;
        const { blockIndex, isOriginal, places } = found;
        matchCount += places.length;

        // The first section is the page, and the first block is the heading.
        const isPage = sectionIndex === 0;
        const isHeading = blockIndex === 0;
        const pageTitle = titles[file];
        const heading = blockTexts(blocks[0])[0];
        const title = isPage ? pageTitle : `${pageTitle} > ${heading}`;
        // Below a heading that matches, show the text that follows it. But the
        // page does not have the original text, so always show that.
        let shownText = blockTexts(blocks[blockIndex])[isOriginal ? 1 : 0];
        if (isHeading && !isOriginal)
          shownText = blockTexts(blocks[1] || "")[0];
        hits.push({
          file,
          title,
          anchor: isPage ? "" : `#${anchor}`,
          isPage,
          isHeading,
          isOriginal,
          places,
          titlePieces: splitMatches(pattern, title),
          textPieces: summarize(pattern, shownText),
        });
      });
    });
    return hits;
  };

  self.onmessage = ({ data }) => {
    self.postMessage({ isStarted: true });
    const { query, options } = data;
    let pattern;
    let isInvalid = false;
    try {
      pattern = makePattern(query, options.isRegex, options);
    } catch {
      // The regular expression has a mistake, such as "(" without ")".
      // Search the text as it was typed.
      isInvalid = true;
      pattern = makePattern(query, false, options);
    }
    self.postMessage({ isInvalid, hits: findSections(pattern, data) });
  };
};

const _escapeHTML = (text) => {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&apos;");
};

/**
 * Return the address to download a page, and the address for links to it.
 */
const _pageUrls = (docName) => {
  const docBuilder = DOCUMENTATION_OPTIONS.BUILDER;
  const docFileSuffix = DOCUMENTATION_OPTIONS.FILE_SUFFIX;
  const docLinkSuffix = DOCUMENTATION_OPTIONS.LINK_SUFFIX;
  const contentRoot = document.documentElement.dataset.content_root;

  let requestUrl;
  let linkUrl;
  if (docBuilder === "dirhtml") {
    // dirhtml builder
    let dirname = docName + "/";
    if (dirname.match(/\/index\/$/))
      dirname = dirname.substring(0, dirname.length - 6);
    else if (dirname === "index/") dirname = "";
    requestUrl = contentRoot + dirname;
    linkUrl = requestUrl;
  } else {
    // normal html builders
    requestUrl = contentRoot + docName + docFileSuffix;
    linkUrl = docName + docLinkSuffix;
  }
  return [requestUrl, linkUrl];
};

/**
 * Return the links to the matches of a result. Only an exact search knows them.
 */
const _matchLinks = ([docName, , anchor, , , , , found]) => {
  const [, linkUrl] = _pageUrls(docName);
  // SPHINX_HIGHLIGHT_ENABLED is set in sphinx_highlight.js
  if (!found || !SPHINX_HIGHLIGHT_ENABLED) return [linkUrl + anchor];
  // The page highlights the match, see SphinxHighlight.showFoundText.
  return found.places.map((place) => {
    const params = new URLSearchParams(place.map((text) => ["found", text]));
    return `${linkUrl}?${params}${anchor}`;
  });
};

const _displayItem = (item, searchTerms, highlightTerms) => {
  const showSearchSummary = DOCUMENTATION_OPTIONS.SHOW_SEARCH_SUMMARY;

  // Only results of an exact search have found, see makeTextResults.
  const [docName, title, anchor, descr, score, _filename, kind, found] = item;

  let listItem = document.createElement("li");
  // Add a class representing the item's type:
  // can be used by a theme's CSS selector for styling
  // See SearchResultKind for the class names.
  listItem.classList.add(`kind-${kind}`);
  const [requestUrl] = _pageUrls(docName);
  let linkEl = listItem.appendChild(document.createElement("a"));
  linkEl.href = _matchLinks(item)[0];
  linkEl.dataset.score = score;
  linkEl.innerHTML = _escapeHTML(title);
  if (descr) {
    listItem.appendChild(document.createElement("span")).innerHTML =
      ` (${_escapeHTML(descr)})`;
    // highlight search terms in the description
    if (SPHINX_HIGHLIGHT_ENABLED)
      // SPHINX_HIGHLIGHT_ENABLED is set in sphinx_highlight.js
      highlightTerms.forEach((term) =>
        _highlightText(listItem, term, "highlighted"),
      );
  } else if (found) {
    // The text is already known, so the page is not downloaded for it.
    linkEl.replaceChildren(...Search.makeHighlights(found.titlePieces));
    if (showSearchSummary) {
      const summary = listItem.appendChild(document.createElement("p"));
      summary.classList.add("context");
      summary.append(...Search.makeHighlights(found.textPieces));
    }
  } else if (showSearchSummary)
    fetch(requestUrl)
      .then((responseData) => responseData.text())
      .then((data) => {
        if (data)
          listItem.appendChild(
            Search.makeSearchSummary(data, searchTerms, anchor),
          );
        // highlight search terms in the summary
        if (SPHINX_HIGHLIGHT_ENABLED)
          // SPHINX_HIGHLIGHT_ENABLED is set in sphinx_highlight.js
          highlightTerms.forEach((term) =>
            _highlightText(listItem, term, "highlighted"),
          );
      });
  Search.output.appendChild(listItem);
};
/**
 * Return the status of an exact search, which lists each section with a match.
 */
const _textSearchStatus = (resultCount, pageCount) => {
  if (resultCount === 1) return _("Search finished, found one result.");
  return Documentation.ngettext(
    "Search finished, found ${resultCount} results on one page.",
    "Search finished, found ${resultCount} results on ${pageCount} pages.",
    pageCount,
  )
    .replace("${resultCount}", resultCount)
    .replace("${pageCount}", pageCount);
};
// Only an exact search has a pageCount.
const _finishSearch = (resultCount, pageCount = null) => {
  Search.stopPulse();
  Search.hideProgress();
  Search.title.innerText = _("Search Results");
  if (!resultCount)
    Search.status.innerText = Documentation.gettext(
      "Your search did not match any documents. Please make sure that all words are spelled correctly and that you've selected enough categories.",
    );
  else if (pageCount !== null)
    Search.status.innerText = _textSearchStatus(resultCount, pageCount);
  else
    Search.status.innerText = Documentation.ngettext(
      "Search finished, found one page matching the search query.",
      "Search finished, found ${resultCount} pages matching the search query.",
      resultCount,
    ).replace("${resultCount}", resultCount);
};
const _displayNextItem = (
  results,
  resultCount,
  searchTerms,
  highlightTerms,
) => {
  // results left, load the summary and display it
  // this is intended to be dynamic (don't sub resultsCount)
  if (results.length) {
    _displayItem(results.pop(), searchTerms, highlightTerms);
    const shownCount = resultCount - results.length;
    Search.showProgress(shownCount / resultCount);
    setTimeout(
      () => _displayNextItem(results, resultCount, searchTerms, highlightTerms),
      5,
    );
  }
  // search finished, update title and status message
  else _finishSearch(resultCount);
};
// Helper function used by query() to order search results.
// Each input is an array of [docname, title, anchor, descr, score, filename, kind].
// Order the results by score (in opposite order of appearance, since the
// `_displayNextItem` function uses pop() to retrieve items) and then alphabetically.
const _orderResultsByScoreThenName = (a, b) => {
  const leftScore = a[4];
  const rightScore = b[4];
  if (leftScore === rightScore) {
    // same score: sort alphabetically
    const leftTitle = a[1].toLowerCase();
    const rightTitle = b[1].toLowerCase();
    if (leftTitle === rightTitle) return 0;
    return leftTitle > rightTitle ? -1 : 1; // inverted is intentional
  }
  return leftScore > rightScore ? 1 : -1;
};

/**
 * Default splitQuery function. Can be overridden in ``sphinx.search`` with a
 * custom function per language.
 *
 * The regular expression works by splitting the string on consecutive characters
 * that are not Unicode letters, numbers, underscores, or emoji characters.
 * This is the same as ``\W+`` in Python, preserving the surrogate pair area.
 */
if (typeof splitQuery === "undefined") {
  var splitQuery = (query) =>
    query
      .split(/[^\p{Letter}\p{Number}_\p{Emoji_Presentation}]+/gu)
      .filter((term) => term); // remove remaining empty strings
}

/**
 * Search Module
 */
const Search = {
  _index: null,
  // The full text of all documents, or null if it is not loaded.
  _text: null,
  // The current search cannot start before the text is loaded.
  _waits_for_text: false,
  // The options of the current search. A checkbox that is clicked while the
  // files are loading only changes SearchOptions, for the next search.
  _options: { ..._defaultSearchOptions },
  _queued_query: null,
  _pulse_status: -1,

  htmlToText: (htmlString, anchor) => {
    const htmlElement = new DOMParser().parseFromString(
      htmlString,
      "text/html",
    );
    for (const removalQuery of [".headerlink", "script", "style"]) {
      htmlElement.querySelectorAll(removalQuery).forEach((el) => {
        el.remove();
      });
    }
    if (anchor) {
      const anchorContent = htmlElement.querySelector(
        `[role="main"] ${anchor}`,
      );
      if (anchorContent) return anchorContent.textContent;

      console.warn(
        `Anchored content block not found. Sphinx search tries to obtain it via DOM query '[role=main] ${anchor}'. Check your theme or template.`,
      );
    }

    // if anchor not specified or not found, fall back to main content
    const docContent = htmlElement.querySelector('[role="main"]');
    if (docContent) return docContent.textContent;

    console.warn(
      "Content block not found. Sphinx search tries to obtain it via DOM query '[role=main]'. Check your theme or template.",
    );
    return "";
  },

  init: () => {
    // The site can turn the stemmer off with html_search_stemmer in conf.py.
    _defaultSearchOptions[SearchOption.stemmer] =
      DOCUMENTATION_OPTIONS.SEARCH_STEMMER ?? true;
    // Get the query, and set the options and checkboxes.
    const query = Search.readAddress();
    // Keep the options up to date when a checkbox is clicked.
    Search.watchOptions();
    // The Back button can show this page with a text that was changed after its
    // search, so set it again. If the options are new, search again with them.
    window.addEventListener("pageshow", (event) => {
      if (!event.persisted) return;
      Search.readAddress();
      const isNew = (option) =>
        SearchOptions[option] !== Search._options[option];
      if (query && Object.keys(SearchOptions).some(isNew)) Search.reload();
    });
    if (query) Search.performSearch(query);
  },

  reload: () => window.location.reload(),

  // The name of the options in the session storage of the browser, which lasts
  // until the tab is closed.
  optionsKey: "sphinx_search_options",

  /**
   * return the options that the reader has set, or an empty object
   */
  loadOptions: () => {
    try {
      return JSON.parse(sessionStorage.getItem(Search.optionsKey)) ?? {};
    } catch {
      // The storage is blocked or damaged.
      return {};
    }
  },

  /**
   * keep the options for the later searches of this session, also from other pages
   */
  saveOptions: () => {
    try {
      sessionStorage.setItem(Search.optionsKey, JSON.stringify(SearchOptions));
    } catch {
      // The storage is blocked or full.
    }
  },

  /**
   * return the form with the search options, or undefined if there is none
   *
   * There are no options without the full text, and some themes use the id
   * "search-form" for something else. So look for a checkbox, and not for the id.
   */
  optionsForm: () => document.querySelector('input[name="stemmer"]')?.form,

  /**
   * set the search fields and options, and return the query of the address
   */
  readAddress: () => {
    // The part of the address after "?", such as "q=edges&case=1".
    const params = new URLSearchParams(window.location.search);
    const query = params.get("q");
    // Show the query in all search fields of the page.
    for (const field of document.querySelectorAll('input[name="q"]')) {
      field.value = query;
      // The form of the sidebar can have the address "#" on this page. Then the
      // browser would not search the same text again with other options.
      if (field.form?.getAttribute("action") === "#")
        field.form.action = SearchMatches.pageOf(window.location);
    }

    const form = Search.optionsForm();
    // Options that the reader has set stay so until they are clicked again.
    // Without the checkboxes, readers could not change them, so ignore them.
    const saved = form ? Search.loadOptions() : {};
    for (const option of Object.keys(SearchOptions)) {
      // "1" is on and any other value is off. Without a value, use the default.
      const value = params.has(option)
        ? params.get(option) === "1"
        : _defaultSearchOptions[option];
      SearchOptions[option] = saved[option] ?? value;
      // Tick the checkbox if the option is on.
      if (form) form.elements[option].checked = SearchOptions[option];
    }
    // Without the full text, there is only the search with the stemmer.
    if (DOCUMENTATION_OPTIONS.SEARCH_FULL_TEXT === false)
      SearchOptions[SearchOption.stemmer] = true;
    Search.disableUnusedOptions();
    return query;
  },

  /**
   * grey out the options that have no effect, because the stemmer is on
   */
  disableUnusedOptions: () => {
    const form = Search.optionsForm();
    if (!form) return;
    for (const option of Object.keys(SearchOptions)) {
      // The stemmer itself can always be clicked.
      if (option === SearchOption.stemmer) continue;
      // Browsers also leave a disabled checkbox out of the address.
      form.elements[option].disabled = SearchOptions[SearchOption.stemmer];
    }
  },

  /**
   * change the global options when a checkbox is clicked
   */
  watchOptions: () => {
    const form = Search.optionsForm();
    if (!form) return;
    form.addEventListener("change", (event) => {
      // The changed input. The search field is one too, but it is not an option.
      const { name, checked } = event.target;
      if (name in SearchOptions) {
        SearchOptions[name] = checked;
        Search.saveOptions();
      }
      Search.disableUnusedOptions();
    });
    // Browsers leave out a checkbox that is off, but the stemmer is on by default
    form.addEventListener("formdata", (event) => {
      if (!SearchOptions[SearchOption.stemmer])
        event.formData.set(SearchOption.stemmer, "0");
    });
  },

  loadIndex: (url) =>
    (document.body.appendChild(document.createElement("script")).src = url),

  setIndex: (index) => {
    Search._index = index;
    Search.runDeferredQuery();
  },

  hasIndex: () => Search._index !== null,

  /**
   * check if the current search needs the full text. With the stemmer, the
   * index is searched as usual, and the other options have no effect.
   */
  needsText: () => !Search._options[SearchOption.stemmer],

  /**
   * load searchtext.js, which calls Search.setText
   */
  loadText: () => {
    Search._waits_for_text = true;
    const script = document.createElement("script");
    // The file is always UTF-8, but the pages can have another encoding.
    script.charset = "utf-8";
    // Tell the reader if the file is missing, instead of searching forever.
    script.onerror = () => {
      Search._waits_for_text = false;
      Search._queued_query = null;
      Search.fail(_("The text to search could not be loaded."));
    };
    // The file is in the main folder of the site, next to searchindex.js.
    const contentRoot = document.documentElement.dataset.content_root;
    script.src = `${contentRoot}searchtext.js`;
    // The browser starts to load the file when the script is on the page.
    document.body.appendChild(script);
  },

  /**
   * show the bar below the search field, with the part of the work that is
   * done, from 0 to 1. Without a value, the bar is empty.
   */
  showProgress: (value) => {
    // Some themes don't have the search field with the bar
    const bar = document.getElementById("search-progress-bar");
    if (!bar) return;
    if (value !== undefined) bar.value = value;
    bar.hidden = false;
  },

  /**
   * remove the bar, and empty it for the next search
   */
  hideProgress: () => {
    const bar = document.getElementById("search-progress-bar");
    if (!bar) return;
    bar.hidden = true;
    bar.removeAttribute("value");
  },

  /**
   * end the search without results, and tell the reader why
   */
  fail: (message) => {
    Search.stopPulse();
    Search.hideProgress();
    Search.title.innerText = _("Search Results");
    Search.status.innerText = message;
  },

  /**
   * keep the full text of all documents, and start the search that waits for it
   */
  setText: (text) => {
    Search._text = text;
    Search._waits_for_text = false;
    Search.runDeferredQuery();
  },

  hasText: () => Search._text !== null,

  /**
   * check if everything that the current search needs is loaded
   */
  isReady: () => Search.hasIndex() && !Search._waits_for_text,

  /**
   * start the search that waits, if there is one and everything is loaded
   */
  runDeferredQuery: () => {
    if (Search._queued_query === null || !Search.isReady()) return;
    const query = Search._queued_query;
    Search._queued_query = null;
    Search.query(query);
  },

  deferQuery: (query) => (Search._queued_query = query),

  stopPulse: () => (Search._pulse_status = -1),

  startPulse: () => {
    if (Search._pulse_status >= 0) return;

    const pulse = () => {
      Search._pulse_status = (Search._pulse_status + 1) % 4;
      Search.dots.innerText = ".".repeat(Search._pulse_status);
      if (Search._pulse_status >= 0) window.setTimeout(pulse, 500);
    };
    pulse();
  },

  /**
   * perform a search for something (or wait until index is loaded)
   */
  performSearch: (query) => {
    // create the required interface elements
    const searchText = document.createElement("h2");
    searchText.textContent = _("Searching");
    const searchSummary = document.createElement("p");
    searchSummary.classList.add("search-summary");
    searchSummary.innerText = "";
    const searchList = document.createElement("ul");
    searchList.setAttribute("role", "list");
    searchList.classList.add("search");

    const out = document.getElementById("search-results");
    Search.title = out.appendChild(searchText);
    Search.dots = Search.title.appendChild(document.createElement("span"));
    Search.status = out.appendChild(searchSummary);
    Search.output = out.appendChild(searchList);

    const searchProgress = document.getElementById("search-progress");
    // Some themes don't use the search progress node
    if (searchProgress) {
      searchProgress.innerText = _("Preparing search...");
    }
    Search.startPulse();
    // Nothing is done yet, and the index or the text may still be loading.
    Search.showProgress();

    Search._options = { ...SearchOptions };
    // Most searches only need the index, so the text is not always loaded.
    if (Search.needsText() && !Search.hasText()) Search.loadText();

    // index already loaded, the browser was quick!
    if (Search.isReady()) Search.query(query);
    else Search.deferQuery(query);
  },

  _parseQuery: (query) => {
    // stem the search terms and add them to the correct list
    const stemmer = new Stemmer();
    const searchTerms = new Set();
    const excludedTerms = new Set();
    const highlightTerms = new Set();
    const objectTerms = new Set(splitQuery(query.toLowerCase().trim()));
    splitQuery(query.trim()).forEach((queryTerm) => {
      const queryTermLower = queryTerm.toLowerCase();

      // maybe skip this "word"
      // stopwords set is from language_data.js
      if (stopwords.has(queryTermLower) || queryTerm.match(/^\d+$/)) return;

      // stem the word
      let word = stemmer.stemWord(queryTermLower);
      // select the correct list
      if (word[0] === "-") excludedTerms.add(word.substr(1));
      else {
        searchTerms.add(word);
        highlightTerms.add(queryTermLower);
      }
    });

    if (SPHINX_HIGHLIGHT_ENABLED) {
      // SPHINX_HIGHLIGHT_ENABLED is set in sphinx_highlight.js
      localStorage.setItem(
        "sphinx_highlight_terms",
        [...highlightTerms].join(" "),
      );
    }

    // console.debug("SEARCH: searching for:");
    // console.info("required: ", [...searchTerms]);
    // console.info("excluded: ", [...excludedTerms]);

    return [query, searchTerms, excludedTerms, highlightTerms, objectTerms];
  },

  /**
   * execute search (requires search index to be loaded)
   */
  _performSearch: (
    query,
    searchTerms,
    excludedTerms,
    highlightTerms,
    objectTerms,
  ) => {
    const filenames = Search._index.filenames;
    const docNames = Search._index.docnames;
    const titles = Search._index.titles;
    const allTitles = Search._index.alltitles;
    const indexEntries = Search._index.indexentries;

    // Collect multiple result groups to be sorted separately and then ordered.
    // Each is an array of [docname, title, anchor, descr, score, filename, kind].
    const normalResults = [];
    const nonMainIndexResults = [];

    _removeChildren(document.getElementById("search-progress"));

    const queryLower = query.toLowerCase().trim();
    for (const [title, foundTitles] of Object.entries(allTitles)) {
      if (
        title.toLowerCase().trim().includes(queryLower)
        && queryLower.length >= title.length / 2
      ) {
        for (const [file, id] of foundTitles) {
          const score = Math.round(
            (Scorer.title * queryLower.length) / title.length,
          );
          const boost = titles[file] === title ? 1 : 0; // add a boost for document titles
          normalResults.push([
            docNames[file],
            titles[file] !== title ? `${titles[file]} > ${title}` : title,
            id !== null ? "#" + id : "",
            null,
            score + boost,
            filenames[file],
            SearchResultKind.title,
          ]);
        }
      }
    }

    // search for explicit entries in index directives
    for (const [entry, foundEntries] of Object.entries(indexEntries)) {
      if (entry.includes(queryLower) && queryLower.length >= entry.length / 2) {
        for (const [file, id, isMain] of foundEntries) {
          const score = Math.round((100 * queryLower.length) / entry.length);
          const result = [
            docNames[file],
            titles[file],
            id ? "#" + id : "",
            null,
            score,
            filenames[file],
            SearchResultKind.index,
          ];
          if (isMain) {
            normalResults.push(result);
          } else {
            nonMainIndexResults.push(result);
          }
        }
      }
    }

    // lookup as object
    objectTerms.forEach((term) =>
      normalResults.push(...Search.performObjectSearch(term, objectTerms)),
    );

    // lookup as search terms in fulltext
    normalResults.push(
      ...Search.performTermsSearch(searchTerms, excludedTerms),
    );

    // let the scorer override scores with a custom scoring function
    if (Scorer.score) {
      normalResults.forEach((item) => (item[4] = Scorer.score(item)));
      nonMainIndexResults.forEach((item) => (item[4] = Scorer.score(item)));
    }

    // Sort each group of results by score and then alphabetically by name.
    normalResults.sort(_orderResultsByScoreThenName);
    nonMainIndexResults.sort(_orderResultsByScoreThenName);

    // Combine the result groups in (reverse) order.
    // Non-main index entries are typically arbitrary cross-references,
    // so display them after other results.
    let results = [...nonMainIndexResults, ...normalResults];

    // remove duplicate search results
    // note the reversing of results, so that in the case of duplicates, the highest-scoring entry is kept
    let seen = new Set();
    results = results.reverse().reduce((acc, result) => {
      let resultStr = result
        .slice(0, 4)
        .concat([result[5]])
        .map((v) => String(v))
        .join(",");
      if (!seen.has(resultStr)) {
        acc.push(result);
        seen.add(resultStr);
      }
      return acc;
    }, []);

    return results.reverse();
  },

  /**
   * save the links of the results, so that keys go through them on all pages
   */
  saveMatches: (results, terms) => {
    // The best result is the last one, because they are taken from the end.
    const links = [...results].reverse().flatMap(_matchLinks);
    const absolute = links.map((link) => new URL(link, document.baseURI).href);
    SearchMatches.save(absolute, terms);
  },

  query: (query) => {
    // Forget the matches of the last search.
    Search.saveMatches([]);
    // Without the stemmer, search the full text and not the index.
    // Only this search uses the options for case, whole words and regex.
    if (Search.needsText()) {
      Search.queryText(query);
      return;
    }

    const [
      searchQuery,
      searchTerms,
      excludedTerms,
      highlightTerms,
      objectTerms,
    ] = Search._parseQuery(query);
    const results = Search._performSearch(
      searchQuery,
      searchTerms,
      excludedTerms,
      highlightTerms,
      objectTerms,
    );

    // for debugging
    //Search.lastresults = results.slice();  // a copy
    // console.info("search results:", Search.lastresults);

    // print the results
    Search.saveMatches(results, [...highlightTerms].join(" "));
    _displayNextItem(results, results.length, searchTerms, highlightTerms);
  },

  /**
   * search for object names
   */
  performObjectSearch: (object, objectTerms) => {
    const filenames = Search._index.filenames;
    const docNames = Search._index.docnames;
    const objects = Search._index.objects;
    const objNames = Search._index.objnames;
    const titles = Search._index.titles;

    const results = [];

    const objectSearchCallback = (prefix, match) => {
      const name = match[4];
      const fullname = (prefix ? prefix + "." : "") + name;
      const fullnameLower = fullname.toLowerCase();
      if (fullnameLower.indexOf(object) < 0) return;

      let score = 0;
      const parts = fullnameLower.split(".");

      // check for different match types: exact matches of full name or
      // "last name" (i.e. last dotted part)
      if (fullnameLower === object || parts.slice(-1)[0] === object)
        score += Scorer.objNameMatch;
      else if (parts.slice(-1)[0].indexOf(object) > -1)
        score += Scorer.objPartialMatch; // matches in last name

      const objName = objNames[match[1]][2];
      const title = titles[match[0]];

      // If more than one term searched for, we require other words to be
      // found in the name/title/description
      const otherTerms = new Set(objectTerms);
      otherTerms.delete(object);
      if (otherTerms.size > 0) {
        const haystack = `${prefix} ${name} ${objName} ${title}`.toLowerCase();
        if (
          [...otherTerms].some((otherTerm) => haystack.indexOf(otherTerm) < 0)
        )
          return;
      }

      let anchor = match[3];
      if (anchor === "") anchor = fullname;
      else if (anchor === "-") anchor = objNames[match[1]][1] + "-" + fullname;

      const descr = objName + _(", in ") + title;

      // add custom score for some objects according to scorer
      if (Scorer.objPrio.hasOwnProperty(match[2]))
        score += Scorer.objPrio[match[2]];
      else score += Scorer.objPrioDefault;

      results.push([
        docNames[match[0]],
        fullname,
        "#" + anchor,
        descr,
        score,
        filenames[match[0]],
        SearchResultKind.object,
      ]);
    };
    Object.keys(objects).forEach((prefix) =>
      objects[prefix].forEach((array) => objectSearchCallback(prefix, array)),
    );
    return results;
  },

  /**
   * search for full-text terms in the index
   */
  performTermsSearch: (searchTerms, excludedTerms) => {
    // prepare search
    const terms = Search._index.terms;
    const titleTerms = Search._index.titleterms;
    const filenames = Search._index.filenames;
    const docNames = Search._index.docnames;
    const titles = Search._index.titles;

    const scoreMap = new Map();
    const fileMap = new Map();

    // perform the search on the required terms
    searchTerms.forEach((word) => {
      const files = [];
      // find documents, if any, containing the query word in their text/title term indices
      // use Object.hasOwnProperty to avoid mismatching against prototype properties
      const arr = [
        {
          files: terms.hasOwnProperty(word) ? terms[word] : undefined,
          score: Scorer.term,
        },
        {
          files: titleTerms.hasOwnProperty(word) ? titleTerms[word] : undefined,
          score: Scorer.title,
        },
      ];
      // add support for partial matches
      if (word.length > 2) {
        const escapedWord = _escapeRegExp(word);
        if (!terms.hasOwnProperty(word)) {
          Object.keys(terms).forEach((term) => {
            if (term.match(escapedWord))
              arr.push({ files: terms[term], score: Scorer.partialTerm });
          });
        }
        if (!titleTerms.hasOwnProperty(word)) {
          Object.keys(titleTerms).forEach((term) => {
            if (term.match(escapedWord))
              arr.push({ files: titleTerms[term], score: Scorer.partialTitle });
          });
        }
      }

      // no match but word was a required one
      if (arr.every((record) => record.files === undefined)) return;

      // found search word in contents
      arr.forEach((record) => {
        if (record.files === undefined) return;

        let recordFiles = record.files;
        if (recordFiles.length === undefined) recordFiles = [recordFiles];
        files.push(...recordFiles);

        // set score for the word in each file
        recordFiles.forEach((file) => {
          if (!scoreMap.has(file)) scoreMap.set(file, new Map());
          const fileScores = scoreMap.get(file);
          fileScores.set(word, record.score);
        });
      });

      // create the mapping
      files.forEach((file) => {
        if (!fileMap.has(file)) fileMap.set(file, [word]);
        else if (fileMap.get(file).indexOf(word) === -1)
          fileMap.get(file).push(word);
      });
    });

    // now check if the files don't contain excluded terms
    const results = [];
    for (const [file, wordList] of fileMap) {
      // check if all requirements are matched

      // as search terms with length < 3 are discarded
      const filteredTermCount = [...searchTerms].filter(
        (term) => term.length > 2,
      ).length;
      if (
        wordList.length !== searchTerms.size
        && wordList.length !== filteredTermCount
      )
        continue;

      // ensure that none of the excluded terms is in the search result
      if (
        [...excludedTerms].some(
          (term) =>
            terms[term] === file
            || titleTerms[term] === file
            || (terms[term] || []).includes(file)
            || (titleTerms[term] || []).includes(file),
        )
      )
        break;

      // select one (max) score for the file.
      const score = Math.max(...wordList.map((w) => scoreMap.get(file).get(w)));
      // add result to the result list
      results.push([
        docNames[file],
        titles[file],
        "",
        null,
        score,
        filenames[file],
        SearchResultKind.text,
      ]);
    }
    return results;
  },

  /**
   * search the full text for exactly what was typed, and show the results
   */
  queryText: (query) => {
    _removeChildren(document.getElementById("search-progress"));
    // Pages highlight the words of the last search with the stemmer. Forget them.
    localStorage.removeItem("sphinx_highlight_terms");
    // Every text contains an empty query, so do not search for it.
    if (!query.trim()) {
      _finishSearch(0);
      return;
    }

    // Browsers do not start a worker from a file if the site is opened from
    // disk. So make it from the source text of the function.
    const source = `(${_textSearchWorker})(${_escapeRegExp});`;
    const url = URL.createObjectURL(
      new Blob([source], { type: "text/javascript" }),
    );
    const worker = new Worker(url);
    let timer = null;
    const stop = () => {
      clearTimeout(timer);
      worker.terminate();
      URL.revokeObjectURL(url);
    };

    worker.onmessage = ({ data }) => {
      if (data.isStarted) {
        // Only count the time of the search, and not of sending the text.
        timer = setTimeout(() => {
          stop();
          Search.fail(
            _(
              "The search took too long and was stopped. Try a simpler regular expression.",
            ),
          );
        }, _TEXT_SEARCH_TIMEOUT_MS);
        return;
      }
      if (data.progress !== undefined) {
        Search.showProgress(data.progress);
        return;
      }
      stop();
      if (data.isInvalid) {
        const notice = document.createElement("p");
        notice.classList.add("search-notice");
        notice.textContent = _(
          "This is not a valid regular expression, so the text was searched as typed.",
        );
        Search.output.before(notice);
      }
      const results = Search.makeTextResults(data.hits);
      // A page can have several sections with a match, so count each page once.
      const pageCount = new Set(data.hits.map((hit) => hit.file)).size;
      const resultCount = results.length;
      Search.saveMatches(results);
      Search.showTextResults(results);
      _finishSearch(resultCount, pageCount);
    };
    worker.onerror = () => {
      stop();
      Search.fail(_("The search failed."));
    };

    const { docnames, titles } = Search._index;
    worker.postMessage({
      query,
      options: {
        isRegex: Search._options[SearchOption.regex],
        isCaseSensitive: Search._options[SearchOption.caseSensitive],
        isWholeWord: Search._options[SearchOption.wholeWord],
      },
      text: Search._text,
      docnames,
      titles,
      maxMatches: _TEXT_SEARCH_MAX_MATCHES,
    });
  },

  /**
   * make the ordered list of results from the sections that the worker found
   */
  makeTextResults: (hits) => {
    const { docnames, filenames } = Search._index;
    // Headings are first, and those of pages before others. In both groups, the
    // original text follows the translated text.
    const score = (hit) =>
      (hit.isHeading ? Scorer.title + (hit.isPage ? 1 : 0) : Scorer.term)
      - (hit.isOriginal ? 0.5 : 0);
    const results = hits.map((hit) => [
      docnames[hit.file],
      hit.title,
      hit.anchor,
      null, // no description
      score(hit),
      filenames[hit.file],
      hit.isHeading ? SearchResultKind.title : SearchResultKind.text,
      hit,
    ]);
    // let the scorer override scores with a custom scoring function
    if (Scorer.score) results.forEach((item) => (item[4] = Scorer.score(item)));
    // The best result is the last one, because they are taken from the end.
    return results.sort(_orderResultsByScoreThenName);
  },

  /**
   * list the next results of an exact search, and a button if there are more
   */
  showTextResults: (results) => {
    // The best results are at the end. Taking them out leaves those for later.
    const batch = results.splice(-_TEXT_SEARCH_BATCH_SIZE).reverse();
    // The terms are only used by a search with the stemmer.
    batch.forEach((item) => _displayItem(item, new Set(), new Set()));
    if (!results.length) return;

    const button = document.createElement("button");
    button.type = "button";
    button.classList.add("search-more");
    // The button is an icon. Its name is shown by the pointer or the keyboard.
    const name = button.appendChild(document.createElement("span"));
    name.classList.add("search-option-name");
    name.textContent = _("Show More (${count} left)").replace(
      "${count}",
      results.length,
    );
    button.addEventListener("click", () => {
      const shownCount = Search.output.children.length;
      button.remove();
      Search.showTextResults(results);
      // The button with the focus is gone, so go on at the first new result.
      Search.output.children[shownCount]
        .querySelector("a")
        .focus({ preventScroll: true });
    });
    Search.output.after(button);
  },

  /**
   * helper function to make the nodes for [piece, isMatch] pairs of a text
   */
  makeHighlights: (pieces) =>
    pieces.map(([piece, isMatch]) => {
      // SPHINX_HIGHLIGHT_ENABLED is set in sphinx_highlight.js
      if (!isMatch || !SPHINX_HIGHLIGHT_ENABLED) return piece;
      const span = document.createElement("span");
      span.classList.add("highlighted");
      span.textContent = piece;
      return span;
    }),

  /**
   * helper function to return a node containing the
   * search summary for a given text. keywords is a list
   * of stemmed words.
   */
  makeSearchSummary: (htmlText, keywords, anchor) => {
    const text = Search.htmlToText(htmlText, anchor);
    if (text === "") return null;

    const textLower = text.toLowerCase();
    const actualStartPosition = [...keywords]
      .map((k) => textLower.indexOf(k.toLowerCase()))
      .filter((i) => i > -1)
      .slice(-1)[0];
    const startWithContext = Math.max(actualStartPosition - 120, 0);

    const top = startWithContext === 0 ? "" : "...";
    const tail = startWithContext + 240 < text.length ? "..." : "";

    let summary = document.createElement("p");
    summary.classList.add("context");
    summary.textContent =
      top + text.substr(startWithContext, 240).trim() + tail;

    return summary;
  },
};

_ready(Search.init);
