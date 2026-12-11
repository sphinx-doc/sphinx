"""Test the search index builder."""

from __future__ import annotations

import json
from io import BytesIO
from typing import TYPE_CHECKING

import pytest
from docutils import frontend, utils
from docutils.parsers import rst

from sphinx.search import IndexBuilder
from sphinx.search.ps import SearchPashto

from tests.utils import TESTS_ROOT

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path
    from typing import Any

    from sphinx.domains import ObjType
    from sphinx.testing.util import SphinxTestApp

JAVASCRIPT_TEST_ROOTS = [
    directory
    for directory in (TESTS_ROOT / 'js' / 'roots').iterdir()
    if (directory / 'conf.py').exists()
]


class DummyDomainsContainer:
    def __init__(self, **domains: DummyDomain) -> None:
        self._domain_instances = domains

    def sorted(self) -> Iterator[DummyDomain]:
        for _domain_name, domain in sorted(self._domain_instances.items()):
            yield domain


class DummyEnvironment:
    def __init__(self, version: str, domains: DummyDomainsContainer) -> None:
        self.version = version
        self.domains = domains

    def __getattr__(self, name: str) -> Any:
        if name.startswith('_search_index_'):
            setattr(self, name, {})
        return getattr(self, name, {})

    def __str__(self) -> str:
        return f'DummyEnvironment({self.version!r}, {self.domains!r})'


class DummyDomain:
    def __init__(
        self, name: str, data: Iterable[tuple[str, str, str, str, str, int]]
    ) -> None:
        self.name = name
        self.data = data
        self.object_types: dict[str, ObjType] = {}

    def get_objects(self) -> Iterable[tuple[str, str, str, str, str, int]]:
        return self.data


def load_searchindex(path: Path) -> Any:
    searchindex = path.read_text(encoding='utf8')
    assert searchindex.startswith('Search.setIndex(')
    assert searchindex.endswith(')')

    return json.loads(searchindex[16:-1])


def is_registered_term(index: Any, keyword: str) -> bool:
    return index['terms'].get(keyword, []) != []


def is_registered_prefix(index: Any, prefix: str) -> bool:
    terms = index['terms']
    return any(k.startswith(prefix) and v != [] for k, v in terms.items())


FILE_CONTENTS = """\
section_title
=============

.. test that comments are not indexed: boson

another_title
=============

test that non-comments are indexed: fermion
"""


@pytest.mark.sphinx('html', testroot='ext-viewcode')
def test_objects_are_escaped(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    index = load_searchindex(app.outdir / 'searchindex.js')
    for item in index.get('objects').get(''):
        if item[-1] == 'n::Array&lt;T, d&gt;':  # n::Array<T,d> is escaped
            break
    else:
        raise AssertionError(index.get('objects').get(''))


@pytest.mark.sphinx('html', testroot='search')
def test_meta_keys_are_handled_for_language_en(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    searchindex = load_searchindex(app.outdir / 'searchindex.js')
    assert not is_registered_term(searchindex, 'thisnoteith')
    assert is_registered_term(searchindex, 'thisonetoo')
    assert is_registered_term(searchindex, 'findthiskey')
    assert is_registered_term(searchindex, 'thistoo')
    assert not is_registered_term(searchindex, 'onlygerman')
    assert is_registered_term(searchindex, 'notgerman')
    assert not is_registered_term(searchindex, 'onlytoogerman')


@pytest.mark.sphinx(
    'html',
    testroot='search',
    confoverrides={'html_search_language': 'de'},
    freshenv=True,
)
def test_meta_keys_are_handled_for_language_de(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    searchindex = load_searchindex(app.outdir / 'searchindex.js')
    assert not is_registered_term(searchindex, 'thisnoteith')
    assert is_registered_term(searchindex, 'thisonetoo')
    assert not is_registered_term(searchindex, 'findthiskey')
    assert not is_registered_term(searchindex, 'thistoo')
    assert is_registered_term(searchindex, 'onlygerman')
    assert not is_registered_term(searchindex, 'notgerman')
    assert is_registered_term(searchindex, 'onlytoogerman')


@pytest.mark.sphinx('html', testroot='search')
def test_stemmer_does_not_remove_short_words(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    searchindex = (app.outdir / 'searchindex.js').read_text(encoding='utf8')
    assert 'bat' in searchindex


@pytest.mark.sphinx('html', testroot='search')
def test_stemmer(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    searchindex = load_searchindex(app.outdir / 'searchindex.js')
    print(searchindex)
    assert is_registered_term(searchindex, 'findthisstemmedkey')
    assert is_registered_prefix(searchindex, 'intern')


@pytest.mark.sphinx('html', testroot='search')
def test_term_in_heading_and_section(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    searchindex = (app.outdir / 'searchindex.js').read_text(encoding='utf8')
    # if search term is in the title of one doc and in the text of another
    # both documents should be a hit in the search index as a title,
    # respectively text hit
    assert '"textinhead":3' in searchindex
    assert '"textinhead":1' in searchindex


@pytest.mark.sphinx('html', testroot='search')
def test_escaped_title(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    searchindex = load_searchindex(app.outdir / 'searchindex.js')
    print(searchindex)
    assert 'escapedtitle' in searchindex['docnames']
    assert 'escaped title with < and > in it' in searchindex['titles']


@pytest.mark.sphinx('html', testroot='search')
def test_term_in_raw_directive(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    searchindex = load_searchindex(app.outdir / 'searchindex.js')
    assert not is_registered_term(searchindex, 'raw')
    assert is_registered_term(searchindex, 'rawword')
    assert not is_registered_term(searchindex, 'latex_keyword')


def test_IndexBuilder():
    settings = frontend.get_default_settings(rst.Parser)
    parser = rst.Parser()

    domain1 = DummyDomain(
        'dummy1',
        [
            ('objname1', 'objdispname1', 'objtype1', 'docname1_1', '#anchor', 1),
            ('objname2', 'objdispname2', 'objtype2', 'docname1_2', '', -1),
        ],
    )
    domain2 = DummyDomain(
        'dummy2',
        [
            ('objname1', 'objdispname1', 'objtype1', 'docname2_1', '#anchor', 1),
            ('objname2', 'objdispname2', 'objtype2', 'docname2_2', '', -1),
        ],
    )
    env = DummyEnvironment('1.0', DummyDomainsContainer(dummy1=domain1, dummy2=domain2))
    doc = utils.new_document('test data', settings)
    doc['file'] = 'dummy'
    parser.parse(FILE_CONTENTS, doc)

    # feed
    index = IndexBuilder(env, 'en', {}, '')
    index.feed('docname1_1', 'filename1_1', 'title1_1', doc)
    index.feed('docname1_2', 'filename1_2', 'title1_2', doc)
    index.feed('docname2_2', 'filename2_2', 'title2_2', doc)
    index.feed('docname2_1', 'filename2_1', 'title2_1', doc)
    assert index._titles == {
        'docname1_1': 'title1_1',
        'docname1_2': 'title1_2',
        'docname2_1': 'title2_1',
        'docname2_2': 'title2_2',
    }
    assert index._filenames == {
        'docname1_1': 'filename1_1',
        'docname1_2': 'filename1_2',
        'docname2_1': 'filename2_1',
        'docname2_2': 'filename2_2',
    }
    # note: element iteration order (sort order) is important when the index
    # is frozen (serialized) during build -- however, the _mapping-related
    # dictionaries below may be iterated in arbitrary order by Python at
    # runtime.
    assert index._mapping == {
        'fermion': {'docname1_1', 'docname1_2', 'docname2_1', 'docname2_2'},
        'comment': {'docname1_1', 'docname1_2', 'docname2_1', 'docname2_2'},
        'non': {'docname1_1', 'docname1_2', 'docname2_1', 'docname2_2'},
        'index': {'docname1_1', 'docname1_2', 'docname2_1', 'docname2_2'},
        'test': {'docname1_1', 'docname1_2', 'docname2_1', 'docname2_2'},
    }
    assert index._title_mapping == {
        'another_titl': {'docname1_1', 'docname1_2', 'docname2_1', 'docname2_2'},
        'section_titl': {'docname1_1', 'docname1_2', 'docname2_1', 'docname2_2'},
    }
    assert index._objtypes == {}
    assert index._objnames == {}

    # freeze
    assert index.freeze() == {
        'docnames': ('docname1_1', 'docname1_2', 'docname2_1', 'docname2_2'),
        'envversion': '1.0',
        'filenames': ['filename1_1', 'filename1_2', 'filename2_1', 'filename2_2'],
        'objects': {
            '': [
                (0, 0, 1, '#anchor', 'objdispname1'),
                (2, 1, 1, '#anchor', 'objdispname1'),
            ]
        },
        'objnames': {
            0: ('dummy1', 'objtype1', 'objtype1'),
            1: ('dummy2', 'objtype1', 'objtype1'),
        },
        'objtypes': {0: 'dummy1:objtype1', 1: 'dummy2:objtype1'},
        'terms': {
            'comment': [0, 1, 2, 3],
            'fermion': [0, 1, 2, 3],
            'index': [0, 1, 2, 3],
            'non': [0, 1, 2, 3],
            'test': [0, 1, 2, 3],
        },
        'titles': ('title1_1', 'title1_2', 'title2_1', 'title2_2'),
        'titleterms': {
            'another_titl': [0, 1, 2, 3],
            'section_titl': [0, 1, 2, 3],
        },
        'alltitles': {
            'another_title': [
                (0, 'another-title'),
                (1, 'another-title'),
                (2, 'another-title'),
                (3, 'another-title'),
            ],
            'section_title': [(0, None), (1, None), (2, None), (3, None)],
        },
        'indexentries': {},
    }
    assert index._objtypes == {('dummy1', 'objtype1'): 0, ('dummy2', 'objtype1'): 1}
    assert index._objnames == {
        0: ('dummy1', 'objtype1', 'objtype1'),
        1: ('dummy2', 'objtype1', 'objtype1'),
    }

    env = DummyEnvironment('1.0', DummyDomainsContainer(dummy1=domain1, dummy2=domain2))

    # dump / load
    stream = BytesIO()
    index.dump(stream, 'pickle')
    stream.seek(0)

    index2 = IndexBuilder(env, 'en', {}, '')
    index2.load(stream, 'pickle')

    assert index2._titles == index._titles
    assert index2._filenames == index._filenames
    assert index2._mapping == index._mapping
    assert index2._title_mapping == index._title_mapping
    assert index2._objtypes == {}
    assert index2._objnames == {}

    # freeze after load
    assert index2.freeze() == index.freeze()
    assert index2._objtypes == index._objtypes
    assert index2._objnames == index._objnames

    # prune
    index.prune(['docname1_2', 'docname2_2'])
    assert index._titles == {'docname1_2': 'title1_2', 'docname2_2': 'title2_2'}
    assert index._filenames == {
        'docname1_2': 'filename1_2',
        'docname2_2': 'filename2_2',
    }
    assert index._mapping == {
        'fermion': {'docname1_2', 'docname2_2'},
        'comment': {'docname1_2', 'docname2_2'},
        'non': {'docname1_2', 'docname2_2'},
        'index': {'docname1_2', 'docname2_2'},
        'test': {'docname1_2', 'docname2_2'},
    }
    assert index._title_mapping == {
        'another_titl': {'docname1_2', 'docname2_2'},
        'section_titl': {'docname1_2', 'docname2_2'},
    }
    assert index._objtypes == {('dummy1', 'objtype1'): 0, ('dummy2', 'objtype1'): 1}
    assert index._objnames == {
        0: ('dummy1', 'objtype1', 'objtype1'),
        1: ('dummy2', 'objtype1', 'objtype1'),
    }

    # freeze after prune
    assert index.freeze() == {
        'docnames': ('docname1_2', 'docname2_2'),
        'envversion': '1.0',
        'filenames': ['filename1_2', 'filename2_2'],
        'objects': {},
        'objnames': {
            0: ('dummy1', 'objtype1', 'objtype1'),
            1: ('dummy2', 'objtype1', 'objtype1'),
        },
        'objtypes': {0: 'dummy1:objtype1', 1: 'dummy2:objtype1'},
        'terms': {
            'comment': [0, 1],
            'fermion': [0, 1],
            'index': [0, 1],
            'non': [0, 1],
            'test': [0, 1],
        },
        'titles': ('title1_2', 'title2_2'),
        'titleterms': {
            'another_titl': [0, 1],
            'section_titl': [0, 1],
        },
        'alltitles': {
            'another_title': [(0, 'another-title'), (1, 'another-title')],
            'section_title': [(0, None), (1, None)],
        },
        'indexentries': {},
    }
    assert index._objtypes == {('dummy1', 'objtype1'): 0, ('dummy2', 'objtype1'): 1}
    assert index._objnames == {
        0: ('dummy1', 'objtype1', 'objtype1'),
        1: ('dummy2', 'objtype1', 'objtype1'),
    }


def test_IndexBuilder_lookup():
    env = DummyEnvironment('1.0', {})

    # zh
    index = IndexBuilder(env, 'zh', {}, '')
    assert index.lang.lang == 'zh'

    # zh_CN
    index = IndexBuilder(env, 'zh_CN', {}, '')
    assert index.lang.lang == 'zh'


@pytest.mark.sphinx(
    'html',
    testroot='search',
    confoverrides={'html_search_language': 'zh'},
    srcdir='search_zh',
)
def test_search_index_gen_zh(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    index = load_searchindex(app.outdir / 'searchindex.js')
    assert 'chinesetest ' not in index['terms']
    assert 'chinesetest' in index['terms']
    assert 'chinesetesttwo' in index['terms']
    assert 'cas' in index['terms']

    language_data = (app.outdir / '_static' / 'language_data.js').read_text(
        encoding='utf-8'
    )
    # SearchChinese reuses english-stemmer.js
    assert 'var EnglishStemmer' in language_data
    assert 'window.Stemmer = EnglishStemmer;' in language_data
    assert 'ChineseStemmer' not in language_data


@pytest.mark.sphinx(
    'html',
    testroot='search',
    confoverrides={'html_search_language': 'ps'},
    srcdir='search_ps',
)
def test_search_index_gen_ps(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    language_data = (app.outdir / '_static' / 'language_data.js').read_text(
        encoding='utf-8'
    )
    assert 'var PashtoStemmer' in language_data
    assert 'window.Stemmer = PashtoStemmer;' in language_data


@pytest.mark.parametrize(
    ('original', 'expected'),
    [
        # Approved search-oriented normalization.
        ('\u064a', '\u06cc'),
        ('\u0649', '\u06cc'),
        ('\u0643', '\u06a9'),
        # Preserve distinct Pashto yeh forms.
        ('\u06cc', '\u06cc'),
        ('\u06d0', '\u06d0'),
        ('\u06cd', '\u06cd'),
        ('\u0626', '\u0626'),
        # Preserve heh forms.
        ('\u06c0', '\u06c0'),
        ('\u0647', '\u0647'),
        # Preserve Pashto-specific consonants.
        ('ټ', 'ټ'),
        ('ځ', 'ځ'),
        ('څ', 'څ'),
        ('ډ', 'ډ'),
        ('ړ', 'ړ'),
        ('ږ', 'ږ'),
        ('ښ', 'ښ'),
        ('ګ', 'ګ'),
        ('ڼ', 'ڼ'),
    ],
)
def test_pashto_character_normalization(original: str, expected: str) -> None:
    lang = SearchPashto({})
    assert lang.stem(original) == expected


def test_pashto_stopword_stemming() -> None:
    lang = SearchPashto({})

    for word in sorted(lang.stopwords):
        stem = lang.stem(word)
        assert not lang.word_filter(stem), (word, stem)


def test_pashto_stopword_stem_collision() -> None:
    lang = SearchPashto({})

    assert not lang.word_filter(lang.stem('پورې'))
    assert lang.stem('پور') == 'پور'
    assert lang.word_filter(lang.stem('پور'))


@pytest.mark.parametrize(
    'word',
    [
        'کله',
        'كله',
        'دی',
        'دي',
        'دى',
        'چې',
        'چې\u064f',
        'لپاره',
        'پورې',
        '123',
        '۱۲۳',
        '١٢٣',
    ],
)
def test_pashto_normalized_word_filter_rejects(word: str) -> None:
    lang = SearchPashto({})

    assert not lang.word_filter(word)
    assert not lang.word_filter(lang.stem(word))


@pytest.mark.parametrize(
    'word',
    [
        'پور',
        'کتاب',
        'كتاب',
        'پښتو',
        'افغانستان',
        'Python',
        'Django',
    ],
)
def test_pashto_normalized_word_filter_accepts(word: str) -> None:
    lang = SearchPashto({})

    assert lang.word_filter(word)
    assert lang.word_filter(lang.stem(word))


@pytest.mark.parametrize(
    ('positive', 'negative'),
    [
        ('کار', 'بېکار'),
        ('کار', 'بېکاره'),
        ('معلوم', 'نامعلوم'),
        ('امنه', 'ناامنه'),
        ('عدالت', 'بېعدالتي'),
    ],
)
def test_pashto_negative_prefix_preservation(positive: str, negative: str) -> None:
    lang = SearchPashto({})

    assert lang.stem(positive) != lang.stem(negative)


@pytest.mark.parametrize(
    'word',
    [
        'څوکۍ',
        'ترانې',
        'ټولیز',
        'ټولیزه',
        'ټولۍ',
        'څوکې',
        'خوګان',
        'ټولونه',
        'شتونونه',
    ],
)
def test_pashto_preserves_words_with_stopword_stems(word: str) -> None:
    lang = SearchPashto({})

    assert lang.word_filter(word)
    assert lang.stem(word) == word
    assert lang.word_filter(lang.stem(word))


@pytest.mark.parametrize(
    ('word', 'expected'),
    [
        ('کتابونه', 'کتاب'),
        ('پورونه', 'پور'),
        ('ګلونه', 'ګل'),
        ('کورونه', 'کور'),
        ('غرونه', 'غر'),
        ('ځمکه', 'ځمک'),
        ('ځمکې', 'ځمک'),
    ],
)
def test_pashto_stemming_preserves_indexability(word: str, expected: str) -> None:
    lang = SearchPashto({})

    assert lang.word_filter(word)
    assert lang.stem(word) == expected
    assert lang.word_filter(expected)


@pytest.mark.parametrize(
    'word',
    [
        'افغان',
        'انسان',
        'مسلمان',
        'ځوان',
        'باران',
        'توپان',
        'مهمان',
        'ایمان',
        'امکان',
        'افغانستان',
        'پاکستان',
        'هندوستان',
    ],
)
def test_pashto_ambiguous_suffix_preservation(word: str) -> None:
    lang = SearchPashto({})

    assert lang.stem(word) == word


@pytest.mark.parametrize(
    ('first', 'second'),
    [
        ('بار', 'باران'),
        ('توپ', 'توپان'),
        ('مهم', 'مهمان'),
        ('اسم', 'اسمان'),
    ],
)
def test_pashto_unrelated_words_remain_distinct(first: str, second: str) -> None:
    lang = SearchPashto({})

    assert lang.stem(first) != lang.stem(second)


@pytest.mark.parametrize(
    ('js_stemmer_rawcode', 'stemmer_class'),
    [
        ('english-stemmer.js', 'EnglishStemmer'),
        # dutch_porter-stemmer.js is the only one with an underscore
        ('dutch_porter-stemmer.js', 'DutchPorterStemmer'),
        ('pashto-stemmer.js', 'PashtoStemmer'),
    ],
)
def test_js_stemmer_class_name(js_stemmer_rawcode: str, stemmer_class: str) -> None:
    # check that the JS class name is correctly derived from the filename
    env = DummyEnvironment('1.0', DummyDomainsContainer())
    index = IndexBuilder(env, 'en', {}, '')  # type: ignore[arg-type]
    index.lang.js_stemmer_rawcode = js_stemmer_rawcode
    js = index.get_js_stemmer_code()
    assert f'var {stemmer_class}' in js
    assert f'window.Stemmer = {stemmer_class};' in js


def test_pashto_language_lookup() -> None:
    env = DummyEnvironment('1.0', DummyDomainsContainer())
    index = IndexBuilder(env, 'ps', {}, '')  # type: ignore[arg-type]
    assert index.lang.lang == 'ps'
    assert isinstance(index.lang, SearchPashto)


@pytest.mark.parametrize(
    ('word', 'expected'),
    [
        # suffix removal
        ('ځمکه', 'ځمک'),
        ('ځمکې', 'ځمک'),
        ('ګوته', 'ګوت'),
        ('ګوتې', 'ګوت'),
        ('ګلونه', 'ګل'),
        ('ثوابونه', 'ثواب'),
        ('ړوندوالی', 'ړوند'),
        ('ملګریان', 'ملګر'),
        ('ښوونځی', 'ښوونځ'),
        ('نجلۍ', 'نجل'),
        ('وکړئ', 'وکړ'),
        ('څادرونه', 'څادر'),
        ('بڼونه', 'بڼ'),
        # suffix removal without stripping prefixes
        ('بېکاره', 'بېکار'),
        ('نامه', 'نام'),
        ('دروازه', 'درواز'),
        # words of three characters or fewer are exempt from suffix stripping
        ('ګل', 'ګل'),
        ('ژبه', 'ژبه'),
        ('', ''),
        # diacritics, tatweel and zero-width non-joiner are ignored
        ('کتاب\u064fونه', 'کتاب'),
        ('کتاب\u200cونه', 'کتاب'),
        ('کتا\u0640بونه', 'کتاب'),
        # Arabic kaf is folded into the Pashto kaf
        ('\u0643تابونه', 'کتاب'),
    ],
)
def test_pashto_stem(word: str, expected: str) -> None:
    assert SearchPashto({}).stem(word) == expected


@pytest.mark.parametrize(
    ('first', 'second'),
    [
        ('ځمکه', 'ځمکې'),
        ('ګل', 'ګلونه'),
        ('ړوند', 'ړوندوالی'),
        ('ژوند', 'ژوندی'),
        # Arabic yeh and Farsi yeh are the same word for search
        ('ملګر\u064a', 'ملګر\u06cc'),
        ('ښوونځ\u064a', 'ښوونځ\u06cc'),
    ],
)
def test_pashto_forms_share_a_stem(first: str, second: str) -> None:
    stemmer = SearchPashto({})
    assert stemmer.stem(first) == stemmer.stem(second)


def test_pashto_stopwords() -> None:
    lang = SearchPashto({})
    assert not lang.word_filter('او')
    assert not lang.word_filter('\u062f\u06cc')  # Farsi yeh spelling
    assert not lang.word_filter('\u062f\u064a')  # Arabic yeh spelling
    assert not lang.word_filter('123')
    assert lang.word_filter('کتاب')


@pytest.mark.parametrize(
    ('text', 'expected'),
    [
        ('کتابونه', ['کتابونه']),
        ('کتاب\u200cونه', ['کتابونه']),
        ('کتاب\u064fونه', ['کتابونه']),
        ('کتا\u0640بونه', ['کتابونه']),
        ('پښتو', ['پښتو']),
        ('افغانستان', ['افغانستان']),
        ('پښتو ژبه', ['پښتو', 'ژبه']),
        ('پښتو، افغانستان', ['پښتو', 'افغانستان']),
        ('Python او Django', ['Python', 'او', 'Django']),
        ('123', ['123']),
        ('', []),
        ('\u200c\u064f', []),
    ],
)
def test_pashto_split(text: str, expected: list[str]) -> None:
    assert SearchPashto({}).split(text) == expected


@pytest.mark.sphinx(
    'html',
    testroot='search',
    freshenv=True,
)
def test_nosearch(app: SphinxTestApp) -> None:
    app.build()
    index = load_searchindex(app.outdir / 'searchindex.js')
    assert index['docnames'] == ['escapedtitle', 'index', 'nosearch', 'tocitem']
    # latex is in 'nosearch.rst', and nowhere else
    assert 'latex' not in index['terms']
    # cat is in 'index.rst' but is marked with the 'no-search' class
    assert 'cat' not in index['terms']
    # bat is indexed from 'index.rst' and 'tocitem.rst' (document IDs 0, 2), and
    # not from 'nosearch.rst' (document ID 1)
    assert 'bat' in index['terms']
    assert index['terms']['bat'] == [1, 3]


@pytest.mark.sphinx(
    'html',
    testroot='search',
    parallel=3,
    freshenv=True,
)
def test_parallel(app: SphinxTestApp) -> None:
    app.build()
    index = load_searchindex(app.outdir / 'searchindex.js')
    assert index['docnames'] == ['escapedtitle', 'index', 'nosearch', 'tocitem']


@pytest.mark.sphinx('html', testroot='search')
def test_search_index_is_deterministic(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    index = load_searchindex(app.outdir / 'searchindex.js')
    # Pretty print the index. Only shown by pytest on failure.
    print(f'searchindex.js contents:\n\n{json.dumps(index, indent=2)}')
    assert_is_sorted(index, '')


def is_title_tuple_type(item: list[int | str]) -> bool:
    """In the search index, titles inside .alltitles are stored as a tuple of
    (document_idx, title_anchor). Tuples are represented as lists in JSON,
    but their contents must not be sorted. We cannot sort them anyway, as
    document_idx is an int and title_anchor is a str.
    """
    return len(item) == 2 and isinstance(item[0], int) and isinstance(item[1], str)


def assert_is_sorted(
    item: dict[str, str] | list[int | str] | int | str, path: str
) -> None:
    lists_not_to_sort = {
        # Each element of .titles is related to the element of .docnames in the same position.
        # The ordering is deterministic because .docnames is sorted.
        '.titles',
        # Each element of .filenames is related to the element of .docnames in the same position.
        # The ordering is deterministic because .docnames is sorted.
        '.filenames',
    }

    err_path = path or '<root>'
    if isinstance(item, dict):
        assert list(item.keys()) == sorted(item.keys()), f'{err_path} is not sorted'
        for key, value in item.items():
            assert_is_sorted(value, f'{path}.{key}')
    elif isinstance(item, list):
        if not is_title_tuple_type(item) and path not in lists_not_to_sort:
            # sort nulls last; http://stackoverflow.com/questions/19868767/
            assert item == sorted(item, key=lambda x: (x is None, x)), (
                f'{err_path} is not sorted'
            )
        for i, child in enumerate(item):
            assert_is_sorted(child, f'{path}[{i}]')


@pytest.mark.parametrize('directory', JAVASCRIPT_TEST_ROOTS, ids=lambda p: p.name)
def test_check_js_search_indexes(make_app, sphinx_test_tempdir, directory):
    app = make_app(
        'html',
        srcdir=directory,
        builddir=sphinx_test_tempdir / directory.name,
    )
    app.build()

    fresh_searchindex = app.outdir / 'searchindex.js'
    existing_searchindex = (
        TESTS_ROOT / 'js' / 'fixtures' / directory.name / 'searchindex.js'
    )

    msg = (
        f'Search index fixture {existing_searchindex} does not match regenerated copy.'
    )
    assert fresh_searchindex.read_bytes() == existing_searchindex.read_bytes(), msg

    existing_language_data = (
        TESTS_ROOT / 'js' / 'fixtures' / directory.name / 'language_data.js.txt'
    )

    if existing_language_data.exists() or directory.name == 'pashto':
        fresh_language_data = app.outdir / '_static' / 'language_data.js'

        msg = (
            f'Language data fixture {existing_language_data} '
            'does not match regenerated copy.'
        )
        assert fresh_language_data.read_text(
            encoding='utf-8'
        ) == existing_language_data.read_text(encoding='utf-8'), msg
