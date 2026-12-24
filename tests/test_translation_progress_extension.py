"""Tests for the translation progress extension."""

from __future__ import annotations

from docutils import nodes
from docutils.utils import new_document

from sphinx.ext.translation_progress import add_translation_notice


def test_translation_notice() -> None:
    document = new_document('test')
    section = nodes.section()
    section += nodes.title('', 'Title')
    section += nodes.paragraph('', 'Body')
    document += section
    document['translation_progress'] = {'total': 4, 'translated': 3}

    add_translation_notice(None, document, 'test')  # type: ignore[arg-type]

    assert isinstance(section[0], nodes.title)
    assert isinstance(section[1], nodes.note)
    assert '75% complete' in section[1].astext()


def test_complete_or_empty_translation_has_no_notice() -> None:
    for progress in ({'total': 4, 'translated': 4}, {'total': 0, 'translated': 0}):
        document = new_document('test')
        document['translation_progress'] = progress
        add_translation_notice(None, document, 'test')  # type: ignore[arg-type]
        assert not list(document.findall(nodes.note))
