"""Display a notice on partially translated documents."""

from __future__ import annotations

from typing import TYPE_CHECKING

from docutils import nodes

from sphinx.locale import __

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.util.typing import ExtensionMetadata


def add_translation_notice(app: Sphinx, doctree: nodes.document, docname: str) -> None:
    """Insert a notice when a document has untranslated elements."""
    progress = doctree.get('translation_progress')
    if not progress or not progress['total']:
        return
    if progress['translated'] >= progress['total']:
        return

    percent = 100 * progress['translated'] / progress['total']
    message = __('This translation is %(percent).0f%% complete.') % {'percent': percent}
    notice = nodes.note('', nodes.paragraph('', message))
    # Keep the document title as the first child of its section.
    parent: nodes.Element = doctree
    if len(doctree) and isinstance(doctree[0], nodes.section):
        parent = doctree[0]
    index = 1 if len(parent) and isinstance(parent[0], nodes.title) else 0
    parent.insert(index, notice)


def setup(app: Sphinx) -> ExtensionMetadata:
    app.connect('doctree-resolved', add_translation_notice)
    return {'version': '1', 'parallel_read_safe': True, 'parallel_write_safe': True}
