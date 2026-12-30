/*
 * The texts that were searched before, for all search fields of the site.
 *
 * 1. The two arrow buttons before a search field open the list of the texts, and
 *    so do Alt and the up or down arrow key. The newest text is the first one.
 * 2. In the open list, down shows an older text, and up a newer one. After the
 *    last one comes the first one, and the other way round.
 *    It is not searched until the form is sent, for example with Return.
 * 3. A click on a text in the list searches it.
 * 4. The search field of the sidebar and that of the search page share the texts.
 * 5. The texts are kept in the storage of the browser, and are not sent anywhere.
 */
"use strict";

class SearchHistory {
  // The number of texts to keep.
  static get maxTexts() {
    return 100;
  }

  // The name of the texts in the storage of the browser.
  static get storageKey() {
    return "sphinx_search_history";
  }

  // The texts from the oldest to the newest. If the browser does not allow to
  // store them, they are only kept until the page is closed.
  static texts = [];

  /**
   * Read the stored texts, which another page may have changed.
   */
  static load() {
    try {
      const stored = JSON.parse(localStorage.getItem(SearchHistory.storageKey));
      if (Array.isArray(stored))
        SearchHistory.texts = stored.filter((text) => typeof text === "string");
    } catch {
      // The storage is blocked or damaged.
    }
  }

  /**
   * Add a text as the newest one. If it is there already, it is moved.
   */
  static add(text) {
    if (!text.trim()) return;
    SearchHistory.load();
    const others = SearchHistory.texts.filter((other) => other !== text);
    // Keep the newest texts, which are at the end.
    SearchHistory.texts = [...others, text].slice(-SearchHistory.maxTexts);
    try {
      localStorage.setItem(
        SearchHistory.storageKey,
        JSON.stringify(SearchHistory.texts),
      );
    } catch {
      // The storage is blocked or full.
    }
  }

  /**
   * Add the list of texts to this search field.
   */
  constructor(field) {
    this.field = field;
    // The texts of the open list, from the newest to the oldest.
    this.shownTexts = [];
    // The place of the marked text, or -1 if none is marked.
    this.position = -1;
    // The text that was in the field when the list was opened.
    this.draft = "";
    this.list = this.makeList();
    this.addSpinner();

    field.form.addEventListener("submit", () => {
      SearchHistory.add(field.value);
      this.close();
    });
    field.addEventListener("keydown", (event) => this.onKeyDown(event));
    // The list would cover the page while another text is typed.
    field.addEventListener("input", () => this.close());
    field.addEventListener("blur", () => this.close());
    // Stay below the field when something moves it.
    window.addEventListener("resize", () => this.place());
    window.addEventListener("scroll", () => this.place(), true);
  }

  /**
   * Make the empty list. Its roles tell screen readers what the field shows.
   */
  makeList() {
    const list = document.createElement("ul");
    // Each list of the page needs its own id.
    const number = document.querySelectorAll(".search-history").length;
    list.id = `search-history-${number}`;
    list.classList.add("search-history");
    list.setAttribute("role", "listbox");
    list.setAttribute("aria-label", _("Previous searches"));
    list.hidden = true;
    // A popover is above everything else, and is not cut off by the sidebar.
    list.popover = "manual";
    // Keep the focus in the field, because the list closes without it.
    list.addEventListener("mousedown", (event) => event.preventDefault());
    list.addEventListener("click", (event) => {
      const item = event.target.closest("li");
      if (!item || item.getAttribute("aria-disabled") === "true") return;
      this.field.value = item.textContent;
      this.field.form.requestSubmit();
    });
    this.field.form.append(list);

    this.field.setAttribute("role", "combobox");
    this.field.setAttribute("aria-haspopup", "listbox");
    this.field.setAttribute("aria-controls", list.id);
    this.field.setAttribute("aria-expanded", "false");
    return list;
  }

  /**
   * Add the up and down buttons before the field.
   */
  addSpinner() {
    const spinner = document.createElement("span");
    spinner.classList.add("search-history-spinner");
    for (const [step, name] of [
      [-1, _("Next search")],
      [1, _("Previous search")],
    ]) {
      const button = document.createElement("button");
      button.type = "button";
      button.title = name;
      button.setAttribute("aria-label", name);
      // The keyboard has Alt and the arrow keys for it.
      button.tabIndex = -1;
      // Keep the focus in the field, because the list closes without it.
      button.addEventListener("mousedown", (event) => event.preventDefault());
      button.addEventListener("click", () => {
        this.field.focus();
        this.openOrMove(step);
      });
      spinner.append(button);
    }

    // On the search page, there is a place for it, see searchoptions.html.
    const box = this.field.closest(".search-field");
    if (box) {
      box.before(spinner);
      return;
    }
    // Other forms have the layout of the theme, so put it next to the form.
    const row = document.createElement("div");
    row.classList.add("search-history-row");
    this.field.form.before(row);
    row.append(spinner, this.field.form);
  }

  /**
   * Open the list, or go up (-1) or down (1) to another text if it is open.
   */
  openOrMove(step) {
    if (this.list.hidden) this.open();
    else this.move(step);
  }

  /**
   * Open the list with the stored texts.
   */
  open() {
    SearchHistory.load();
    this.shownTexts = [...SearchHistory.texts].reverse();
    this.draft = this.field.value;
    // After a search, its text is still in the field. Mark it in the list.
    this.position = this.shownTexts.indexOf(this.draft);

    const items = this.shownTexts.map((text, i) => {
      const item = document.createElement("li");
      item.id = `${this.list.id}-${i}`;
      item.setAttribute("role", "option");
      item.textContent = text;
      return item;
    });
    if (!items.length) {
      const item = document.createElement("li");
      item.setAttribute("role", "option");
      item.setAttribute("aria-disabled", "true");
      item.textContent = _("No previous searches");
      items.push(item);
    }
    this.list.replaceChildren(...items);
    this.list.hidden = false;
    // Old browsers do not have popovers, and show the list without it.
    this.list.showPopover?.();
    this.field.setAttribute("aria-expanded", "true");
    this.place();
    this.mark();
  }

  close() {
    if (this.list.hidden) return;
    this.list.hidePopover?.();
    this.list.hidden = true;
    this.field.setAttribute("aria-expanded", "false");
    this.field.removeAttribute("aria-activedescendant");
  }

  /**
   * Put the list below the box with the field, with the same width.
   */
  place() {
    if (this.list.hidden) return;
    // The box of the search page also has the option icons, see searchoptions.html.
    const box = this.field.closest(".search-field") ?? this.field;
    const { left, bottom, width } = box.getBoundingClientRect();
    this.list.style.left = `${left}px`;
    this.list.style.top = `${bottom}px`;
    this.list.style.width = `${width}px`;
    // Leave some space below the list, also in a low window.
    this.list.style.maxHeight = `min(20rem, ${window.innerHeight - bottom - 8}px)`;
  }

  /**
   * Mark the shown text in the list, and scroll the list to it.
   */
  mark() {
    [...this.list.children].forEach((item, i) =>
      item.setAttribute("aria-selected", String(i === this.position)),
    );
    const item = this.list.children[this.position];
    if (item) this.field.setAttribute("aria-activedescendant", item.id);
    else this.field.removeAttribute("aria-activedescendant");
    // Without a marked text, show the newest ones. This does not move the page.
    const { offsetTop, offsetHeight } = item ?? this.list.firstElementChild;
    const { scrollTop, clientHeight } = this.list;
    if (offsetTop < scrollTop) this.list.scrollTop = offsetTop;
    else if (offsetTop + offsetHeight > scrollTop + clientHeight)
      this.list.scrollTop = offsetTop + offsetHeight - clientHeight;
  }

  onKeyDown(event) {
    if (event.key === "Escape" && !this.list.hidden) {
      // Close the list without a change. The browser would empty the field.
      event.preventDefault();
      this.field.value = this.draft;
      this.close();
      return;
    }
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
    // With these keys, the arrow has another meaning, such as selecting text.
    if (event.shiftKey || event.ctrlKey || event.metaKey) return;
    // An input method, such as for Chinese, is showing its suggestions.
    if (event.isComposing) return;
    // Alt, which is Option on a Mac, opens the list. Without it, the arrow keys
    // of a closed list move the cursor as usual.
    if (this.list.hidden && !event.altKey) return;
    // The browser would move the cursor to the start or the end of the text.
    event.preventDefault();
    this.openOrMove(event.key === "ArrowUp" ? -1 : 1);
  }

  /**
   * Show the text above (-1) or below (1) the marked one, in a circle.
   */
  move(step) {
    if (!this.shownTexts.length) return;
    const last = this.shownTexts.length - 1;
    if (step < 0) this.position = this.position > 0 ? this.position - 1 : last;
    else this.position = this.position < last ? this.position + 1 : 0;
    this.field.value = this.shownTexts[this.position];
    this.mark();
  }
}

// Search fields have the name "q" in all themes, but their forms differ.
_ready(() =>
  document
    .querySelectorAll('form input[name="q"]')
    .forEach((field) => new SearchHistory(field)),
);
