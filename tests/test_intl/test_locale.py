"""Test locale."""

from __future__ import annotations

import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

from sphinx import locale

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from sphinx.testing.util import SphinxTestApp


@pytest.fixture(autouse=True)
def _cleanup_translations() -> Iterator[None]:
    yield
    locale.translators.clear()


def test_init(rootdir: Path) -> None:
    # not initialized yet
    _ = locale.get_translation('myext')
    assert _('Hello world') == 'Hello world'
    assert _('Hello sphinx') == 'Hello sphinx'
    assert _('Hello reST') == 'Hello reST'

    # load locale1
    locale.init([rootdir / 'test-locale' / 'locale1'], 'en', 'myext')
    _ = locale.get_translation('myext')
    assert _('Hello world') == 'HELLO WORLD'
    assert _('Hello sphinx') == 'Hello sphinx'
    assert _('Hello reST') == 'Hello reST'

    # load a catalog to unrelated namespace
    locale.init([rootdir / 'test-locale' / 'locale2'], 'en', 'myext', 'mynamespace')
    _ = locale.get_translation('myext')
    assert _('Hello world') == 'HELLO WORLD'
    assert _('Hello sphinx') == 'Hello sphinx'  # nothing changed here
    assert _('Hello reST') == 'Hello reST'

    # load locale2 in addition
    locale.init([rootdir / 'test-locale' / 'locale2'], 'en', 'myext')
    _ = locale.get_translation('myext')
    assert _('Hello world') == 'HELLO WORLD'
    assert _('Hello sphinx') == 'HELLO SPHINX'
    assert _('Hello reST') == 'Hello reST'


def test_init_with_unknown_language(rootdir: Path) -> None:
    locale.init([rootdir / 'test-locale' / 'locale1'], 'unknown', 'myext')
    _ = locale.get_translation('myext')
    assert _('Hello world') == 'Hello world'
    assert _('Hello sphinx') == 'Hello sphinx'
    assert _('Hello reST') == 'Hello reST'


@pytest.mark.sphinx('html', testroot='root')
def test_add_message_catalog(app: SphinxTestApp, rootdir: Path) -> None:
    app.config.language = 'en'
    app.add_message_catalog('myext', rootdir / 'test-locale' / 'locale1')
    _ = locale.get_translation('myext')
    assert _('Hello world') == 'HELLO WORLD'
    assert _('Hello sphinx') == 'Hello sphinx'
    assert _('Hello reST') == 'Hello reST'


def _empty_language_translation(rootdir: Path) -> Callable[[str], str]:
    locale_dirs, catalog = [rootdir / 'test-locale' / 'locale1'], 'myext'
    locale.translators.clear()
    locale.init(locale_dirs, language=None, catalog=catalog)
    return locale.get_translation(catalog)


def test_init_environment_language(
    rootdir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as m:
        m.setenv('LANGUAGE', 'en_US:en')
        _ = _empty_language_translation(rootdir)
        assert _('Hello world') == 'HELLO WORLD'

    with monkeypatch.context() as m:
        m.setenv('LANGUAGE', 'et_EE:et')
        _ = _empty_language_translation(rootdir)
        assert _('Hello world') == 'Tere maailm'


_BUILD_TWO_LANGUAGES = """
import sys
from pathlib import Path
from sphinx.application import Sphinx
from sphinx.testing.util import _clean_up_global_state
from sphinx.util.docutils import docutils_namespace, patch_docutils

tmp = Path(sys.argv[1])
src = tmp / 'src'
src.mkdir()
(src / 'index.rst').write_text('.. py:module:: spam\\n', encoding='utf-8')
for lang in ('fr', 'en'):
    out = tmp / lang
    with patch_docutils(src), docutils_namespace():
        Sphinx(src, None, out, out / '.doctrees', 'html',
               confoverrides={'language': lang}, status=None, warning=None).build()
    _clean_up_global_state()
"""


def test_domain_index_title_follows_language(tmp_path: Path) -> None:
    """https://github.com/sphinx-doc/sphinx/issues/13448"""
    # A fresh interpreter is needed: the bug depends on the language that is
    # active when the Python domain is first imported.
    # Python 3.16 deprecates typing.AnyStr, which some dependencies still use;
    # CI tolerates that warning, so the child process must as well.
    result = subprocess.run(
        [
            sys.executable,
            '-W',
            "default:'typing.AnyStr' is deprecated:DeprecationWarning",
            '-c',
            _BUILD_TWO_LANGUAGES,
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    html = (tmp_path / 'en' / 'py-modindex.html').read_text(encoding='utf-8')
    assert '<h1>Python Module Index</h1>' in html
    assert 'Index des modules Python' not in html


def test_python_module_index_names_are_lazy() -> None:
    from sphinx.domains.python import PythonModuleIndex
    from sphinx.locale import _TranslationProxy

    assert isinstance(PythonModuleIndex.localname, _TranslationProxy)
    assert isinstance(PythonModuleIndex.shortname, _TranslationProxy)
