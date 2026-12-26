"""Show a note on documents that are not fully translated.

Projects that publish translations in progress can use this extension to
warn readers about untranslated content.  It adds a note at the top of every
document that is not fully translated, showing the translation progress of
that document.
"""

from __future__ import annotations

from fnmatch import fnmatchcase
from typing import TYPE_CHECKING

from docutils import nodes

import sphinx
from sphinx.locale import __
from sphinx.transforms import SphinxTransform
from sphinx.util import logging

if TYPE_CHECKING:
    from typing import Any

    from sphinx.application import Sphinx
    from sphinx.util.typing import ExtensionMetadata

logger = logging.getLogger(__name__)

_DEFAULT_MESSAGE = (
    'This document is not fully translated. '
    'Translation progress: {translated} of {total} messages ({percent}).'
)


class TranslationProgressNote(SphinxTransform):
    """Add a note about missing translations to a document."""

    # after Locale (20), TranslationProgressTotaliser (25) and substitutions (210)
    default_priority = 960

    def apply(self, **kwargs: Any) -> None:
        progress = self.document.get('translation_progress')
        if not progress:
            return

        total = progress['total']
        translated = progress['translated']
        if total <= 0 or translated >= total:
            return

        docname = self.env.current_document.docname
        ignored = self.config.translation_progress_ignored_documents
        if any(fnmatchcase(docname, pattern) for pattern in ignored):
            return

        percent = f'{translated / total:.2%}'
        template = self.config.translation_progress_note_message
        try:
            text = template.format(
                translated=translated, total=total, percent=percent
            )
        except (IndexError, KeyError, ValueError):
            logger.warning(
                __('invalid translation_progress_note_message: %r'),
                template,
                type='translationprogress',
                subtype='message',
            )
            text = _DEFAULT_MESSAGE.format(
                translated=translated, total=total, percent=percent
            )

        note = nodes.note()
        note += nodes.paragraph(text=text)

        for child in self.document:
            if isinstance(child, nodes.section):
                # Place the note right after the title of the document.
                child.insert(1, note)
                break
        else:
            self.document.insert(0, note)


def setup(app: Sphinx) -> ExtensionMetadata:
    app.add_transform(TranslationProgressNote)
    app.add_config_value(
        'translation_progress_note_message',
        _DEFAULT_MESSAGE,
        'env',
        types=frozenset({str}),
    )
    app.add_config_value(
        'translation_progress_ignored_documents',
        (),
        'env',
        types=frozenset({list, tuple}),
    )
    return {
        'version': sphinx.__display_version__,
        'parallel_read_safe': True,
        'parallel_write_safe': True,
    }
