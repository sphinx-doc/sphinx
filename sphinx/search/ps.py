"""Pashto search language."""

from __future__ import annotations

import re

from sphinx.search import SearchLanguage

# Arabic diacritics (U+064B-U+065F, U+0670), tatweel (U+0640) and
# zero-width non-joiner (U+200C).
_STRIP_RE = re.compile(r'[\u064B-\u065F\u0670\u0640\u200C]')


def _normalize(word: str) -> str:
    """Normalize Pashto words for search rather than strict orthography.

    Remove diacritics, tatweel and zero-width non-joiners.

    Arabic yeh and Farsi yeh are intentionally treated as equivalent
    to improve search recall, although they represent distinct letters
    in Pashto orthography.

    Pashto-specific letters (ې ۍ ئ ټ ځ څ ډ ړ ږ ښ ګ ڼ) are left untouched.
    Normalization affects search terms, not the original document text.
    """
    word = _STRIP_RE.sub('', word)
    return (
        word
        .replace('\u064a', '\u06cc')  # Arabic yeh -> Farsi yeh
        .replace('\u0649', '\u06cc')  # alef maksura -> Farsi yeh
        .replace('\u0643', '\u06a9')  # Arabic kaf -> keheh
    )


def _prepare(affixes: tuple[str, ...]) -> tuple[str, ...]:
    """Normalize affixes like input words, de-duplicate, sort longest-first."""
    unique = dict.fromkeys(_normalize(affix) for affix in affixes)
    return tuple(sorted(unique, key=len, reverse=True))


_SUFFIXES = _prepare((
    'ګانې',
    'ګانو',
    'ګان',
    'يانې',
    'يانو',
    'يان',
    'والی',
    'والي',
    'توب',
    'ونو',
    'ونه',
    'يزه',
    'يز',
    'انې',
    'انو',
    'ۍ',
    'ئ',
    'ې',
    'ي',
    'ی',
    'و',
    'ه',
    'ا',
))

_RAW_STOPWORDS = frozenset({
    'او',
    'په',
    'له',
    'د',
    'تر',
    'پورې',
    'سره',
    'باندې',
    'لاندې',
    'ته',
    'چې',
    'دا',
    'دغه',
    'هغه',
    'دوی',
    'موږ',
    'تاسو',
    'زه',
    'دی',
    'ده',
    'دي',
    'وو',
    'وه',
    'وي',
    'کېږي',
    'شوی',
    'شوې',
    'شوي',
    'هم',
    'خو',
    'يا',
    'نه',
    'نشته',
    'شتون',
    'لري',
    'کوي',
    'کړي',
    'کړی',
    'څخه',
    'لپاره',
    'کله',
    'چيرته',
    'ولې',
    'څنګه',
    'څوک',
    'څه',
    'هر',
    'ټول',
})
# Also accept the normalized spellings (e.g. Farsi yeh instead of Arabic yeh).
_STOPWORDS = _RAW_STOPWORDS | frozenset(_normalize(w) for w in _RAW_STOPWORDS)


def _stem(word: str) -> str:
    word = _normalize(word)

    # Preserve stopwords so the search index can filter them correctly.
    if word in _STOPWORDS:
        return word

    if len(word) <= 3:
        return word

    # Only one suffix is removed (light stemmer).
    for suffix in _SUFFIXES:
        if len(word) - len(suffix) >= 2 and word.endswith(suffix):
            candidate = word[: -len(suffix)]

            # Do not transform an indexable word into a stopword.
            if candidate in _STOPWORDS:
                return word

            return candidate

    return word


class SearchPashto(SearchLanguage):
    lang = 'ps'
    language_name = 'Pashto'
    js_stemmer_rawcode = 'pashto-stemmer.js'
    stopwords = _STOPWORDS

    js_splitter_code = r"""
var splitQuery = (query) =>
  query
    .replace(/[\u064B-\u065F\u0670\u0640\u200C]/g, "")
    .split(/[^\p{Letter}\p{Number}_\p{Emoji_Presentation}]+/gu)
    .filter((term) => term)
    .map((term) => {
      const normalized = term
        .replace(/[\u064A\u0649]/g, "\u06CC")
        .replace(/\u0643/g, "\u06A9");
      return stopwords.has(normalized) ? normalized : term;
    });
"""

    def split(self, input: str) -> list[str]:
        return super().split(_STRIP_RE.sub('', input))

    def stem(self, word: str) -> str:
        return _stem(word)

    def word_filter(self, word: str) -> bool:
        return super().word_filter(_normalize(word))
