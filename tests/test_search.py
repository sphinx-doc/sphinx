"""Test the search index builder."""

from __future__ import annotations

import json
import re
from io import BytesIO
from typing import TYPE_CHECKING

import pytest
from babel.messages.catalog import Catalog
from babel.messages.mofile import write_mo
from docutils import frontend, nodes, utils
from docutils.parsers import rst

from sphinx import addnodes
from sphinx.search import IndexBuilder, _collect_sections, _original_text, js_text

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


@pytest.mark.parametrize(
    ('js_stemmer_rawcode', 'stemmer_class'),
    [
        ('english-stemmer.js', 'EnglishStemmer'),
        # dutch_porter-stemmer.js is the only one with an underscore
        ('dutch_porter-stemmer.js', 'DutchPorterStemmer'),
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


@pytest.mark.sphinx('html', testroot='search', srcdir='search_stemmer_on')
def test_html_search_stemmer_default(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    options = app.outdir / '_static' / 'documentation_options.js'
    assert 'SEARCH_STEMMER: true,' in options.read_text(encoding='utf8')


@pytest.mark.sphinx(
    'html',
    testroot='search',
    srcdir='search_stemmer_off',
    confoverrides={'html_search_stemmer': False},
)
def test_html_search_stemmer_off(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    options = app.outdir / '_static' / 'documentation_options.js'
    assert 'SEARCH_STEMMER: false,' in options.read_text(encoding='utf8')


@pytest.mark.sphinx('html', testroot='_blank', srcdir='search_text_contents')
def test_search_text_without_tables_of_contents(make_app, app_params):
    args, kwargs = app_params
    srcdir = kwargs['srcdir']
    srcdir.joinpath('index.rst').write_text(
        'Main\n====\n\nBefore.\n\n'
        '.. toctree::\n   :caption: Pages\n\n   other\n\n'
        'After, see :doc:`other`.\n',
        encoding='utf-8',
    )
    srcdir.joinpath('other.rst').write_text(
        'Other Page\n==========\n\n.. contents:: Local List\n\n'
        'First Part\n----------\n\n* :doc:`index`\n* Item\n\n'
        '.. topic:: A Topic\n\n   Topic text.\n',
        encoding='utf-8',
    )
    app = make_app(*args, **kwargs)
    app.build(force_all=True)

    text = js_text.loads((app.outdir / 'searchtext.js').read_text(encoding='utf-8'))
    # Links in lists and paragraphs stay, only the tables of contents are left out.
    assert text == {
        'index': [['main', 'Main', 'Before.', 'After, see Other Page.']],
        'other': [
            ['other-page', 'Other Page'],
            ['first-part', 'First Part', 'Main', 'Item', 'A Topic', 'Topic text.'],
        ],
    }


@pytest.mark.sphinx('html', testroot='_blank', srcdir='search_text_early')
def test_search_text_before_first_heading(make_app, app_params):
    args, kwargs = app_params
    srcdir = kwargs['srcdir']
    srcdir.joinpath('index.rst').write_text(
        'Early text.\n\n.. a comment\n\n.. note:: Early note.\n\n'
        'Main\n====\n\nLater text.\n\nPart\n----\n\nPart text.\n',
        encoding='utf-8',
    )
    srcdir.joinpath('plain.rst').write_text(
        ':orphan:\n\nOnly text.\n\n* Item\n', encoding='utf-8'
    )
    srcdir.joinpath('empty.rst').write_text(':orphan:\n', encoding='utf-8')
    app = make_app(*args, **kwargs)
    app.build(force_all=True)

    text = js_text.loads((app.outdir / 'searchtext.js').read_text(encoding='utf-8'))
    assert text == {
        # The early text belongs to the page, and follows its heading.
        'index': [
            ['main', 'Main', 'Early text.', 'Early note.', 'Later text.'],
            ['part', 'Part', 'Part text.'],
        ],
        # A page without headings is one section without an anchor and heading.
        'plain': [['', '', 'Only text.', 'Item']],
        'empty': [],
    }


@pytest.mark.sphinx('html', testroot='_blank', srcdir='search_text_no_search')
def test_search_text_without_hidden_text(make_app, app_params):
    args, kwargs = app_params
    srcdir = kwargs['srcdir']
    srcdir.joinpath('index.rst').write_text(
        '.. role:: no-search\n'
        '.. role:: raw-html(raw)\n   :format: html\n\n'
        'Main\n====\n\n'
        'One :no-search:`hidden` two :raw-html:`<br>` three _`target`.\n\n'
        '.. container:: no-search\n\n   Hidden block.\n\n'
        '.. py:function:: spam(a, b)\n\n'
        '.. rst-class:: no-search\n\n'
        'Hidden Part\n-----------\n\nHidden text.\n\n'
        'Open Part\n---------\n\nOpen text.\n',
        encoding='utf-8',
    )
    srcdir.joinpath('page.rst').write_text(
        ':orphan:\n:no-search:\n\nHidden Page\n===========\n\nHidden text.\n',
        encoding='utf-8',
    )
    app = make_app(*args, **kwargs)
    app.build(force_all=True)

    text = js_text.loads((app.outdir / 'searchtext.js').read_text(encoding='utf-8'))
    assert text == {
        'index': [
            ['main', 'Main', 'One two three target.', 'spam(a, b)'],
            ['open-part', 'Open Part', 'Open text.'],
        ],
        'page': [],
    }
    # The page still has the hidden text.
    assert 'hidden' in (app.outdir / 'index.html').read_text(encoding='utf-8')


def test_search_text_is_not_changed() -> None:
    # Accents can be separate characters, and quotes have many forms. Keep them.
    text = 'Bie\u0302n Biên एफ़ 网格 “cat” doesn’t "dog" isn\'t – … --'
    document = utils.new_document('test')
    section = nodes.section('', nodes.title(text=text), ids=['id1'])
    section += nodes.paragraph(text=f'1 {text}\n2')
    document += section
    # Only the line break is a space, as in a browser.
    assert _collect_sections(document) == [['id1', text, f'1 {text} 2']]


@pytest.mark.sphinx('html', testroot='_blank', srcdir='search_text_original')
def test_search_text_of_translations_has_original_text(make_app, app_params):
    args, kwargs = app_params
    srcdir = kwargs['srcdir']
    srcdir.joinpath('index.rst').write_text(
        '.. role:: no-search\n'
        '.. role:: raw-html(raw)\n   :format: html\n\n'
        'Main\n====\n\n'
        'Use **Edit Mode**, see :doc:`other` and :ref:`part`.\n\n'
        'Look at :doc:`my page <other>` for |thing|.\n\n'
        'One :no-search:`hidden` two :raw-html:`<br>` three.\n\n'
        'Not translated.\n\nSame text.\n\n'
        '.. |thing| replace:: Blender\n\n'
        '.. toctree::\n\n   other\n',
        encoding='utf-8',
    )
    srcdir.joinpath('other.rst').write_text(
        'Edit Mode\n=========\n\n.. _part:\n\nFace\n----\n\nText.\n',
        encoding='utf-8',
    )
    locale_dir = srcdir / 'locale' / 'zh_CN' / 'LC_MESSAGES'
    locale_dir.mkdir(parents=True)
    catalog = Catalog(locale='zh_CN')
    for message, translation in {
        'Main': '主页',
        'Use **Edit Mode**, see :doc:`other` and :ref:`part`.': (
            '使用 **编辑模式**，见 :doc:`other` 和 :ref:`part`。'
        ),
        'Look at :doc:`my page <other>` for |thing|.': (
            '看 :doc:`我的页面 <other>` |thing|'
        ),
        'One :no-search:`hidden` two :raw-html:`<br>` three.': '一二三。',
        'Same text.': 'Same text.',
        'Edit Mode': '编辑模式',
        'Face': '面',
    }.items():
        catalog.add(message, translation)
    for domain in ('index', 'other'):
        with open(locale_dir / f'{domain}.mo', 'wb') as f:
            write_mo(f, catalog)
    kwargs['confoverrides'] = {
        'language': 'zh_CN',
        'locale_dirs': ['locale'],
        'gettext_autobuild': False,
    }
    app = make_app(*args, **kwargs)
    app.build(force_all=True)

    path = app.outdir / 'searchtext.js'
    text = js_text.loads(path.read_text(encoding='utf-8'))
    # A translated block is a pair: the translated text and the original text.
    # Both are as readers would see them, with the titles of links and no markup.
    expected = {
        'index': [
            [
                'main',
                ['主页', 'Main'],
                [
                    '使用 编辑模式，见 编辑模式 和 面。',
                    'Use Edit Mode, see Edit Mode and Face.',
                ],
                ['看 我的页面 Blender', 'Look at my page for Blender.'],
                # What is hidden from the search is not in the original text either.
                ['一二三。', 'One two three.'],
                'Not translated.',
                'Same text.',
            ]
        ],
        'other': [
            ['edit-mode', ['编辑模式', 'Edit Mode']],
            ['face', ['面', 'Face'], 'Text.'],
        ],
    }
    assert text == expected

    # A later build of one page keeps the original text of the others.
    srcdir.joinpath('index.rst').write_text(
        srcdir.joinpath('index.rst').read_text(encoding='utf-8') + '\nNew.\n',
        encoding='utf-8',
    )
    app = make_app(*args, **kwargs)
    app.build()
    text = js_text.loads(path.read_text(encoding='utf-8'))
    expected['index'][0].append('New.')
    assert text == expected


@pytest.mark.parametrize('builder', ['xml', 'pseudoxml'])
def test_xml_has_no_original_text(make_app, tmp_path, builder):
    (tmp_path / 'conf.py').touch()
    source = 'Main\n====\n\nSee :doc:`index`.\n'
    (tmp_path / 'index.rst').write_text(source, encoding='utf-8')
    locale_dir = tmp_path / 'locale' / 'de' / 'LC_MESSAGES'
    locale_dir.mkdir(parents=True)
    catalog = Catalog(locale='de')
    catalog.add('Main', 'Start')
    catalog.add('See :doc:`index`.', 'Siehe :doc:`index`.')
    with open(locale_dir / 'index.mo', 'wb') as f:
        write_mo(f, catalog)
    app = make_app(
        builder,
        srcdir=tmp_path,
        confoverrides={
            'language': 'de',
            'locale_dirs': ['locale'],
            'gettext_autobuild': False,
        },
    )
    app.build(force_all=True)
    output = (app.outdir / f'index.{builder}').read_text(encoding='utf-8')
    assert 'Siehe' in output
    assert 'original_text=' not in output
    assert '\ue000' not in output
    # The text is still there for HTML pages, which can use the same environment.
    paragraph = next(app.env.get_doctree('index').findall(nodes.paragraph))
    assert paragraph['original_text'] == 'See \ue000doc:index\ue001.'


def test_original_text_of_link_without_refdoc() -> None:
    # The roles of extensions can make links without the attribute 'refdoc'.
    document = utils.new_document('test')
    link = addnodes.pending_xref(
        '', nodes.inline(text='x'), reftype='doc', reftarget='/page', refexplicit=False
    )
    assert _original_text(link, document) == '\ue000doc:page\ue001'


@pytest.mark.parametrize('builder', ['html', 'json', 'pickle'])
def test_only_html_builders_collect_full_text(
    make_app, rootdir, sphinx_test_tempdir, builder
):
    app = make_app(
        builder,
        srcdir=rootdir / 'test-search',
        builddir=sphinx_test_tempdir / f'search_text_{builder}',
    )
    app.build(force_all=True)
    has_text = builder == 'html'
    assert bool(app.builder.indexer._text) is has_text
    assert (app.outdir / 'searchtext.js').exists() is has_text


@pytest.mark.parametrize('builder', ['html', 'dirhtml'])
@pytest.mark.parametrize(
    ('content', 'has_options', 'headings'),
    [
        ('<div id="search-results"></div>', True, ['Search']),
        ("<ul class=x id='search-results'></ul>", True, ['Search']),
        # The theme has its own heading.
        ('<h1 class="x">Find</h1><div id="search-results"></div>', True, ['Find']),
        # The theme puts the options in another place.
        (
            '{% include "searchoptions.html" %}<hr><div id="search-results"></div>',
            True,
            [],
        ),
        # A theme with another search does not have the element for the results.
        ('<div id="search-results-own"></div>', False, []),
    ],
)
def test_search_options_in_own_search_page(
    make_app, tmp_path, builder, content, has_options, headings
):
    # The sidebars of the theme have a heading with the name of the project.
    (tmp_path / 'conf.py').write_text(
        "templates_path = ['templates']\nhtml_sidebars = {'**': []}\n", 'utf-8'
    )
    (tmp_path / 'index.rst').write_text('Test\n====\n', encoding='utf-8')
    (tmp_path / 'templates').mkdir()
    (tmp_path / 'templates' / 'search.html').write_text(
        '{% extends "layout.html" %}{% block body %}' + content + '{% endblock %}',
        encoding='utf-8',
    )
    app = make_app(builder, srcdir=tmp_path)
    app.build()

    is_dirhtml = builder == 'dirhtml'
    page = app.outdir / ('search/index.html' if is_dirhtml else 'search.html')
    html = page.read_text(encoding='utf-8')
    # The options are there once, before the results.
    assert html.count('name="stemmer"') == int(has_options)
    if has_options:
        assert html.index('name="stemmer"') < html.index('search-results')
        root = '../' if is_dirhtml else ''
        assert f'href="{root}_static/searchoptions.css"' in html
    # The page has one heading, which is before the options.
    assert re.findall(r'<h1[^>]*>(.*?)</h1>', html) == headings
    if headings and has_options:
        assert html.index('<h1') < html.index('name="stemmer"')
    # Other pages do not get them.
    assert 'name="stemmer"' not in (app.outdir / 'index.html').read_text('utf-8')


class ReplacedIndex:
    """An index of an extension, with only the methods that Sphinx 9.1 uses."""

    def __init__(self, index: IndexBuilder) -> None:
        for name in (
            'context_for_searchtool',
            'dump',
            'feed',
            'get_js_stemmer_rawcodes',
            'label',
            'load',
            'prune',
        ):
            setattr(self, name, getattr(index, name))


def test_extension_can_replace_the_index(make_app, rootdir, tmp_path):
    def build(outdir, replace_index):
        app = make_app(
            srcdir=rootdir / 'test-search',
            builddir=tmp_path / outdir,
            confoverrides={'html_search_stemmer': False},
        )
        load_indexer = app.builder.load_indexer

        def load_replaced_indexer(docnames):
            app.builder.indexer = ReplacedIndex(app.builder.indexer)
            load_indexer(docnames)

        if replace_index:
            app.builder.load_indexer = load_replaced_indexer
        app.build(force_all=True)
        # A later build also reads the index of the one before.
        app.build(filenames=[app.srcdir / 'index.rst'])
        assert "couldn't be loaded" not in app.warning.getvalue()
        return {
            name: (app.outdir / name).read_text(encoding='utf-8')
            for name in (
                'searchindex.js',
                'search.html',
                '_static/documentation_options.js',
            )
        }, (app.outdir / 'searchtext.js').exists()

    stock, stock_has_text = build('stock', replace_index=False)
    replaced, replaced_has_text = build('replaced', replace_index=True)

    # The normal search is the same.
    assert replaced['searchindex.js'] == stock['searchindex.js']
    assert 'name="q"' in replaced['search.html']
    # The exact search is only there with its own index.
    for files, has_text in ((stock, stock_has_text), (replaced, replaced_has_text)):
        is_stock = files is stock
        assert has_text is is_stock
        assert ('name="stemmer"' in files['search.html']) is is_stock
        value = f'SEARCH_FULL_TEXT: {str(is_stock).lower()}'
        assert value in files['_static/documentation_options.js']
