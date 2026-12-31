/* Highlighting utilities for Sphinx HTML documentation. */
"use strict";

const SPHINX_HIGHLIGHT_ENABLED = true;

/**
 * highlight a given string on a node by wrapping it in
 * span elements with the given class name.
 */
const _highlight = (node, addItems, text, className) => {
  if (node.nodeType === Node.TEXT_NODE) {
    const val = node.nodeValue;
    const parent = node.parentNode;
    const pos = val.toLowerCase().indexOf(text);
    if (
      pos >= 0
      && !parent.classList.contains(className)
      && !parent.classList.contains("nohighlight")
    ) {
      let span;

      const closestNode = parent.closest("body, svg, foreignObject");
      const isInSVG = closestNode && closestNode.matches("svg");
      if (isInSVG) {
        span = document.createElementNS("http://www.w3.org/2000/svg", "tspan");
      } else {
        span = document.createElement("span");
        span.classList.add(className);
      }

      span.appendChild(document.createTextNode(val.substr(pos, text.length)));
      const rest = document.createTextNode(val.substr(pos + text.length));
      parent.insertBefore(span, parent.insertBefore(rest, node.nextSibling));
      node.nodeValue = val.substr(0, pos);
      /* There may be more occurrences of search term in this node. So call this
       * function recursively on the remaining fragment.
       */
      _highlight(rest, addItems, text, className);

      if (isInSVG) {
        const rect = document.createElementNS(
          "http://www.w3.org/2000/svg",
          "rect",
        );
        const bbox = parent.getBBox();
        rect.x.baseVal.value = bbox.x;
        rect.y.baseVal.value = bbox.y;
        rect.width.baseVal.value = bbox.width;
        rect.height.baseVal.value = bbox.height;
        rect.setAttribute("class", className);
        addItems.push({ parent: parent, target: rect });
      }
    }
  } else if (node.matches && !node.matches("button, select, textarea")) {
    node.childNodes.forEach((el) => _highlight(el, addItems, text, className));
  }
};
const _highlightText = (thisNode, text, className) => {
  let addItems = [];
  _highlight(thisNode, addItems, text, className);
  addItems.forEach((obj) =>
    obj.parent.insertAdjacentElement("beforebegin", obj.target),
  );
};

/**
 * Highlight the text that an exact search has found, and return its first part.
 *
 * 1. Join the text of the page, as the build does it in searchtext.js.
 * 2. Find the place where the text before and after the match is the same too.
 *    If there are several, repeat is the number of places before the right one.
 * 3. Put a span around the match, or several if parts of it are links or bold.
 */
const _highlightFoundText = (root, found) => {
  const [before = "", match = "", after = "", repeat = "0"] = found;
  // The parts of a page that are not in searchtext.js.
  const ignored =
    "script, style, svg, button, select, textarea, .headerlink, .linenos, .fn-bracket, nav.contents, .toctree-wrapper";
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const chars = [];
  // The text node and the position in it, for every character of the text.
  const places = [];
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (node.parentElement.closest(ignored)) continue;
    for (let i = 0; i < node.length; i++) {
      const char = /\s/.test(node.data[i]) ? " " : node.data[i];
      // Line breaks and repeated spaces are one space.
      if (char === " " && chars.at(-1) === " ") continue;
      chars.push(char);
      places.push([node, i]);
    }
  }

  if (!match) return null;
  const text = chars.join("");
  const context = before + match + after;
  let start = text.indexOf(context);
  for (let i = 0; i < Number(repeat); i++) {
    const next = text.indexOf(context, start + 1);
    if (next === -1) break;
    start = next;
  }
  if (start !== -1) start += before.length;
  else {
    // The page can differ near the match, as in a formula. So use only the text on
    // one side of it, or else the first such text.
    start = text.indexOf(before + match);
    if (start !== -1) start += before.length;
    if (!before || start === -1) start = text.indexOf(match + after);
    if (start === -1) start = text.indexOf(match);
  }
  if (start === -1) return null;

  // text node -> the first and the last position to highlight
  const parts = new Map();
  for (const [node, i] of places.slice(start, start + match.length))
    parts.set(node, [parts.get(node)?.[0] ?? i, i]);
  const spans = [];
  for (const [node, [first, last]] of parts) {
    const range = document.createRange();
    range.setStart(node, first);
    range.setEnd(node, last + 1);
    // Leave out the space between two paragraphs or cells.
    if (!range.toString().trim()) continue;
    const span = document.createElement("span");
    span.classList.add("highlighted");
    range.surroundContents(span);
    spans.push(span);
  }
  return spans[0] ?? null;
};

/**
 * Return the highlighted words to stop at: the first one in each block, such as a
 * paragraph, that has all of the terms. If no block has all, use every block.
 */
const _findStops = (root, terms) => {
  const blocks = "p, li, dt, dd, td, th, pre, h1, h2, h3, h4, h5, h6";
  // block -> its first highlighted word
  const stops = new Map();
  for (const span of root.querySelectorAll("span.highlighted")) {
    const block = span.closest(blocks) ?? span;
    if (!stops.has(block)) stops.set(block, span);
  }
  const hasAllTerms = ([block]) => {
    const text = block.textContent.toLowerCase();
    return terms.every((term) => text.includes(term));
  };
  const best = [...stops].filter(hasAllTerms);
  return (best.length ? best : [...stops]).map(([_, span]) => span);
};

/**
 * Return the element with the content of the page, without its menus.
 */
const _pageContent = () =>
  document.querySelector("div.body, [role=main], main") ?? document.body;

/**
 * Scroll to an element, after the page is complete: images change its position.
 */
const _scrollToMatch = (element) => {
  const scroll = () => element.scrollIntoView({ block: "center" });
  if (document.readyState === "complete") scroll();
  else window.addEventListener("load", () => setTimeout(scroll));
};

/**
 * Go through the matches of the last search with the keyboard, on all pages.
 *
 * 1. The search page saves the links of its results, in the order of the list.
 *    An exact search saves one link for each match, see _matchLinks.
 * 2. A page finds its own link in the list.
 * 3. A key goes to the next link, on this page or on another one.
 *
 * A search with the stemmer only knows the pages. So the page itself finds the
 * places to stop at, and the key goes through these before the next page.
 */
const SearchMatches = {
  _key: "sphinx_search_matches",
  _fromEndKey: "sphinx_search_from_end",
  links: [],
  // The words to highlight. Empty for an exact search.
  terms: "",
  // The position of this page or match in links, or -1.
  index: -1,
  // The highlighted words to stop at, and the position of the current one. At an
  // anchor without a match, it is between two of them: 1.5 is between 1 and 2.
  stops: [],
  stop: 0,

  /** Return an address without its parameters and anchor. */
  pageOf: (url) => String(url).split(/[?#]/)[0],

  save: (links, terms = "") => {
    // With terms, a page finds its own matches, so it is only needed once.
    const name = terms ? SearchMatches.pageOf : String;
    const unique = new Map();
    for (const link of links)
      if (!unique.has(name(link))) unique.set(name(link), link);
    let saved = [...unique.values()];
    Object.assign(SearchMatches, { links: saved, terms, index: -1, stops: [] });
    // Keep fewer links if there is no room for all of them.
    for (; ; saved = saved.slice(0, saved.length >> 1)) {
      try {
        const text = JSON.stringify({ links: saved, terms });
        localStorage.setItem(SearchMatches._key, text);
        return;
      } catch {
        if (!saved.length) return;
      }
    }
  },

  /** Read the list, and find this page in it. */
  load: () => {
    try {
      const saved = JSON.parse(localStorage.getItem(SearchMatches._key));
      if (saved) Object.assign(SearchMatches, saved);
    } catch {
      return;
    }
    const { links, terms, pageOf } = SearchMatches;
    const isThisPage = (link) => pageOf(link) === pageOf(window.location);
    let index = links.indexOf(window.location.href);
    // The address loses its parameters below, so a reload uses the saved index.
    if (index === -1) index = window.history.state?.searchMatch ?? -1;
    if (index === -1 && terms) index = links.findIndex(isThisPage);
    SearchMatches.index = isThisPage(links[index]) ? index : -1;
  },

  /** Go to the next match (step 1), or to the previous one (step -1). */
  move: (step) => {
    const { links, index, stops, stop } = SearchMatches;
    // From 1.5, go to 1 or 2. From 1, go to 0 or 2.
    const next = step < 0 ? Math.ceil(stop - 1) : Math.floor(stop + 1);
    if (stops[next]) SearchMatches.showStop(next);
    else if (index === -1) SearchMatches.moveToEnd(-step);
    // After the last match comes the first one.
    else SearchMatches.open((index + step + links.length) % links.length, step);
  },

  /** Go to the first match (step -1), or to the last one (step 1). */
  moveToEnd: (step) =>
    SearchMatches.open(step < 0 ? 0 : SearchMatches.links.length - 1, -step),

  /** Go to a link. With a step of -1, start at the last match of its page. */
  open: (index, step) => {
    const { links, terms, stops, pageOf } = SearchMatches;
    const url = new URL(links[index]);
    if (pageOf(url) === pageOf(window.location)) {
      if (stops.length) {
        SearchMatches.showStop(step < 0 ? stops.length - 1 : 0);
        return;
      }
      if (!terms) {
        SearchMatches.index = index;
        SphinxHighlight.showFoundText(url);
        return;
      }
    }
    if (terms) {
      url.searchParams.set("highlight", terms);
      if (step < 0) localStorage.setItem(SearchMatches._fromEndKey, "1");
    }
    SearchMatches.openPage(url);
  },

  openPage: (url) => window.location.assign(url),

  /** Find the places to stop at on this page, and go to the first or last. */
  initStops: (root, terms, anchor = null) => {
    const isFromEnd = localStorage.getItem(SearchMatches._fromEndKey);
    localStorage.removeItem(SearchMatches._fromEndKey);
    const stops = _findStops(root, terms);
    SearchMatches.stops = stops;
    if (!stops.length) return;
    if (isFromEnd) {
      SearchMatches.showStop(stops.length - 1);
      return;
    }
    // The first match, or the first one inside or after the anchor of the link.
    const isFromAnchor = (span) =>
      !anchor
      || anchor.compareDocumentPosition(span)
        & Node.DOCUMENT_POSITION_FOLLOWING;
    const index = stops.findIndex(isFromAnchor);
    const next = index === -1 ? stops.length : index;
    if (!anchor || anchor.contains(stops[next])) SearchMatches.showStop(next);
    // Stay at an anchor without a match, between the stops before and after it.
    else SearchMatches.stop = next - 0.5;
  },

  showStop: (stop) => {
    const { stops } = SearchMatches;
    stops[SearchMatches.stop]?.classList.remove("current-match");
    SearchMatches.stop = stop;
    stops[stop].classList.add("current-match");
    _scrollToMatch(stops[stop]);
  },

  initListener: () => {
    const actions = {
      ArrowUp: () => SearchMatches.move(-1),
      ArrowDown: () => SearchMatches.move(1),
      Home: () => SearchMatches.moveToEnd(-1),
      End: () => SearchMatches.moveToEnd(1),
    };
    document.addEventListener("keydown", (event) => {
      if (!DOCUMENTATION_OPTIONS.ENABLE_SEARCH_SHORTCUTS) return;
      // Use Ctrl, Alt or both: macOS has its own actions for Ctrl and arrows.
      if (!(event.ctrlKey || event.altKey) || event.shiftKey || event.metaKey)
        return;
      const action = actions[event.key];
      if (!action || event.defaultPrevented) return;
      // In a field, these keys move the cursor or open the previous searches.
      const isField = (el) => BLACKLISTED_KEY_CONTROL_ELEMENTS.has(el.tagName);
      if (isField(event.target) || isField(document.activeElement)) return;
      // Only on the search page, and on the pages of its results.
      const isActive =
        typeof Search !== "undefined" || SearchMatches.index !== -1;
      if (!isActive || !SearchMatches.links.length) return;
      event.preventDefault();
      action();
    });
  },
};

/**
 * Small JavaScript module for the documentation.
 */
const SphinxHighlight = {
  /**
   * highlight the text that was found by an exact search, and go to it
   */
  highlightFoundText: () => {
    if (!SPHINX_HIGHLIGHT_ENABLED) return;
    const url = new URL(window.location);
    if (url.searchParams.has("found")) SphinxHighlight.showFoundText(url);
  },

  /**
   * highlight the match of a link to this page. The link has the text before the
   * match, the match, and the text after it, see _matchLinks in searchtools.js.
   */
  showFoundText: (url) => {
    // Remove the highlight of the match before this one.
    document.querySelectorAll("span.highlighted").forEach((span) => {
      const parent = span.parentNode;
      span.replaceWith(...span.childNodes);
      parent.normalize();
    });

    // Go to the section first. The "#" is needed to stay on the page.
    if (url.hash !== window.location.hash)
      window.location.replace(url.hash || "#");
    // Leave the match out of the address, so a copied link does not have it.
    const address = new URL(window.location);
    address.searchParams.delete("found");
    address.hash = url.hash;
    const state = { searchMatch: SearchMatches.index };
    window.history.replaceState(state, "", address);

    // Search in the section of the link, or else in the page without its menus.
    const section = document.getElementById(
      decodeURIComponent(url.hash.slice(1)),
    );
    const span = _highlightFoundText(
      section ?? _pageContent(),
      url.searchParams.getAll("found"),
    );
    if (span) _scrollToMatch(span);
  },

  /**
   * highlight the search words provided in localstorage in the text
   */
  highlightSearchWords: () => {
    if (!SPHINX_HIGHLIGHT_ENABLED) return; // bail if no highlight

    // get and clear terms from localstorage
    const url = new URL(window.location);
    const highlight =
      localStorage.getItem("sphinx_highlight_terms")
      || url.searchParams.get("highlight")
      || "";
    localStorage.removeItem("sphinx_highlight_terms");
    // Update history only if '?highlight' is present; otherwise it
    // clears text fragments (not set in window.location by the browser)
    if (url.searchParams.has("highlight")) {
      url.searchParams.delete("highlight");
      window.history.replaceState({}, "", url);
    }

    // get individual terms from highlight string
    const terms = highlight
      .toLowerCase()
      .split(/\s+/)
      .filter((x) => x);
    if (terms.length === 0) return; // nothing to do

    // There should never be more than one element matching "div.body"
    const divBody = document.querySelectorAll("div.body");
    const body = divBody.length ? divBody[0] : document.querySelector("body");
    window.setTimeout(() => {
      terms.forEach((term) => _highlightText(body, term, "highlighted"));
      // Some themes also have matches in their menus. Do not stop at these.
      const anchor = document.getElementById(
        decodeURIComponent(url.hash.slice(1)),
      );
      SearchMatches.initStops(_pageContent(), terms, anchor);
    }, 10);

    const searchBox = document.getElementById("searchbox");
    if (searchBox === null) return;
    searchBox.appendChild(
      document
        .createRange()
        .createContextualFragment(
          '<p class="highlight-link">'
            + '<a href="javascript:SphinxHighlight.hideSearchWords()">'
            + _("Hide Search Matches")
            + "</a></p>",
        ),
    );
  },

  /**
   * helper function to hide the search marks again
   */
  hideSearchWords: () => {
    document
      .querySelectorAll("#searchbox .highlight-link")
      .forEach((el) => el.remove());
    document
      .querySelectorAll("span.highlighted")
      .forEach((el) => el.classList.remove("highlighted"));
    localStorage.removeItem("sphinx_highlight_terms");
  },

  initEscapeListener: () => {
    // only install a listener if it is really needed
    if (!DOCUMENTATION_OPTIONS.ENABLE_SEARCH_SHORTCUTS) return;

    document.addEventListener("keydown", (event) => {
      // bail for input elements
      if (BLACKLISTED_KEY_CONTROL_ELEMENTS.has(document.activeElement.tagName))
        return;
      // bail with special keys
      if (event.shiftKey || event.altKey || event.ctrlKey || event.metaKey)
        return;
      if (
        DOCUMENTATION_OPTIONS.ENABLE_SEARCH_SHORTCUTS
        && event.key === "Escape"
      ) {
        SphinxHighlight.hideSearchWords();
        event.preventDefault();
      }
    });
  },
};

_ready(() => {
  /* Do not call highlightSearchWords() when we are on the search page.
   * It will highlight words from the *previous* search query.
   */
  if (typeof Search === "undefined") {
    SearchMatches.load();
    SphinxHighlight.highlightSearchWords();
    SphinxHighlight.highlightFoundText();
  }
  SphinxHighlight.initEscapeListener();
  SearchMatches.initListener();
});
