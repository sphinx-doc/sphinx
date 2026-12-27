"""Test the HTML builder and check output against XPath."""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

import sphinx.builders.html
from sphinx.builders.html._assets import _file_checksum
from sphinx.errors import ThemeError

if TYPE_CHECKING:
    from collections.abc import Callable

    from sphinx.testing.util import SphinxTestApp

BSD_2_CLAUSE_HEADER = (
    '// @license magnet:?xt=urn:btih:87f119ba0b429ba17a44b4bffcab33165ebdacc0'
    '&dn=freebsd.txt BSD-2-Clause\n'
    '// SPDX-FileCopyrightText: 2007-2026 by the Sphinx team (see AUTHORS file)\n'
    '// SPDX-License-Identifier: BSD-2-Clause\n'
)
BSD_3_CLAUSE_HEADER = (
    '// @license magnet:?xt=urn:btih:c80d50af7d3db9be66a4d0a86db0286e4fd33292'
    '&dn=bsd-3-clause.txt BSD-3-Clause\n'
    '// SPDX-FileCopyrightText: 2001-2025 Snowball contributors\n'
    '// SPDX-License-Identifier: BSD-3-Clause\n'
)
MIT_HEADER = (
    '// @license magnet:?xt=urn:btih:d3d9a9a6595521f9666a5e94cc830dab83b65699'
    '&dn=expat.txt Expat\n'
    '// SPDX-FileCopyrightText: 2010 Wouter van der Graaf\n'
    '// SPDX-License-Identifier: MIT\n'
)
LICENSE_END = '// @license-end\n'


def _assert_js_license(path: Path, header: str) -> None:
    content = path.read_text(encoding='utf-8')
    assert content.startswith(header)
    assert content.rstrip('\n').endswith(LICENSE_END.rstrip('\n'))
    assert content.count('// @license ') == content.count('// @license-end')


@pytest.mark.sphinx('html', testroot='html_assets')
def test_html_assets(app: SphinxTestApp) -> None:
    app.build(force_all=True)

    # exclude_path and its family
    assert not (app.outdir / 'static' / 'index.html').exists()
    assert not (app.outdir / 'extra' / 'index.html').exists()

    # html_static_path
    assert not (app.outdir / '_static' / '.htaccess').exists()
    assert not (app.outdir / '_static' / '.htpasswd').exists()
    assert (app.outdir / '_static' / 'API.html').exists()
    assert (app.outdir / '_static' / 'API.html').read_text(
        encoding='utf8'
    ) == 'Sphinx-1.4.4'
    assert (app.outdir / '_static' / 'css' / 'style.css').exists()
    assert (app.outdir / '_static' / 'js' / 'custom.js').exists()
    assert (app.outdir / '_static' / 'rimg.png').exists()
    assert not (app.outdir / '_static' / '_build' / 'index.html').exists()
    assert (app.outdir / '_static' / 'background.png').exists()
    assert not (app.outdir / '_static' / 'subdir' / '.htaccess').exists()
    assert not (app.outdir / '_static' / 'subdir' / '.htpasswd').exists()

    # html_extra_path
    assert (app.outdir / '.htaccess').exists()
    assert not (app.outdir / '.htpasswd').exists()
    assert (app.outdir / 'API.html.jinja').exists()
    assert (app.outdir / 'css/style.css').exists()
    assert (app.outdir / 'rimg.png').exists()
    assert not (app.outdir / '_build' / 'index.html').exists()
    assert (app.outdir / 'background.png').exists()
    assert (app.outdir / 'subdir' / '.htaccess').exists()
    assert not (app.outdir / 'subdir' / '.htpasswd').exists()

    # html_css_files
    content = (app.outdir / 'index.html').read_text(encoding='utf8')
    assert (
        '<link rel="stylesheet" type="text/css" href="_static/css/style.css" />'
    ) in content
    assert (
        '<link media="print" rel="stylesheet" title="title" type="text/css" '
        'href="https://example.com/custom.css" />'
    ) in content

    # html_js_files
    assert '<script src="_static/js/custom.js"></script>' in content
    assert (
        '<script async="async" src="https://example.com/script.js"></script>'
    ) in content


@pytest.mark.sphinx('html', testroot='html_assets')
def test_assets_order(app: SphinxTestApp, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sphinx.builders.html, '_file_checksum', lambda o, f: '')

    app.add_css_file('normal.css')
    app.add_css_file('early.css', priority=100)
    app.add_css_file('late.css', priority=750)
    app.add_css_file('lazy.css', priority=900)
    app.add_js_file('normal.js')
    app.add_js_file('early.js', priority=100)
    app.add_js_file('late.js', priority=750)
    app.add_js_file('lazy.js', priority=900)

    app.build(force_all=True)
    content = (app.outdir / 'index.html').read_text(encoding='utf8')

    # css_files
    expected = [
        '_static/early.css',
        '_static/pygments.css',
        'https://example.com/custom.css',
        '_static/normal.css',
        '_static/late.css',
        '_static/css/style.css',
        '_static/lazy.css',
    ]
    pattern = '.*'.join(f'href="{re.escape(f)}"' for f in expected)
    assert re.search(pattern, content, re.DOTALL), content

    # js_files
    expected = [
        '_static/early.js',
        '_static/doctools.js',
        '_static/sphinx_highlight.js',
        'https://example.com/script.js',
        '_static/normal.js',
        '_static/late.js',
        '_static/js/custom.js',
        '_static/lazy.js',
    ]
    pattern = '.*'.join(f'src="{re.escape(f)}"' for f in expected)
    assert re.search(pattern, content, re.DOTALL), content


@pytest.mark.sphinx('html', testroot='html_file_checksum')
def test_file_checksum(app: SphinxTestApp) -> None:
    app.add_css_file('stylesheet-a.css')
    app.add_css_file('stylesheet-b.css')
    app.add_css_file('https://example.com/custom.css')
    app.add_js_file('script.js')
    app.add_js_file('empty.js')
    app.add_js_file('https://example.com/script.js')

    app.build(force_all=True)
    content = (app.outdir / 'index.html').read_text(encoding='utf8')

    # checksum for local files
    assert (
        '<link rel="stylesheet" type="text/css" href="_static/stylesheet-a.css?v=e575b6df" />'
    ) in content
    assert (
        '<link rel="stylesheet" type="text/css" href="_static/stylesheet-b.css?v=a2d5cc0f" />'
    ) in content
    assert '<script src="_static/script.js?v=48278d48"></script>' in content

    # empty files have no checksum
    assert '<script src="_static/empty.js"></script>' in content

    # no checksum for hyperlinks
    assert (
        '<link rel="stylesheet" type="text/css" href="https://example.com/custom.css" />'
    ) in content
    assert '<script src="https://example.com/script.js"></script>' in content


def test_file_checksum_query_string() -> None:
    with pytest.raises(
        ThemeError,
        match='Local asset file paths must not contain query strings',
    ):
        _file_checksum(Path(), 'with_query_string.css?dead_parrots=1')

    with pytest.raises(
        ThemeError,
        match='Local asset file paths must not contain query strings',
    ):
        _file_checksum(Path(), 'with_query_string.js?dead_parrots=1')

    with pytest.raises(
        ThemeError,
        match='Local asset file paths must not contain query strings',
    ):
        _file_checksum(Path.cwd(), '_static/with_query_string.css?dead_parrots=1')

    with pytest.raises(
        ThemeError,
        match='Local asset file paths must not contain query strings',
    ):
        _file_checksum(Path.cwd(), '_static/with_query_string.js?dead_parrots=1')


@pytest.mark.sphinx('html', testroot='html_assets')
def test_javscript_loading_method(app: SphinxTestApp) -> None:
    app.add_js_file('normal.js')
    app.add_js_file('early.js', loading_method='async')
    app.add_js_file('late.js', loading_method='defer')

    app.build(force_all=True)
    content = (app.outdir / 'index.html').read_text(encoding='utf8')

    assert '<script src="_static/normal.js"></script>' in content
    assert '<script async="async" src="_static/early.js"></script>' in content
    assert '<script defer="defer" src="_static/late.js"></script>' in content


@pytest.mark.sphinx('html', testroot='ext_static_dir')
def test_extension_static_dir(app: SphinxTestApp) -> None:
    """Test that extension static directories are copied."""
    app.build(force_all=True)

    # Verify extension static files were copied to _static
    assert (app.outdir / '_static' / 'js' / 'myext.js').is_file()
    assert (app.outdir / '_static' / 'css' / 'myext.css').is_file()

    # Verify JS and CSS are included in the HTML output
    content = (app.outdir / 'index.html').read_text(encoding='utf8')
    assert '_static/js/myext.js' in content
    assert '_static/css/myext.css' in content


@pytest.mark.sphinx('html', testroot='basic', confoverrides={'html_theme': 'basic'})
def test_javascript_license_metadata(app: SphinxTestApp) -> None:
    app.build()

    static = app.outdir / '_static'
    for filename in (
        'doctools.js',
        'documentation_options.js',
        'searchtools.js',
        'sphinx_highlight.js',
    ):
        _assert_js_license(static / filename, BSD_2_CLAUSE_HEADER)

    language_data = (static / 'language_data.js').read_text(encoding='utf-8')
    assert language_data.startswith(BSD_2_CLAUSE_HEADER)
    assert BSD_3_CLAUSE_HEADER in language_data
    assert language_data.rstrip('\n').endswith(LICENSE_END.rstrip('\n'))
    assert language_data.count('// @license ') == 2
    assert language_data.count('// @license-end') == 2

    for filename in ('base-stemmer.js', 'english-stemmer.js'):
        _assert_js_license(static / filename, BSD_3_CLAUSE_HEADER)

    _assert_js_license(app.outdir / 'searchindex.js', BSD_2_CLAUSE_HEADER)

    inline_block = (
        '<script>\n'
        + BSD_2_CLAUSE_HEADER
        + 'document.getElementById(\'searchbox\').style.display = "block"\n'
        + LICENSE_END
        + '</script>'
    )
    content = (app.outdir / 'index.html').read_text(encoding='utf-8')
    assert inline_block in content


@pytest.mark.sphinx(
    'html',
    testroot='basic',
    confoverrides={
        'html_theme': 'basic',
        'html_sidebars': {'**': ['searchfield.html']},
    },
)
def test_searchfield_javascript_license_metadata(app: SphinxTestApp) -> None:
    app.build()
    content = (app.outdir / 'index.html').read_text(encoding='utf-8')
    assert 'placeholder="Search"' in content
    assert (
        '<script>\n'
        + BSD_2_CLAUSE_HEADER
        + 'document.getElementById(\'searchbox\').style.display = "block"\n'
        + LICENSE_END
        + '</script>'
    ) in content


@pytest.mark.sphinx('html', testroot='domain-py')
def test_domainindex_javascript_license_metadata(app: SphinxTestApp) -> None:
    app.build()
    content = (app.outdir / 'py-modindex.html').read_text(encoding='utf-8')
    assert (
        '<script>\n'
        + BSD_2_CLAUSE_HEADER
        + '      DOCUMENTATION_OPTIONS.COLLAPSE_INDEX = true;\n'
        + LICENSE_END
        + '    </script>'
    ) in content


@pytest.mark.parametrize(
    ('theme_name', 'expected'),
    [
        (
            'bizstyle',
            (
                ('bizstyle.js', BSD_2_CLAUSE_HEADER),
                ('css3-mediaqueries.js', MIT_HEADER),
                ('css3-mediaqueries_src.js', MIT_HEADER),
            ),
        ),
        ('classic', (('sidebar.js', BSD_2_CLAUSE_HEADER),)),
        ('scrolls', (('theme_extras.js', BSD_2_CLAUSE_HEADER),)),
    ],
)
def test_theme_javascript_license_metadata(
    make_app: Callable[..., SphinxTestApp],
    rootdir: Path,
    sphinx_test_tempdir: Path,
    theme_name: str,
    expected: tuple[tuple[str, str], ...],
) -> None:
    srcdir = sphinx_test_tempdir / f'test-js-license-{theme_name}'
    shutil.copytree(rootdir / 'test-basic', srcdir)

    app = make_app(srcdir=srcdir, confoverrides={'html_theme': theme_name})
    app.build()

    for filename, header in expected:
        _assert_js_license(app.outdir / '_static' / filename, header)


@pytest.mark.sphinx(
    'html',
    testroot='basic',
    confoverrides={'language': 'de'},
)
def test_translations_javascript_license_metadata(app: SphinxTestApp) -> None:
    app.build()
    _assert_js_license(
        app.outdir / '_static' / 'translations.js',
        BSD_2_CLAUSE_HEADER,
    )


@pytest.mark.sphinx('html', testroot='ext_static_dir')
def test_extension_static_dir_registry(app: SphinxTestApp) -> None:
    """Test that extension static directories are registered in the registry."""
    # Verify the static dir is registered
    assert len(app.registry.static_dirs) == 1
    assert app.registry.static_dirs[0].name == 'static'
