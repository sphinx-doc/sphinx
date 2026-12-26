"""Test the HTML builder and check output against XPath."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest

from sphinx.builders.html import StandaloneHTMLBuilder

from tests.test_builders.xpath_html_util import _intradocument_hyperlink_check
from tests.test_builders.xpath_util import check_xpath

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path
    from xml.etree.ElementTree import Element, ElementTree

    from sphinx.testing.util import SphinxTestApp


@pytest.mark.sphinx('html', testroot='toctree-glob')
def test_relations(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    assert isinstance(app.builder, StandaloneHTMLBuilder)  # type-checking
    assert app.builder.relations['index'] == [None, None, 'foo']
    assert app.builder.relations['foo'] == ['index', 'index', 'bar/index']
    assert app.builder.relations['bar/index'] == ['index', 'foo', 'bar/bar_1']
    assert app.builder.relations['bar/bar_1'] == ['bar/index', 'bar/index', 'bar/bar_2']
    assert app.builder.relations['bar/bar_2'] == ['bar/index', 'bar/bar_1', 'bar/bar_3']
    assert app.builder.relations['bar/bar_3'] == [
        'bar/index',
        'bar/bar_2',
        'bar/bar_4/index',
    ]
    assert app.builder.relations['bar/bar_4/index'] == ['bar/index', 'bar/bar_3', 'baz']
    assert app.builder.relations['baz'] == ['index', 'bar/bar_4/index', 'qux/index']
    assert app.builder.relations['qux/index'] == ['index', 'baz', 'qux/qux_1']
    assert app.builder.relations['qux/qux_1'] == ['qux/index', 'qux/index', 'qux/qux_2']
    assert app.builder.relations['qux/qux_2'] == ['qux/index', 'qux/qux_1', None]
    assert 'quux' not in app.builder.relations


@pytest.mark.sphinx('singlehtml', testroot='toctree-empty')
def test_singlehtml_toctree(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    assert isinstance(app.builder, StandaloneHTMLBuilder)  # type-checking
    try:
        app.builder._get_local_toctree('index')
    except AttributeError:
        pytest.fail('Unexpected AttributeError in app.builder.fix_refuris')


@pytest.mark.sphinx(
    'html',
    testroot='toctree',
    srcdir='numbered-toctree',
)
def test_numbered_toctree(app: SphinxTestApp) -> None:
    # give argument to :numbered: option
    index = (app.srcdir / 'index.rst').read_text(encoding='utf8')
    index = re.sub(':numbered:.*', ':numbered: 1', index)
    (app.srcdir / 'index.rst').write_text(index, encoding='utf8')
    app.build(force_all=True)


@pytest.mark.parametrize(
    'expect',
    [
        # internal references should be same-document; external should not
        (".//a[@class='reference internal']", _intradocument_hyperlink_check),
        (".//a[@class='reference external']", r'https?://'),
    ],
)
@pytest.mark.sphinx('singlehtml', testroot='toctree')
def test_singlehtml_hyperlinks(
    app: SphinxTestApp,
    cached_etree_parse: Callable[[Path], ElementTree],
    expect: tuple[str, str | Callable[[Sequence[Element]], None]],
) -> None:
    app.build()
    check_xpath(cached_etree_parse(app.outdir / 'index.html'), 'index.html', *expect)


@pytest.mark.sphinx(
    'html',
    testroot='toctree-multiple-parents',
    confoverrides={'html_theme': 'alabaster'},
)
def test_toctree_multiple_parents(
    app: SphinxTestApp, cached_etree_parse: Callable[[Path], ElementTree]
) -> None:
    # The lexicographically greatest parent of the document in global toctree
    # should be chosen, regardless of the order in which files are read
    with patch.object(app.builder, '_read_serial') as m:
        # Read files in reversed order
        _read_serial = type(app.builder)._read_serial
        m.side_effect = lambda docnames: _read_serial(app.builder, docnames[::-1])
        app.build()
        # Check if charlie is a child of delta in charlie.html
        xpath_delta_children = (
            ".//ul[@class='current']//a[@href='delta.html']/../ul/li//a"
        )
        etree = cached_etree_parse(app.outdir / 'charlie.html')
        check_xpath(etree, 'charlie.html', xpath=xpath_delta_children, check='Charlie')


@pytest.mark.sphinx('html', testroot='toctree-self')
def test_toctree_self_sections(
    app: SphinxTestApp, cached_etree_parse: Callable[[Path], ElementTree]
) -> None:
    app.build()
    index = cached_etree_parse(app.outdir / 'index.html')
    local_links = index.findall(".//section[@id='how-to-guides']//li/a")
    assert [a.get('href') for a in local_links] == ['install.html', 'deploy.html']

    # A nested landing page already contributes its headings to the parent.
    reference = cached_etree_parse(app.outdir / 'reference.html')
    local_links = reference.findall(".//section[@id='commands']//li/a")
    assert [a.get('href') for a in local_links] == ['build.html']
    assert isinstance(app.builder, StandaloneHTMLBuilder)
    assert app.builder.relations['build'] == ['reference', 'reference', 'install']

    for page, prefix in [('index', ''), ('install', 'index.html')]:
        tree = cached_etree_parse(app.outdir / f'{page}.html')
        links = tree.findall(".//div[@class='sphinxsidebarwrapper']//li/a")
        assert [(a.text, a.get('href')) for a in links] == [
            ('Guides', prefix or '#'),
            ('Installation', f'{prefix}#installation'),
            ('Production', f'{prefix}#production'),
            ('Reference', 'reference.html'),
            ('Commands', 'reference.html#commands'),
        ]
    assert not app.warning.getvalue()


@pytest.mark.sphinx('singlehtml', testroot='toctree-self')
def test_singlehtml_self_sections(
    app: SphinxTestApp, cached_etree_parse: Callable[[Path], ElementTree]
) -> None:
    app.build()
    tree = cached_etree_parse(app.outdir / 'index.html')
    links = tree.findall(".//div[@class='sphinxsidebarwrapper']//li/a")
    targets = {a.text: a.get('href') for a in links}
    assert targets['Installation'] == '#installation'
    assert targets['Production'] == '#production'
    assert targets['Commands'] == '#commands'
