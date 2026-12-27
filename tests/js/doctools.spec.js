describe("Documentation keyboard shortcuts", function () {
  it("leaves slash and arrow keys to editable content", function () {
    const editor = document.createElement("div");
    editor.contentEditable = "true";
    document.body.appendChild(editor);
    const options = { ...DOCUMENTATION_OPTIONS };
    try {
      DOCUMENTATION_OPTIONS.ENABLE_SEARCH_SHORTCUTS = true;
      DOCUMENTATION_OPTIONS.NAVIGATION_WITH_KEYS = true;
      const listener = spyOn(document, "addEventListener");
      Documentation.initOnKeyListeners();
      const onKeyDown = listener.calls.mostRecent().args[1];
      const search = spyOn(Documentation, "focusSearchBar");
      const query = spyOn(document, "querySelector");
      editor.focus();
      for (const key of ["/", "ArrowLeft", "ArrowRight"]) {
        const event = new KeyboardEvent("keydown", { key, cancelable: true });
        onKeyDown(event);
        expect(event.defaultPrevented).toBeFalse();
      }
      expect(search).not.toHaveBeenCalled();
      expect(query).not.toHaveBeenCalledWith('link[rel="prev"]');
      expect(query).not.toHaveBeenCalledWith('link[rel="next"]');
      editor.blur();
      onKeyDown(new KeyboardEvent("keydown", { key: "/" }));
      expect(search).toHaveBeenCalledTimes(1);
    } finally {
      editor.remove();
      delete DOCUMENTATION_OPTIONS.ENABLE_SEARCH_SHORTCUTS;
      delete DOCUMENTATION_OPTIONS.NAVIGATION_WITH_KEYS;
      Object.assign(DOCUMENTATION_OPTIONS, options);
    }
  });
});
