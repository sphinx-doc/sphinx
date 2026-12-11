/**
 * Pashto light stemmer for Sphinx HTML search.
 *
 * Hand-written (not generated from Snowball). It MUST produce exactly the
 * same stems as sphinx/search/ps.py, because Python stems the search index
 * and this code stems the words typed into the search box.
 */
var PashtoStemmer = function () {
    // Remove diacritics, tatweel and ZWNJ; normalize yeh and kaf forms.
    function normalize(word) {
        return word
            .replace(/[\u064B-\u065F\u0670\u0640\u200C]/g, '')
            .replace(/[\u064A\u0649]/g, '\u06CC')
            .replace(/\u0643/g, '\u06A9');
    }

    // Normalize affixes like input words, de-duplicate, sort longest-first.
    function prepare(affixes) {
        var seen = {};
        var result = [];
        for (var i = 0; i < affixes.length; i++) {
            var affix = normalize(affixes[i]);
            if (!seen[affix]) {
                seen[affix] = true;
                result.push(affix);
            }
        }
        return result.sort(function (a, b) { return b.length - a.length; });
    }

    var suffixes = prepare([
        'ګانې', 'ګانو', 'ګان',
        'يانې', 'يانو', 'يان',
        'والی', 'والي', 'توب',
        'ونو', 'ونه', 'يزه', 'يز',
        'انې', 'انو',
        'ۍ', 'ئ', 'ې', 'ي', 'ی', 'و', 'ه', 'ا'
    ]);

    function stem(word) {
        word = normalize(word);

        // Preserve stopwords, matching the Python stemmer.
        if (stopwords.has(word)) {
            return word;
        }

        if (word.length <= 3) {
            return word;
        }

        // Only one suffix is removed (light stemmer).
        for (var s = 0; s < suffixes.length; s++) {
            var suffix = suffixes[s];
            if (word.length - suffix.length >= 2 &&
                word.lastIndexOf(suffix) === word.length - suffix.length) {
                var candidate = word.slice(0, word.length - suffix.length);

                // Do not transform an indexable word into a stopword.
                if (stopwords.has(candidate)) {
                    return word;
                }

                return candidate;
            }
        }

        return word;
    }

    /**@return{string}*/
    this['stemWord'] = function (/**string*/word) {
        return stem(word);
    };
};
