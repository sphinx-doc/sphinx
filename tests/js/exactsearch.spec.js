// The search without the stemmer. Each test runs a whole search, with its
// worker, and checks what the reader sees.
describe("Exact text search", () => {
  // Two pages, in the format of searchindex.js and searchtext.js.
  const index = {
    docnames: ["cats", "dogs"],
    filenames: ["cats.rst", "dogs.rst"],
    titles: ["Cats", "Dogs"],
  };
  // A section is [anchor, heading, block, block, ...].
  const text = {
    cats: [
      ["cats", "Cats", "The Cat sat on the mat.", "It costs 3.50 (cheap)."],
      ["food", "Food", "Concatenate fish and rice for dogs."],
      ["names", "Tên", "Biên is a cat. Biển is not."],
    ],
    dogs: [["dogs", "Dogs", "A dog and a cat."]],
  };

  // The settings that conf.py gives to a real site.
  const settings = {
    LINK_SUFFIX: ".html",
    SHOW_SEARCH_SUMMARY: true,
  };

  let page;
  let savedOptions;
  let savedSettings;

  beforeEach(() => {
    savedOptions = { ...SearchOptions };
    savedSettings = { ...DOCUMENTATION_OPTIONS };
    Object.assign(DOCUMENTATION_OPTIONS, settings);
    page = document.createElement("div");
    page.innerHTML = `
      <form id="search-form">
        <input type="search" name="q">
        <input type="checkbox" name="case">
        <input type="checkbox" name="word">
        <input type="checkbox" name="regex">
        <input type="checkbox" name="stemmer" checked>
      </form>
      <progress id="search-progress-bar" max="1" hidden></progress>
      <span id="search-progress"></span>
      <div id="search-results"></div>`;
    document.body.append(page);
    Search._index = index;
    Search._text = text;
  });

  afterEach(() => {
    page.remove();
    for (const name of Object.keys(settings))
      delete DOCUMENTATION_OPTIONS[name];
    Object.assign(DOCUMENTATION_OPTIONS, savedSettings);
    Object.assign(SearchOptions, savedOptions);
    Search._options = { ...savedOptions };
    Search._index = null;
    Search._text = null;
    SearchMatches.save([]);
    sessionStorage.removeItem(Search.optionsKey);
  });

  const progressBar = () => document.getElementById("search-progress-bar");
  /** Wait until the search has finished, which hides the progress bar. */
  const searchEnd = async () => {
    while (!progressBar().hidden)
      await new Promise((done) => setTimeout(done, 5));
  };

  /** Search with these options on, and return what the page shows. */
  const search = async (query, ...options) => {
    // Remove the results of an earlier search in the same test.
    document.getElementById("search-results").replaceChildren();
    for (const option of Object.keys(SearchOptions))
      SearchOptions[option] = options.includes(option);
    Search.performSearch(query);
    await searchEnd();
    const texts = (selector) =>
      [...page.querySelectorAll(selector)].map((el) => el.textContent);
    return {
      titles: texts("#search-results li a"),
      links: [...page.querySelectorAll("#search-results li a")].map((el) =>
        el.getAttribute("href").replace(/\?[^#]*/, ""),
      ),
      // What the page needs to highlight each match.
      places: [...page.querySelectorAll("#search-results li a")].map((el) =>
        new URL(el.href).searchParams.getAll("found"),
      ),
      matches: texts("#search-results .context .highlighted"),
      status: Search.status.textContent,
      notices: texts(".search-notice"),
    };
  };

  describe("without other options", () => {
    it("finds uppercase, lowercase and parts of words", async () => {
      const { titles, matches } = await search("cat");
      expect(titles).toEqual(["Cats", "Cats > Food", "Cats > Tên", "Dogs"]);
      expect(matches).toEqual(["Cat", "cat", "cat", "cat"]);
    });

    it("lists a match in a heading first", async () => {
      // By name alone, "Cats > Food" would be first.
      expect((await search("dogs")).titles).toEqual(["Dogs", "Cats > Food"]);
    });

    it("links to the section, or to the top of the page", async () => {
      const { links } = await search("cat");
      expect(links).toEqual([
        "cats.html",
        "cats.html#food",
        "cats.html#names",
        "dogs.html",
      ]);
    });

    it("finds special characters as they are typed", async () => {
      expect((await search("3.50 (cheap)")).matches).toEqual(["3.50 (cheap)"]);
      expect((await search("3x50")).titles).toEqual([]);
    });

    it("tells accents apart", async () => {
      expect((await search("biên")).matches).toEqual(["Biên"]);
    });

    it("finds nothing for an empty query", async () => {
      expect((await search("  ")).titles).toEqual([]);
    });
  });

  it("gives the page the match, and the text around it", async () => {
    expect((await search("costs 3.50")).places).toEqual([
      ["It ", "costs 3.50", " (cheap)."],
    ]);
    // Not the "cat" of "Concatenate", which is before it.
    Search._text = { cats: [["cats", "Cats", "Concatenate & a cat+"]] };
    expect((await search("cat", "word")).places).toEqual([
      ["Concatenate & a ", "cat", "+"],
    ]);
    Search._text = { cats: [["cats", "Cats", "😀".repeat(150)]] };
    expect((await search(".+", "regex", "case")).places[0][1]).toEqual("Cats");
    expect((await search("😀+", "regex")).places).toEqual([
      ["", "😀".repeat(100), ""],
    ]);
  });

  it("numbers the matches with the same text around them", async () => {
    const blocks = ["a cat", "cat", "x", "cat", "a cat"];
    Search._text = { cats: [["cats", "Cats", ...blocks]] };
    await search("cat", "case");
    const found = (link) => new URL(link).searchParams.getAll("found");
    // The number is how often this text is in the section before the match.
    expect(SearchMatches.links.map(found)).toEqual([
      ["a ", "cat", ""],
      ["", "cat", "", "1"],
      ["", "cat", "", "2"],
      ["a ", "cat", "", "1"],
    ]);
  });

  it("numbers the matches like the page, which joins the blocks", async () => {
    // Two table rows, "x | cat" and "x cat". The page has "x cat" twice.
    Search._text = { cats: [["cats", "Cats", "x", "cat", "x cat"]] };
    const found = (await search("x cat", "case")).places;
    expect(found).toEqual([["", "x cat", "", "1"]]);
    const root = document.createElement("div");
    root.innerHTML =
      "<table><tr><td>x</td> <td>cat</td></tr> <tr><td id='right'>x cat</td></tr></table>";
    expect(_highlightFoundText(root, found[0]).closest("td").id).toEqual(
      "right",
    );
  });

  it("saves a link for every match, in the order of the list", async () => {
    Search._text = {
      cats: [["cats", "Cats", "cat, cat", "x cat"]],
      dogs: [["dogs", "Dogs", "A cat."]],
    };
    await search("cat", "case");
    const links = SearchMatches.links.map((link) => new URL(link));
    expect(
      links.map((url) => [
        url.pathname.split("/").at(-1),
        ...url.searchParams.getAll("found"),
      ]),
    ).toEqual([
      ["cats.html", "", "cat", ", cat"],
      ["cats.html", "cat, ", "cat", ""],
      ["cats.html", "x ", "cat", ""],
      ["dogs.html", "A ", "cat", "."],
    ]);
    await search("nothing");
    expect(SearchMatches.links).toEqual([]);
  });

  it("finds only the same case with case sensitive", async () => {
    expect((await search("Cat", "case")).titles).toEqual(["Cats"]);
    expect((await search("CAT", "case")).titles).toEqual([]);
  });

  // A translated block is a pair: the translated text and the original text.
  describe("in a translation", () => {
    beforeEach(() => {
      Search._index = { ...index, titles: ["网格", "编辑模式"] };
      Search._text = {
        cats: [
          ["cats", ["网格", "Mesh"], ["在编辑模式下。", "In Edit Mode only."]],
          ["food", ["面", "Face"], "Open Edit Mode."],
          ["names", ["重点", "Edit Mode Keys"], "快捷键 Tab"],
        ],
        dogs: [["dogs", ["编辑模式", "Edit Mode"], ["文字", "Text"]]],
      };
    });

    it("finds the translated text", async () => {
      const { titles, matches } = await search("编辑模式");
      expect(titles).toEqual(["编辑模式", "网格"]);
      expect(matches).toEqual(["编辑模式"]);
    });

    it("finds the original text, and shows it with the page's title", async () => {
      const { titles, links, matches, places } = await search("edit mode");
      // First the headings, then the translated text, then the original text.
      expect(titles).toEqual(["编辑模式", "网格 > 重点", "网格 > 面", "网格"]);
      expect(links).toEqual([
        "dogs.html",
        "cats.html#names",
        "cats.html#food",
        "cats.html",
      ]);
      expect(matches).toEqual(Array(4).fill("Edit Mode"));
      // The page does not have the original text: highlight its translation.
      expect(places.map((place) => place[1])).toEqual([
        "编辑模式",
        "重点",
        "Edit Mode",
        "在编辑模式下。",
      ]);
    });

    it("finds the original text of an empty translation", async () => {
      Search._text = { cats: [["cats", ["", "Zebra"], "x"]] };
      const { titles, places } = await search("zebra");
      expect(titles).toEqual(["网格"]);
      expect(places).toEqual([["", "", ""]]);
    });

    it("uses the other options for the original text", async () => {
      expect((await search("edit mode", "case")).titles).toEqual([]);
      expect((await search("Fac", "word")).titles).toEqual([]);
      expect((await search("^Face$", "regex")).titles).toEqual(["网格 > 面"]);
    });
  });

  describe("whole word", () => {
    it("leaves out parts of words", async () => {
      const { titles } = await search("cat", "word");
      expect(titles).toEqual(["Cats", "Cats > Tên", "Dogs"]);
    });

    it("knows letters with accents", async () => {
      // "\b" of JavaScript would see the end of a word before the "ê".
      expect((await search("Bi", "word")).titles).toEqual([]);
      expect((await search("Biên", "word")).matches).toEqual(["Biên"]);
    });
  });

  describe("regular expression", () => {
    it("finds the pattern", async () => {
      expect((await search("[cm]at\\.", "regex")).matches).toEqual([
        "mat.",
        "cat.",
        "cat.",
      ]);
    });

    it("knows letters with accents", async () => {
      const { matches } = await search("\\bBi\\w+", "regex");
      expect(matches).toEqual(["Biên", "Biển"]);
    });

    it("allows a backslash before all punctuation", async () => {
      const text = `it's "a" b-c, d!`;
      Search._text = { cats: [["cats", "Cats", text]] };
      const { matches, notices } = await search(
        `it\\'s \\"a\\" b\\-c\\, d\\!`,
        "regex",
      );
      expect(notices).toEqual([]);
      expect(matches).toEqual([text]);
    });

    it("does not make a range with \\w in brackets", async () => {
      Search._text = { cats: [["cats", "Cats", "a ` b"]] };
      expect((await search("^[\\w-z ]+$", "regex")).matches).toEqual([]);
      Search._text = { cats: [["cats", "Cats", "a?b=c;d"]] };
      expect((await search("^[.-\\w]+$", "regex")).matches).toEqual([]);
    });

    it("works with case sensitive and whole word", async () => {
      const { titles } = await search("c.t", "regex", "case", "word");
      expect(titles).toEqual(["Cats > Tên", "Dogs"]);
    });

    it("searches an invalid pattern as typed, and says so", async () => {
      const { matches, notices } = await search("(cheap", "regex");
      expect(matches).toEqual(["(cheap"]);
      expect(notices.length).toEqual(1);
    });

    it("stops a pattern that takes too long", async () => {
      // This tries every way to split the letters, which takes far too long.
      Search._text = { cats: [["cats", "Cats", "a".repeat(100) + "b"]] };
      const { titles, status } = await search("(a+)+c", "regex");
      expect(titles).toEqual([]);
      expect(status).toContain("took too long");
    }, 10_000);
  });

  // Words from the translations of Blender.
  describe("languages", () => {
    // prettier-ignore
    const words = [
      ["Vietnamese", "Điểm Đỉnh"],
      ["Hindi", "एफ़"],
      ["Chinese", "類型"],
      ["Russian", "Случайный"],
      ["Korean", "머티리얼"],
      ["Japanese", "ポリゴン"],
      ["Tamil", "குறிச்சொற்கள்"],
      ["Malayalam", "കോൺ"],
      ["Lithuanian", "Tekstūra"],
      ["Azerbaijani", "Axtarış"],
      ["Kyrgyz", "Чийки"],
      ["Belarusian", "Доўга"],
      ["Greek", "Υλικό"],
      ["Slovak", "Vyhľadať"],
      ["Chinese", "网格"],
      ["Georgian", "მეში"],
      ["Thai", "ค้นหา"],
      ["Persian", "حذف"],
      ["Arabic", "ابحث"],
      ["Hebrew", "צלע"],
      ["Urdu", "جال"],
      ["Abkhaz", "Аҿарҧага"],
      ["Serbian", "Ивица"],
      ["Swahili", "Ukingo"],
    ];
    for (const [language, word] of words) {
      it(`finds a word in ${language}`, async () => {
        Search._text = { cats: [["cats", "Cats", `1 ${word} 2`]] };
        for (const option of ["case", "word", "regex"])
          expect((await search(word, option)).matches).toEqual([word]);
      });
    }
  });

  it("finds characters only as they are typed", async () => {
    // The last one looks the same, but its accent is a separate character.
    const words = ["doesn't", "doesn’t", '"cat"', "“cat”", "...", "…", "Biên"];
    words.push("Bie\u0302n");
    for (const word of words) {
      Search._text = { cats: [["cats", "Cats", words.join(" | ")]] };
      expect((await search(word)).matches).toEqual([word]);
    }
  });

  it("uses the scoring function of the site", async () => {
    Scorer.score = ([, title, , , score]) => (title === "Dogs" ? 100 : score);
    const { titles } = await search("cat");
    delete Scorer.score;
    expect(titles).toEqual(["Dogs", "Cats", "Cats > Food", "Cats > Tên"]);
  });

  it("says that the search failed if its worker has an error", async () => {
    // Such as when the Content Security Policy of the site does not allow it.
    const worker = {
      postMessage: () => worker.onerror(),
      terminate: jasmine.createSpy("terminate"),
    };
    spyOn(window, "Worker").and.returnValue(worker);
    const { titles, status } = await search("cat");
    expect(titles).toEqual([]);
    expect(status).toEqual("The search failed.");
    expect(worker.terminate).toHaveBeenCalled();
  });

  describe("while searchtext.js is loading", () => {
    let script;

    beforeEach(() => {
      Search._index = null;
      Search._text = null;
      SearchOptions.stemmer = false;
      // Keep the script, so that the browser does not load it.
      spyOn(document.body, "appendChild").and.callFake((el) => (script = el));
      spyOn(Search, "queryText").and.callThrough();
      Search.performSearch("mat");
    });

    it("waits for the text, and not only for the index", async () => {
      expect(script.src).toMatch(/searchtext\.js$/);
      Search.setIndex(index);
      expect(Search.queryText).not.toHaveBeenCalled();
      expect(progressBar().hidden).toBeFalse();
      Search.setText(text);
      await searchEnd();
      expect(page.querySelector("#search-results li a").textContent).toEqual(
        "Cats",
      );
    });

    it("says so if the file is missing", () => {
      script.onerror();
      expect(Search.status.textContent).toEqual(
        "The text to search could not be loaded.",
      );
      expect(progressBar().hidden).toBeTrue();
      // The index does not start the search again.
      Search.setIndex(index);
      expect(Search.queryText).not.toHaveBeenCalled();
    });
  });

  it("has a progress bar from 0 to 1, also with the stemmer", async () => {
    const names = ["a", "b", "c", "d"];
    Search._index = {
      docnames: names,
      filenames: names,
      titles: names,
      alltitles: {},
      indexentries: {},
      objects: {},
      objnames: {},
      terms: { cat: [0, 1, 2, 3] },
      titleterms: {},
    };
    // The pages of the results do not exist.
    DOCUMENTATION_OPTIONS.SHOW_SEARCH_SUMMARY = false;
    const values = [];
    const showProgress = Search.showProgress;
    spyOn(Search, "showProgress").and.callFake((value) => {
      showProgress(value);
      values.push(progressBar().value);
    });
    expect((await search("cat", "stemmer")).titles).toEqual(names);
    localStorage.removeItem("sphinx_highlight_terms");
    expect(values).toEqual([0, 0.25, 0.5, 0.75, 1]);
  });

  it("shows the progress of the worker without the stemmer", async () => {
    const names = ["a", "b", "c", "d"];
    Search._index = { docnames: names, filenames: names, titles: names };
    Search._text = Object.fromEntries(
      names.map((name) => [name, [[name, name, "A cat."]]]),
    );
    const values = [];
    // Run the code of the worker on this page, so that no timing is involved.
    const worker = {
      terminate: jasmine.createSpy("terminate"),
      postMessage: (data) => {
        const self = {
          postMessage: (answer) => {
            worker.onmessage({ data: answer });
            if (answer.progress !== undefined) values.push(progressBar().value);
          },
        };
        const source = `(${_textSearchWorker})(${_escapeRegExp});`;
        new Function("self", source)(self);
        self.onmessage({ data });
      },
    };
    spyOn(window, "Worker").and.returnValue(worker);

    const { titles, status } = await search("cat");
    expect(values[0]).toEqual(0);
    expect(values).toEqual([...values].sort((a, b) => a - b));
    expect(values.some((value) => value > 0 && value < 1)).toBeTrue();
    expect(titles).toEqual(names);
    expect(status).toContain("found 4 results on 4 pages");
    expect(progressBar().hidden).toBeTrue();
    expect(worker.terminate).toHaveBeenCalled();
  });

  describe("when the search page is opened", () => {
    let address;
    let firstDefaults;
    let showPage;

    beforeEach(() => {
      address = window.location.href;
      firstDefaults = { ..._defaultSearchOptions };
      // Keep the listener here, so that it does not stay on the test page.
      spyOn(window, "addEventListener").and.callFake((name, listener) => {
        if (name === "pageshow") showPage = listener;
      });
      spyOn(Search, "reload");
      spyOn(Search, "performSearch").and.callFake(
        () => (Search._options = { ...SearchOptions }),
      );
    });

    afterEach(() => {
      window.history.replaceState(null, "", address);
      Object.assign(_defaultSearchOptions, firstDefaults);
      delete DOCUMENTATION_OPTIONS.SEARCH_STEMMER;
    });

    it("uses html_search_stemmer for a new search", () => {
      window.history.replaceState(null, "", "?q=cat");
      for (const isOn of [false, true]) {
        DOCUMENTATION_OPTIONS.SEARCH_STEMMER = isOn;
        Search.init();
        expect(Search._options.stemmer).toBe(isOn);
        expect(page.querySelector('[name="stemmer"]').checked).toBe(isOn);
      }
    });

    it("searches again after the Back button if the options are new", () => {
      window.history.replaceState(null, "", "?q=cat");
      Search.init();
      showPage({ persisted: true });
      expect(Search.reload).not.toHaveBeenCalled();
      // The reader changes an option on a later page, and then goes back.
      const later = { ...SearchOptions, stemmer: false };
      sessionStorage.setItem(Search.optionsKey, JSON.stringify(later));
      // A page that is loaded has the new options already.
      showPage({ persisted: false });
      expect(Search.reload).not.toHaveBeenCalled();
      showPage({ persisted: true });
      expect(Search.reload).toHaveBeenCalledTimes(1);
    });
  });

  it("counts the results and pages in the status", async () => {
    expect((await search("cat")).status).toEqual(
      "Search finished, found 4 results on 2 pages.",
    );
    expect((await search("i", "case")).status).toEqual(
      "Search finished, found 2 results on one page.",
    );
    expect((await search("mat")).status).toEqual(
      "Search finished, found one result.",
    );
  });

  describe("long lists", () => {
    const more = () => page.querySelector(".search-more");
    const links = () => [...page.querySelectorAll("#search-results li a")];

    /** Search a page with this number of sections that have a match. */
    const searchSections = async (count) => {
      const section = (_, i) => [`s${i}`, `Part ${1000 + i}`, "A cat."];
      Search._text = { cats: Array.from({ length: count }, section) };
      return search("cat");
    };

    it("have no button for up to 100 results", async () => {
      expect((await searchSections(100)).titles.length).toEqual(100);
      expect(more()).toBeNull();
    });

    it("show 100 more results for each click", async () => {
      const { titles, status } = await searchSections(250);
      expect(titles.length).toEqual(100);
      // The status has the number of all results.
      expect(status).toContain("250 results");
      expect(more().textContent).toEqual("Show More (150 left)");

      more().click();
      expect(links().length).toEqual(200);
      expect(more().textContent).toEqual("Show More (50 left)");
      // The keyboard continues at the first new result.
      expect(document.activeElement).toBe(links()[100]);

      more().click();
      expect(links().length).toEqual(250);
      expect(more()).toBeNull();
      expect(document.activeElement).toBe(links()[200]);
    });

    it("keep the order, without missing or repeated results", async () => {
      await searchSections(250);
      while (more()) more().click();
      const names = links().map((el) => el.textContent);
      expect(new Set(names).size).toEqual(250);
      // The page itself is first, and the others are sorted by name.
      expect(names.slice(1)).toEqual(names.slice(1).sort());
    });
  });

  it("works in themes that use the id of the form for something else", async () => {
    const field =
      '<form><input type="search" id="search-form" name="q"></form>';
    const form = '<form id="search-form"><input type="search" name="q"></form>';
    for (const html of [field, form]) {
      page.querySelector("form").outerHTML = html;
      Search.readAddress();
      Search.watchOptions();
      Search.disableUnusedOptions();
      expect(SearchOptions).toEqual(_defaultSearchOptions);
      expect((await search("costs 3.50")).titles).toEqual(["Cats"]);
    }
  });

  it("finds its options if the theme has another form with the same id", () => {
    const other =
      '<form id="search-form"><input type="search" name="q"></form>';
    page.insertAdjacentHTML("afterbegin", other);
    SearchOptions.stemmer = true;
    Search.disableUnusedOptions();
    expect(page.querySelector('[name="case"]').disabled).toBeTrue();
  });

  it("is not used if the site has no full text", () => {
    const address = window.location.href;
    window.history.replaceState(null, "", "?stemmer=0");
    Search.readAddress();
    expect(SearchOptions.stemmer).toBeFalse();
    DOCUMENTATION_OPTIONS.SEARCH_FULL_TEXT = false;
    Search.readAddress();
    delete DOCUMENTATION_OPTIONS.SEARCH_FULL_TEXT;
    window.history.replaceState(null, "", address);
    expect(SearchOptions.stemmer).toBeTrue();
  });

  describe("options of the form", () => {
    const click = (name) => page.querySelector(`[name="${name}"]`).click();
    const disabled = () =>
      [...page.querySelectorAll("input:disabled")].map((el) => el.name);

    beforeEach(() => {
      Object.assign(SearchOptions, _defaultSearchOptions);
      Search.disableUnusedOptions();
      Search.watchOptions();
    });

    it("are only available without the stemmer", () => {
      expect(disabled()).toEqual(["case", "word", "regex"]);
      click("stemmer");
      expect(disabled()).toEqual([]);
      click("case");
      expect(SearchOptions.case).toBeTrue();
      click("stemmer");
      expect(disabled()).toEqual(["case", "word", "regex"]);
    });

    it("send stemmer=0 when the stemmer is off", () => {
      const form = document.getElementById("search-form");
      expect(new FormData(form).get("stemmer")).toEqual("on");
      click("stemmer");
      expect(new FormData(form).get("stemmer")).toEqual("0");
    });

    describe("are remembered", () => {
      let address;
      beforeEach(() => (address = window.location.href));
      afterEach(() => window.history.replaceState(null, "", address));

      /** Open the search page with this address, and return the options that are on. */
      const open = (query) => {
        window.history.replaceState(null, "", query);
        Search.readAddress();
        const isOn = (name) => SearchOptions[name];
        for (const box of page.querySelectorAll("[type=checkbox]"))
          expect(box.checked).toBe(isOn(box.name));
        return Object.keys(SearchOptions).filter(isOn).sort();
      };

      it("until they are clicked again", () => {
        // The search field of the sidebar only sends the text.
        expect(open("?q=cat")).toEqual(["stemmer"]);
        for (const name of ["stemmer", "case", "word", "regex"]) click(name);
        expect(open("?q=cat")).toEqual(["case", "regex", "word"]);
        click("regex");
        expect(open("?q=cat")).toEqual(["case", "word"]);
        // Such as after the Back button, or when the page is loaded again.
        expect(open("?q=cat&stemmer=1")).toEqual(["case", "word"]);
        click("stemmer");
        expect(open("?q=cat")).toContain("stemmer");
      });

      it("but only after a click, and not from a link", () => {
        expect(open("?q=cat&stemmer=0&case=1")).toEqual(["case"]);
        expect(open("?q=cat")).toEqual(["stemmer"]);
      });

      it("but not used in themes without the checkboxes", () => {
        click("stemmer");
        page.querySelector("form").remove();
        expect(open("?q=cat")).toEqual(["stemmer"]);
      });

      it("but not needed if the storage is blocked or damaged", () => {
        sessionStorage.setItem(Search.optionsKey, "{damaged");
        expect(open("?q=cat")).toEqual(["stemmer"]);
        spyOn(Storage.prototype, "getItem").and.throwError("blocked");
        spyOn(Storage.prototype, "setItem").and.throwError("blocked");
        click("stemmer");
        expect(SearchOptions.stemmer).toBeFalse();
        expect(disabled()).toEqual([]);
        expect(open("?q=cat")).toEqual(["stemmer"]);
      });

      it("and are used for the same text again", () => {
        // On the search page, the form of the sidebar has the address "#". The
        // browser does not load the page again if only this is new.
        const sidebar = '<form id="sidebar" action="#"><input name="q"></form>';
        page.insertAdjacentHTML("beforeend", sidebar);
        open("?q=cat");
        expect(document.getElementById("sidebar").action).toEqual(
          SearchMatches.pageOf(window.location),
        );
      });
    });
  });
});
