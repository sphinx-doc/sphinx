describe("highlightText", function () {
  const cyrillicTerm = "шеллы";
  const umlautTerm = "gänsefüßchen";

  it("should highlight text incl. special characters correctly in HTML", function () {
    const highlightTestSpan = new DOMParser().parseFromString(
      "<span>This is the шеллы and Gänsefüßchen test!</span>",
      "text/html",
    ).body.firstChild;
    _highlightText(highlightTestSpan, cyrillicTerm, "highlighted");
    _highlightText(highlightTestSpan, umlautTerm, "highlighted");
    const expectedHtmlString =
      'This is the <span class=\"highlighted\">шеллы</span> and '
      + '<span class=\"highlighted\">Gänsefüßchen</span> test!';
    expect(highlightTestSpan.innerHTML).toEqual(expectedHtmlString);
  });

  it("should highlight text incl. special characters correctly in SVG", function () {
    const highlightTestSvg = new DOMParser().parseFromString(
      '<span id="svg-highlight-test">'
        + '<svg xmlns="http://www.w3.org/2000/svg" height="50" width="500">'
        + '<text x="0" y="15">'
        + "This is the шеллы and Gänsefüßchen test!"
        + "</text>"
        + "</svg>"
        + "</span>",
      "text/html",
    ).body.firstChild;
    _highlightText(highlightTestSvg, cyrillicTerm, "highlighted");
    _highlightText(highlightTestSvg, umlautTerm, "highlighted");
    /* Note wild cards and ``toMatch``; allowing for some variability
       seems to be necessary, even between different FF versions */
    const expectedSvgString =
      '<svg xmlns="http://www.w3.org/2000/svg" height="50" width="500">'
      + '<rect x=".*" y=".*" width=".*" height=".*" class="highlighted"/>'
      + '<rect x=".*" y=".*" width=".*" height=".*" class="highlighted"/>'
      + '<text x=".*" y=".*">This is the <tspan>шеллы</tspan> and '
      + "<tspan>Gänsefüßchen</tspan> test!</text></svg>";
    expect(
      new XMLSerializer().serializeToString(highlightTestSvg.firstChild),
    ).toMatch(new RegExp(expectedSvgString));
  });
});

describe("the text found by an exact search", () => {
  let root;

  beforeEach(() => {
    root = document.createElement("div");
    document.body.append(root);
  });

  afterEach(() => root.remove());

  /** Highlight the text, and return the page with "[...]" for each span. */
  const highlight = (html, ...found) => {
    root.innerHTML = html;
    const first = _highlightFoundText(root, found);
    expect(first).toBe(root.querySelector(".highlighted"));
    for (const span of root.querySelectorAll(".highlighted"))
      span.textContent = `[${span.textContent}]`;
    return root.textContent;
  };

  it("is highlighted at the right place", () => {
    const html = "<p>Edit Mode</p><p>In Edit Mode only.</p>";
    expect(highlight(html, "In ", "Edit Mode", " only.")).toEqual(
      "Edit ModeIn [Edit Mode] only.",
    );
  });

  it("can have line breaks, links and bold words", () => {
    const html = "<p>Use  <b>Edit</b>\n <a>Mode</a> now</p>";
    expect(highlight(html, "Use ", "Edit Mode n", "ow")).toEqual(
      "Use  [Edit]\n [Mode][ n]ow",
    );
  });

  it("can be in all languages", () => {
    for (const word of ["编辑模式", "Biên", "Bie\u0302n", "एफ़", "حذف", "😀"])
      expect(highlight(`<p>1${word}2</p>`, "1", word, "2")).toEqual(
        `1[${word}]2`,
      );
  });

  it("is found without the text around it, or not at all", () => {
    expect(highlight("<p>a cat</p>", "x", "cat", "y")).toEqual("a [cat]");
    expect(highlight("<p>a Cat</p>", "", "cat", "")).toEqual("a Cat");
    expect(highlight("<p>a cat</p>", "", "", "")).toEqual("a cat");
  });

  it("can be one of several with the same text around them", () => {
    const html = "<p>a cat</p> <p>cat</p> <p>a cat</p>";
    expect(highlight(html, "", "cat", "", "1")).toEqual("a cat [cat] a cat");
    expect(highlight(html, "a ", "cat", "", "1")).toEqual("a cat cat a [cat]");
    // If the page has fewer of them, it is the last one.
    expect(highlight(html, "a ", "cat", "", "5")).toEqual("a cat cat a [cat]");
  });

  it("is found with only the text before or after it", () => {
    // The page can have more than the saved text, such as the "[" of a citation.
    const html = "<p>cat</p> <p>the cat. <a>[1]</a></p> <p>[2] cat food</p>";
    expect(highlight(html, "the ", "cat", ". 1")).toEqual(
      "cat the [cat]. [1] [2] cat food",
    );
    expect(highlight(html, "2 ", "cat", " food")).toEqual(
      "cat the cat. [1] [2] [cat] food",
    );
  });

  it("ignores line numbers and the brackets of footnotes", () => {
    const line = (number, text) =>
      `<span class="linenos">${number}</span>${text}\n`;
    const code = `<pre>${line(1, "a = 1")}${line(2, "cat = 2")}${line(3, "b = 3")}</pre>`;
    expect(
      highlight(`<p>cat</p>${code}`, "a = 1 ", "cat", " = 2 b = 3"),
    ).toEqual("cat1a = 1\n2[cat] = 2\n3b = 3\n");
    const note = (number) =>
      `<a><span class="fn-bracket">[</span>${number}<span class="fn-bracket">]</span></a>`;
    const html = `<p>The cat. ${note(1)}</p> <p>The cat. ${note(2)}</p>`;
    expect(highlight(html, "The ", "cat", ". 2")).toEqual(
      "The cat. [1] The [cat]. [2]",
    );
  });

  it("is not in scripts and buttons", () => {
    const html = "<script>cat</script><button>cat</button><p>cat</p>";
    expect(highlight(html, "", "cat", "")).toEqual("catcat[cat]");
  });

  it("is not in lists of contents", () => {
    // The build leaves these lists out of searchtext.js.
    const html =
      '<nav class="contents"><p>Contents</p><ul><li>cat</li></ul></nav>'
      + '<div class="toctree-wrapper compound"><ul><li>cat</li></ul></div>'
      + "<p>cat</p>";
    expect(highlight(html, "", "cat", "")).toEqual("Contentscatcat[cat]");
  });
});

describe("the places to stop at after a search with the stemmer", () => {
  const find = (html, ...terms) => {
    const root = document.createElement("div");
    root.innerHTML = html;
    terms.forEach((term) => _highlightText(root, term, "highlighted"));
    return _findStops(root, terms).map((span) => span.closest("p").id);
  };
  const html =
    '<p id="a">Utah</p><p id="b">The <a>Utah Teapot</a></p><p id="c">Teapot</p>'
    + '<p id="d">Teapot, Utah</p>';

  it("are the blocks with all words", () => {
    expect(find(html, "utah", "teapot")).toEqual(["b", "d"]);
  });

  it("are all blocks with a word if none has all", () => {
    expect(find(html, "teapot", "bunny")).toEqual(["b", "c", "d"]);
    expect(find(html, "bunny")).toEqual([]);
  });
});

describe("the keys for the next and previous match", () => {
  const here = SearchMatches.pageOf(window.location);
  const other = new URL("other.html", here).href;
  let root;
  let opened;

  beforeEach(() => {
    root = document.createElement("main");
    root.innerHTML =
      '<section id="s1"><p>a cat</p></section><section id="s2"><p>the cat</p></section>';
    document.body.prepend(root);
    opened = [];
    DOCUMENTATION_OPTIONS.ENABLE_SEARCH_SHORTCUTS = true;
    spyOn(SearchMatches, "openPage").and.callFake((url) =>
      opened.push(String(url)),
    );
    // Do not change the address of the test page.
    spyOn(window.history, "replaceState");
  });

  afterEach(() => {
    root.remove();
    SearchMatches.save([]);
    localStorage.removeItem(SearchMatches._fromEndKey);
    delete DOCUMENTATION_OPTIONS.ENABLE_SEARCH_SHORTCUTS;
  });

  const press = (key, modifiers = { ctrlKey: true }) => {
    const options = { key, bubbles: true, cancelable: true, ...modifiers };
    const event = new KeyboardEvent("keydown", options);
    document.body.dispatchEvent(event);
    return event.defaultPrevented;
  };

  const marked = () =>
    root.querySelector(".highlighted")?.closest("section").id;

  it("go through the list, also to other pages, and around", () => {
    const first = `${here}?found=a+&found=cat&found=#s1`;
    const second = `${here}?found=the+&found=cat&found=#s2`;
    const third = `${other}?found=&found=cat&found=`;
    SearchMatches.save([first, second, third]);
    press("ArrowDown");
    expect(marked()).toEqual("s1");
    press("ArrowDown");
    expect(marked()).toEqual("s2");
    expect(root.querySelectorAll(".highlighted").length).toEqual(1);
    press("ArrowDown");
    expect(opened).toEqual([third]);
    press("ArrowUp");
    expect(marked()).toEqual("s1");
    press("ArrowUp");
    expect(opened).toEqual([third, third]);
    press("Home");
    expect(marked()).toEqual("s1");
    press("End");
    expect(opened.length).toEqual(3);
  });

  it("work with Ctrl, Alt or both, but not alone or in a field", () => {
    SearchMatches.save([other]);
    expect(press("ArrowDown", { ctrlKey: true })).toBeTrue();
    expect(press("ArrowDown", { altKey: true })).toBeTrue();
    expect(press("End", { ctrlKey: true, altKey: true })).toBeTrue();
    expect(press("ArrowDown", {})).toBeFalse();
    expect(press("ArrowDown", { ctrlKey: true, shiftKey: true })).toBeFalse();
    root.innerHTML = "<input>";
    root.firstChild.focus();
    expect(press("ArrowDown")).toBeFalse();
    // Also if the browser window does not have the focus.
    root.firstChild.blur();
    const options = { key: "ArrowDown", altKey: true, bubbles: true };
    root.firstChild.dispatchEvent(new KeyboardEvent("keydown", options));
    expect(opened.length).toEqual(3);
  });

  it("do nothing if the site has turned the search shortcuts off", () => {
    SearchMatches.save([other]);
    DOCUMENTATION_OPTIONS.ENABLE_SEARCH_SHORTCUTS = false;
    expect(press("ArrowDown")).toBeFalse();
    expect(opened).toEqual([]);
  });

  it("know the place of a page that is opened from the list", () => {
    /** Save a list, and load it as the next page does. Return the place. */
    const loadAfter = (links, terms) => {
      SearchMatches.save(links, terms);
      Object.assign(SearchMatches, { links: [], terms: "", index: -1 });
      SearchMatches.load();
      expect(SearchMatches.links).toEqual(links);
      return SearchMatches.index;
    };
    expect(loadAfter([other, window.location.href])).toEqual(1);
    expect(loadAfter([other, `${here}#s1`], "cat")).toEqual(1);
    expect(loadAfter([other], "cat")).toEqual(-1);

    // A reload has lost the match in the address, but not the saved place.
    const { state } = window.history;
    window.history.replaceState.and.callThrough();
    window.history.replaceState({ searchMatch: 1 }, "");
    const index = loadAfter([other, `${here}?found=&found=cat&found=#s1`]);
    window.history.replaceState(state, "");
    expect(index).toEqual(1);
  });

  it("start inside the anchor of a result, or stay at it", () => {
    root.innerHTML =
      '<p id="p1">cat</p><p><span id="empty"></span></p>'
      + '<p id="p2">cat</p><p id="end">dog</p>';
    _highlightText(root, "cat", "highlighted");
    const scrolled = spyOn(Element.prototype, "scrollIntoView");
    const startAt = (id) => {
      root.querySelector(".current-match")?.classList.remove("current-match");
      SearchMatches.initStops(root, ["cat"], document.getElementById(id));
      return root.querySelector(".current-match")?.closest("p").id;
    };
    expect(startAt("none")).toEqual("p1");
    expect(startAt("p2")).toEqual("p2");
    expect(scrolled).toHaveBeenCalledTimes(2);
    // The target of an index entry is empty, and between the matches 0 and 1.
    expect(startAt("empty")).toBeUndefined();
    expect(SearchMatches.stop).toEqual(0.5);
    expect(startAt("end")).toBeUndefined();
    expect(SearchMatches.stop).toEqual(1.5);
    expect(scrolled).toHaveBeenCalledTimes(2);
  });

  it("go to the nearest match from an anchor without a match", () => {
    root.innerHTML =
      '<p id="p1">cat</p><p id="p2">cat</p><p id="middle">dog</p>'
      + '<p id="p3">cat</p><p id="p4">cat</p>';
    SearchMatches.save([here], "cat");
    SearchMatches.index = 0;
    _highlightText(root, "cat", "highlighted");
    const pressAt = (id, ...keys) => {
      root.querySelector(".current-match")?.classList.remove("current-match");
      SearchMatches.initStops(root, ["cat"], document.getElementById(id));
      keys.forEach((key) => press(key));
      return root.querySelector(".current-match").closest("p").id;
    };
    expect(pressAt("middle", "ArrowUp")).toEqual("p2");
    expect(pressAt("middle", "ArrowDown")).toEqual("p3");
    expect(pressAt("middle", "ArrowUp", "ArrowUp")).toEqual("p1");
    expect(pressAt("middle", "ArrowUp", "ArrowDown")).toEqual("p3");
  });

  it("do nothing without a list", () => {
    SearchMatches.save([]);
    expect(press("ArrowDown")).toBeFalse();
  });

  it("go through the places of a page after a search with the stemmer", () => {
    // The second link is to the same page.
    SearchMatches.save([here, `${here}#s2`, other], "cat");
    expect(SearchMatches.links).toEqual([here, other]);
    SearchMatches.index = 0;
    _highlightText(root, "cat", "highlighted");
    SearchMatches.initStops(root, ["cat"]);
    const current = () =>
      root.querySelector(".current-match").closest("section").id;
    expect(current()).toEqual("s1");
    press("ArrowDown");
    expect(current()).toEqual("s2");
    press("ArrowDown");
    expect(opened).toEqual([`${other}?highlight=cat`]);
    // The page before the first one is the last one, from its end.
    press("Home");
    press("ArrowUp");
    expect(opened.length).toEqual(2);
    SearchMatches.initStops(root, ["cat"]);
    expect(current()).toEqual("s2");
  });
});
