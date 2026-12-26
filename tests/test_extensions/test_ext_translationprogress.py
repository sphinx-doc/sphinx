"""Test sphinx.ext.translationprogress extension."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from sphinx.testing.util import SphinxTestApp


@pytest.mark.sphinx('html', testroot='ext-translationprogress', freshenv=True)
def test_note_on_untranslated_document(app: SphinxTestApp) -> None:
    app.build()

    # 2 of 3 messages (title and first paragraph) are translated
    partial = (app.outdir / 'partial.html').read_text(encoding='utf8')
    assert 'class="admonition note"' in partial
    assert (
        'This document is not fully translated. '
        'Translation progress: 2 of 3 messages (66.67%).'
    ) in partial

    # the note comes after the title and before the body text
    title_pos = partial.index('Página parcial')
    note_pos = partial.index('This document is not fully translated.')
    body_pos = partial.index('Este párrafo está traducido.')
    assert title_pos < note_pos < body_pos

    # fully translated documents do not get a note
    complete = (app.outdir / 'complete.html').read_text(encoding='utf8')
    assert 'not fully translated' not in complete
    assert 'Página completa' in complete

    assert app.warning.getvalue() == ''


@pytest.mark.sphinx(
    'html',
    testroot='ext-translationprogress',
    freshenv=True,
    confoverrides={'language': 'en', 'locale_dirs': []},
)
def test_no_note_without_language(app: SphinxTestApp) -> None:
    app.build()

    partial = (app.outdir / 'partial.html').read_text(encoding='utf8')
    assert 'not fully translated' not in partial
    assert 'This paragraph is translated.' in partial


@pytest.mark.sphinx(
    'html',
    testroot='ext-translationprogress',
    freshenv=True,
    confoverrides={
        'translation_progress_note_message': 'Translated: {percent} ({translated}/{total})',
    },
)
def test_custom_message(app: SphinxTestApp) -> None:
    app.build()

    partial = (app.outdir / 'partial.html').read_text(encoding='utf8')
    assert 'Translated: 66.67% (2/3)' in partial
    assert 'This document is not fully translated.' not in partial
    assert app.warning.getvalue() == ''


@pytest.mark.sphinx(
    'html',
    testroot='ext-translationprogress',
    freshenv=True,
    confoverrides={
        'translation_progress_ignored_documents': ['partial'],
    },
)
def test_ignored_documents(app: SphinxTestApp) -> None:
    app.build()

    partial = (app.outdir / 'partial.html').read_text(encoding='utf8')
    assert 'not fully translated' not in partial
    assert 'Página parcial' in partial


@pytest.mark.sphinx(
    'html',
    testroot='ext-translationprogress',
    freshenv=True,
    confoverrides={
        'translation_progress_note_message': 'Broken {unknown}',
    },
)
def test_invalid_message_template(app: SphinxTestApp) -> None:
    app.build()

    partial = (app.outdir / 'partial.html').read_text(encoding='utf8')
    # falls back to the default message
    assert (
        'This document is not fully translated. '
        'Translation progress: 2 of 3 messages (66.67%).'
    ) in partial
    assert 'invalid translation_progress_note_message' in app.warning.getvalue()
