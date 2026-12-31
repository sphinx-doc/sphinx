describe("Search history", () => {
  const KEY = "sphinx_search_history";
  let savedTexts;
  let page;

  /** Add a search field, as on a new page. */
  const newField = (value = "") => {
    const form = document.createElement("form");
    form.innerHTML = '<input type="search" name="q">';
    // Stay on this page when the form is sent.
    form.addEventListener("submit", (event) => event.preventDefault());
    page.append(form);
    const field = form.elements.q;
    field.value = value;
    new SearchHistory(field);
    return field;
  };
  const searchFor = (field, text) => {
    field.value = text;
    field.form.requestSubmit();
  };
  /** Press a key, and return the text in the field. */
  const press = (field, key, options = {}) => {
    const init = {
      key,
      bubbles: true,
      cancelable: true,
      ...options,
    };
    field.dispatchEvent(new KeyboardEvent("keydown", init));
    return field.value;
  };
  /** Open the list with the keyboard. */
  const open = (field) => press(field, "ArrowDown", { altKey: true });
  const stored = () => JSON.parse(localStorage.getItem(KEY));

  beforeEach(() => {
    savedTexts = localStorage.getItem(KEY);
    localStorage.removeItem(KEY);
    // A real page starts without texts, but all tests are on the same page.
    SearchHistory.texts = [];
    page = document.body.appendChild(document.createElement("div"));
  });

  afterEach(() => {
    page.remove();
    if (savedTexts === null) localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, savedTexts);
  });

  it("goes to older texts with down and newer ones with up, in a circle", () => {
    const field = newField();
    for (const text of ["one", "two", "three"]) searchFor(field, text);
    // The last text is shown already, and opening the list does not change it.
    expect(open(field)).toEqual("three");
    expect(press(field, "ArrowDown")).toEqual("two");
    expect(press(field, "ArrowDown")).toEqual("one");
    expect(press(field, "ArrowDown")).toEqual("three");
    expect(press(field, "ArrowUp")).toEqual("one");
    expect(press(field, "ArrowUp")).toEqual("two");
    // From a new text, down goes to the newest text, and up to the oldest.
    for (const [key, text] of [
      ["ArrowDown", "three"],
      ["ArrowUp", "one"],
    ]) {
      const other = newField("new");
      open(other);
      expect(press(other, key)).toEqual(text);
    }
  });

  it("is the same for the fields of other pages", () => {
    const first = newField();
    const second = newField();
    searchFor(first, "one");
    open(second);
    expect(press(second, "ArrowUp")).toEqual("one");
    searchFor(first, "two");
    const third = newField("two");
    open(third);
    expect(press(third, "ArrowDown")).toEqual("one");
  });

  it("goes back to the typed text with Escape", () => {
    const field = newField();
    searchFor(field, "one");
    field.value = "dra";
    expect(open(field)).toEqual("dra");
    expect(press(field, "ArrowUp")).toEqual("one");
    expect(press(field, "Escape")).toEqual("dra");
    expect(stored()).toEqual(["one"]);
  });

  it("has each text once, and no empty text", () => {
    const field = newField();
    for (const text of ["one", "two", " ", "one"]) searchFor(field, text);
    expect(stored()).toEqual(["two", "one"]);
  });

  it("keeps the last 100 texts", () => {
    const field = newField();
    for (let i = 0; i < 103; i++) searchFor(field, `text ${i}`);
    expect(stored().length).toEqual(100);
    expect(stored()[0]).toEqual("text 3");
  });

  it("leaves other uses of the keys alone", () => {
    const field = newField();
    for (const text of ["one", "two"]) searchFor(field, text);
    for (const options of [
      {},
      { altKey: true, shiftKey: true },
      { altKey: true, ctrlKey: true },
      { altKey: true, metaKey: true },
      { altKey: true, isComposing: true },
    ])
      expect(press(field, "ArrowUp", options)).toEqual("two");
    expect(field.form.querySelector(".search-history").hidden).toBeTrue();
    // In an open list, they choose a suggestion while an input method is used.
    open(field);
    expect(press(field, "ArrowUp", { isComposing: true })).toEqual("two");
    expect(press(field, "ArrowLeft")).toEqual("two");
  });

  describe("list", () => {
    const listOf = (field) => field.form.querySelector(".search-history");
    const items = (field) =>
      [...listOf(field).children].map((el) => el.textContent);
    const marked = (field) =>
      listOf(field).querySelector('[aria-selected="true"]')?.textContent;
    /** A new field, after these searches on another page. */
    const fieldAfter = (...texts) => {
      const other = newField();
      for (const text of texts) searchFor(other, text);
      return newField();
    };

    const buttons = (field) => {
      const box = field.closest(".search-field, .search-history-row");
      return page.contains(box)
        ? box.parentNode.querySelectorAll(".search-history-spinner button")
        : [];
    };

    it("opens with the buttons, which then go up and down", () => {
      const other = newField();
      for (const text of ["one", "two", "three"]) searchFor(other, text);
      page.replaceChildren();
      const field = newField();
      const [up, down] = buttons(field);
      expect(listOf(field).hidden).toBeTrue();
      up.click();
      expect(listOf(field).hidden).toBeFalse();
      expect(field.getAttribute("aria-expanded")).toEqual("true");
      expect(document.activeElement).toBe(field);
      // The newest text is the first one.
      expect(items(field)).toEqual(["three", "two", "one"]);
      expect(marked(field)).toBeUndefined();
      expect([up.title, down.title]).toEqual([
        "Next search",
        "Previous search",
      ]);
      down.click();
      expect(field.value).toEqual("three");
      up.click();
      expect(field.value).toEqual("one");
      expect(marked(field)).toEqual("one");
    });

    it("shows the newest texts of a long list if none is marked", () => {
      // The height of the list depends on the space below the field.
      document.body.prepend(page);
      const texts = Array.from({ length: 60 }, (_, i) => `text ${i}`);
      const field = fieldAfter(...texts);
      const list = listOf(field);
      page.replaceChildren(field.closest(".search-history-row"));
      open(field);
      expect(list.scrollHeight).toBeGreaterThan(list.clientHeight);
      expect(list.firstElementChild.textContent).toEqual("text 59");
      expect(list.scrollTop).toBeLessThan(list.firstElementChild.offsetHeight);
      // The oldest text is at the other end, and the list scrolls to it.
      press(field, "ArrowUp");
      expect(field.value).toEqual("text 0");
      expect(list.scrollTop).toBeGreaterThan(0);
    });

    it("has the same order each time if the storage is blocked", () => {
      spyOn(Storage.prototype, "getItem").and.throwError("blocked");
      spyOn(Storage.prototype, "setItem").and.throwError("blocked");
      const field = fieldAfter("one", "two", "three");
      for (let i = 0; i < 2; i++) {
        open(field);
        expect(items(field)).toEqual(["three", "two", "one"]);
        press(field, "Escape");
      }
    });

    it("does not open with a click in the field, or its focus", () => {
      const field = fieldAfter("one");
      field.focus();
      field.click();
      expect(listOf(field).hidden).toBeTrue();
    });

    it("leaves the mouse wheel to the page", () => {
      const field = fieldAfter("one", "two");
      field.focus();
      open(field);
      const init = { deltaY: -120, bubbles: true, cancelable: true };
      // It returns true if nothing stopped the scrolling.
      for (const element of [field, listOf(field)])
        expect(element.dispatchEvent(new WheelEvent("wheel", init))).toBeTrue();
      expect(field.value).toEqual("");
    });

    it("says that there are no texts", () => {
      const field = newField();
      open(field);
      expect(items(field)).toEqual(["No previous searches"]);
      expect(press(field, "ArrowUp")).toEqual("");
      listOf(field).children[0].click();
      expect(field.value).toEqual("");
      expect(stored()).toBeNull();
    });

    it("has its buttons before the box of the search page", () => {
      const form = document.createElement("form");
      form.innerHTML = '<div class="search-field"><input name="q"></div>';
      page.append(form);
      new SearchHistory(form.elements.q);
      const spinner = form.querySelector(".search-field").previousSibling;
      expect(spinner.className).toEqual("search-history-spinner");
      expect(form.parentNode).toBe(page);
    });

    it("opens with Alt, and marks the text that the arrow keys show", () => {
      const field = fieldAfter("one", "two");
      for (const key of ["ArrowUp", "ArrowDown"]) {
        press(field, key, { altKey: true });
        expect(listOf(field).hidden).toBeFalse();
        expect(marked(field)).toBeUndefined();
        press(field, "Escape");
      }
      open(field);
      press(field, "ArrowDown");
      expect(marked(field)).toEqual("two");
      press(field, "ArrowDown");
      expect(marked(field)).toEqual("one");
      const { id } = listOf(field).children[1];
      expect(field.getAttribute("aria-activedescendant")).toEqual(id);
    });

    it("searches a text that is clicked", () => {
      const field = fieldAfter("one", "two");
      let searched = null;
      field.form.addEventListener("submit", () => (searched = field.value));
      open(field);
      listOf(field).children[1].click();
      expect(searched).toEqual("one");
      expect(listOf(field).hidden).toBeTrue();
      expect(stored()).toEqual(["two", "one"]);
    });

    it("closes with Escape, typing, or when the field is left", () => {
      const field = fieldAfter("one");
      field.value = "draft";
      open(field);
      expect(press(field, "Escape")).toEqual("draft");
      expect(listOf(field).hidden).toBeTrue();
      for (const name of ["input", "blur"]) {
        open(field);
        expect(listOf(field).hidden).toBeFalse();
        field.dispatchEvent(new Event(name));
        expect(listOf(field).hidden).toBeTrue();
      }
    });

    it("shows a text with HTML code as it is", () => {
      const field = fieldAfter("<img src=x>");
      open(field);
      expect(items(field)).toEqual(["<img src=x>"]);
      expect(listOf(field).querySelector("img")).toBeNull();
    });
  });

  it("leaves the arrow keys and the texts of an extension alone", () => {
    // Such an extension can turn this list off with html_search_history.
    const OTHER_KEY = "extension_search_history";
    localStorage.setItem(OTHER_KEY, '["other"]');
    const field = newField();
    searchFor(field, "one");
    const handled = [];
    field.addEventListener("keydown", (event) => {
      if (!event.defaultPrevented) handled.push(event.key);
    });
    press(field, "ArrowUp");
    press(field, "ArrowDown");
    expect(handled).toEqual(["ArrowUp", "ArrowDown"]);
    expect(field.value).toEqual("one");
    expect(stored()).toEqual(["one"]);
    expect(localStorage.getItem(OTHER_KEY)).toEqual('["other"]');
    localStorage.removeItem(OTHER_KEY);
  });

  it("works when the stored texts are damaged or blocked", () => {
    localStorage.setItem(KEY, "{damaged");
    const field = newField();
    open(field);
    expect(press(field, "ArrowUp")).toEqual("");
    spyOn(Storage.prototype, "getItem").and.throwError("blocked");
    spyOn(Storage.prototype, "setItem").and.throwError("blocked");
    for (const text of ["one", "two"]) searchFor(field, text);
    open(field);
    expect(press(field, "ArrowDown")).toEqual("one");
  });
});
