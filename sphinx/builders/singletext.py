"""Single plain-text Sphinx builder."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sphinx.builders.single import SingleBuilderMixin
from sphinx.builders.text import TextBuilder
from sphinx.locale import __

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.util.typing import ExtensionMetadata


class SingleTextBuilder(SingleBuilderMixin, TextBuilder):
    """Builds the whole document tree as a single text document."""

    name = 'singletext'
    epilog = __('The document is in %(outdir)s.')

    def get_outdated_docs(self) -> str:  # type: ignore[override]
        return 'all documents'


def setup(app: Sphinx) -> ExtensionMetadata:
    app.setup_extension('sphinx.builders.text')

    app.add_builder(SingleTextBuilder)

    return {
        'version': 'builtin',
        'parallel_read_safe': True,
        'parallel_write_safe': True,
    }
