describe("Pashto HTML search", () => {
  let language;
  let stemmer;

  beforeAll(() => {
    const request = new XMLHttpRequest();

    request.open(
      "GET",
      "__src__/tests/js/fixtures/pashto/language_data.js.txt",
      false,
    );

    request.send(null);

    expect(request.status).toBe(200);

    const isolatedWindow = {};

    language = new Function(
      "window",
      "BaseStemmer",
      request.responseText
        + "\nreturn { Stemmer: window.Stemmer, stopwords, splitQuery };",
    )(isolatedWindow, undefined);

    stemmer = new language.Stemmer();
  });

  it("stems Pashto singular and plural forms consistently", () => {
    const cases = [
      ["کتاب", "کتاب"],
      ["کتابونه", "کتاب"],
      ["ځمکه", "ځمک"],
      ["ځمکې", "ځمک"],
      ["ګلونه", "ګل"],
      ["ګوتې", "ګوت"],
      ["ملګریان", "ملګر"],
      ["ړوندوالی", "ړوند"],
    ];

    for (const [word, expected] of cases) {
      expect(stemmer.stemWord(word)).toBe(expected);
    }
  });

  it("applies the approved Pashto character normalization policy", () => {
    const cases = [
      // Approved search-oriented normalization.
      ["\u064a", "\u06cc"],
      ["\u0649", "\u06cc"],
      ["\u0643", "\u06a9"],

      // Preserve distinct Pashto yeh forms.
      ["\u06cc", "\u06cc"],
      ["\u06d0", "\u06d0"],
      ["\u06cd", "\u06cd"],
      ["\u0626", "\u0626"],

      // Preserve heh forms.
      ["\u06c0", "\u06c0"],
      ["\u0647", "\u0647"],

      // Preserve Pashto-specific consonants.
      ["ټ", "ټ"],
      ["ځ", "ځ"],
      ["څ", "څ"],
      ["ډ", "ډ"],
      ["ړ", "ړ"],
      ["ږ", "ږ"],
      ["ښ", "ښ"],
      ["ګ", "ګ"],
      ["ڼ", "ڼ"],
    ];

    for (const [original, expected] of cases) {
      expect(stemmer.stemWord(original))
        .withContext(`Normalization of ${original}`)
        .toBe(expected);
    }
  });

  it("normalizes Unicode variants during stemming", () => {
    const cases = [
      "کتابونه",
      "کتاب\u064fونه",
      "کتاب\u200cونه",
      "کتا\u0640بونه",
      "كتابونه",
    ];

    for (const word of cases) {
      expect(stemmer.stemWord(word)).toBe("کتاب");
    }
  });

  it("preserves declared stopwords during stemming", () => {
    for (const word of language.stopwords) {
      expect(language.stopwords.has(stemmer.stemWord(word))).toBe(true);
    }
  });

  it("recognizes normalized stopwords before stemming", () => {
    const cases = [
      "لپاره",
      "پورې",
      "چې",
      "چې\u064f",
      "كله",
      "کله",
      "دى",
      "دی",
      "دي",
    ];

    for (const word of cases) {
      const tokens = language.splitQuery(word);

      expect(tokens.length).toBe(1);
      expect(language.stopwords.has(tokens[0])).toBe(true);
    }
  });

  it("preserves meaningful words that resemble stopword stems", () => {
    expect(stemmer.stemWord("پور")).toBe("پور");
    expect(language.stopwords.has("پور")).toBe(false);
  });

  it("preserves indexable words that would otherwise become stopwords", () => {
    const words = [
      "څوکۍ",
      "ترانې",
      "ټولیز",
      "ټولیزه",
      "ټولۍ",
      "څوکې",
      "خوګان",
      "ټولونه",
      "شتونونه",
    ];

    for (const word of words) {
      const stem = stemmer.stemWord(word);

      expect(language.stopwords.has(word)).withContext(word).toBe(false);

      expect(stem).withContext(word).toBe(word);

      expect(language.stopwords.has(stem)).withContext(word).toBe(false);
    }
  });

  it("preserves indexability during regular suffix removal", () => {
    const cases = [
      ["کتابونه", "کتاب"],
      ["پورونه", "پور"],
      ["ګلونه", "ګل"],
      ["کورونه", "کور"],
      ["غرونه", "غر"],
      ["ځمکه", "ځمک"],
      ["ځمکې", "ځمک"],
    ];

    for (const [word, expected] of cases) {
      const stem = stemmer.stemWord(word);

      expect(language.stopwords.has(word)).withContext(word).toBe(false);

      expect(stem).withContext(word).toBe(expected);

      expect(language.stopwords.has(stem)).withContext(word).toBe(false);
    }
  });

  it("preserves semantic distinctions expressed by negative prefixes", () => {
    const cases = [
      ["کار", "بېکار"],
      ["کار", "بېکاره"],
      ["معلوم", "نامعلوم"],
      ["امنه", "ناامنه"],
      ["عدالت", "بېعدالتي"],
    ];

    for (const [positive, negative] of cases) {
      expect(stemmer.stemWord(positive))
        .withContext(`${positive} / ${negative}`)
        .not.toBe(stemmer.stemWord(negative));
    }

    expect(stemmer.stemWord("بېکاره")).toBe("بېکار");
  });

  it("preserves words with ambiguous suffixes", () => {
    const words = [
      "افغان",
      "انسان",
      "مسلمان",
      "ځوان",
      "باران",
      "توپان",
      "مهمان",
      "ایمان",
      "امکان",
      "افغانستان",
      "پاکستان",
      "هندوستان",
    ];

    for (const word of words) {
      expect(stemmer.stemWord(word)).withContext(word).toBe(word);
    }
  });

  it("keeps unrelated Pashto words distinct", () => {
    const cases = [
      ["بار", "باران"],
      ["توپ", "توپان"],
      ["مهم", "مهمان"],
      ["اسم", "اسمان"],
    ];

    for (const [first, second] of cases) {
      expect(stemmer.stemWord(first))
        .withContext(`${first} / ${second}`)
        .not.toBe(stemmer.stemWord(second));
    }
  });

  it("tokenizes Pashto text containing Unicode marks", () => {
    expect(language.splitQuery("کتاب\u200cونه")).toEqual(["کتابونه"]);
    expect(language.splitQuery("کتاب\u064fونه")).toEqual(["کتابونه"]);
    expect(language.splitQuery("کتا\u0640بونه")).toEqual(["کتابونه"]);
  });

  it("tokenizes mixed Pashto and English text", () => {
    expect(language.splitQuery("Python او Django")).toEqual([
      "Python",
      "او",
      "Django",
    ]);
  });

  it("preserves non-stopword spelling during tokenization", () => {
    expect(language.splitQuery("كتابونه")).toEqual(["كتابونه"]);
  });

  it("preserves distinct heh forms during stopword recognition", () => {
    expect(language.splitQuery("د\u06c0")).toEqual(["د\u06c0"]);
    expect(language.stopwords.has("د\u06c0")).toBe(false);
    expect(language.stopwords.has("ده")).toBe(true);
    expect(stemmer.stemWord("د\u06c0")).toBe("د\u06c0");
  });

  it("handles empty input", () => {
    expect(language.splitQuery("")).toEqual([]);
    expect(stemmer.stemWord("")).toBe("");
  });
  it("retrieves indexed documents for Pashto queries", () => {
    const request = new XMLHttpRequest();

    request.open(
      "GET",
      "__src__/tests/js/fixtures/pashto/searchindex.js",
      false,
    );

    request.send(null);
    expect(request.status).toBe(200);

    const originalIndex = Search._index;
    const originalStemmer = window.Stemmer;
    const originalSplitter = window.splitQuery;
    const originalStopwords = [...stopwords];

    try {
      window.Stemmer = language.Stemmer;
      window.splitQuery = language.splitQuery;

      stopwords.clear();

      for (const word of language.stopwords) {
        stopwords.add(word);
      }

      eval(request.responseText);

      const queries = [
        "کتاب",
        "کتابونه",
        "کتاب\u064fونه",
        "کتاب\u200cونه",
        "كتابونه",
        "ځمکه",
        "ځمکې",
        "پښتو",
        "افغانستان",
        "Python",
        "Django",
        "کتاب كله",
        "کتاب دى",

        // Stopword collision regression.
        "څوکۍ",
        "ترانې",
        "ټولیز",
        "ټولیزه",
        "ټولۍ",
        "څوکې",
        "خوګان",
        "ټولونه",
        "شتونونه",

        // Regular singular and plural retrieval.
        "پور",
        "پورونه",
        "ګل",
        "ګلونه",
        "کور",
        "کورونه",
        "غر",
        "غرونه",

        // Normalized stopwords in mixed queries.
        "څوکۍ كله",
        "ترانې دى",
        "ټولیز چې\u064f",
      ];

      for (const query of queries) {
        const [, searchTerms, excludedTerms] = Search._parseQuery(query);

        const results = Search.performTermsSearch(searchTerms, excludedTerms);

        expect(results.map((result) => result[0]))
          .withContext(query)
          .toContain("index");
      }
    } finally {
      Search._index = originalIndex;
      window.Stemmer = originalStemmer;
      window.splitQuery = originalSplitter;

      stopwords.clear();

      for (const word of originalStopwords) {
        stopwords.add(word);
      }
    }
  });
});
