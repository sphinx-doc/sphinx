"""Single mixin builder to support single document building."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sphinx._cli.util.colour import darkgreen
from sphinx.builders import Builder
from sphinx.locale import __
from sphinx.util import logging
from sphinx.util.display import progress_message
from sphinx.util.nodes import inline_all_toctrees

if TYPE_CHECKING:
    from collections.abc import Set

    from docutils import nodes


logger = logging.getLogger(__name__)


class SingleBuilderMixin(Builder):
    """Mixin to support building a whole document tree as a single document.

    There can be reference conflicts when attempting to assemble a single
    document. This mixin provides support for assembling references across all
    documents for translators to use. Content is stored in the form
    ``<docname>/<id>``. Translators using this mixin must support the
    ``addnodes.start_of_file`` node to help track the active document being
    processed. The active document, along with an identifier, can then be used
    to acquire the reference value.
    """

    # avoid copying sources into output resulting in a single document
    copysource = False

    def assemble_doctree(self) -> nodes.document:
        """Assemble a single doctree."""
        root = self.config.root_doc
        tree = self.env.get_doctree(root)
        logger.info(darkgreen(root))
        tree = inline_all_toctrees(self, set(), root, tree, darkgreen, [root])
        tree['docname'] = root
        self.env.resolve_references(tree, root, self)
        return tree

    def assemble_toc_secnumbers(
        self,
    ) -> dict[str, dict[str, tuple[int, ...]]]:
        """Assemble TOC section numbers for a single document.

        This call will resolve all section numbers on the root document.
        Sphinx can have refid conflicts when building for a single document.
        To avoid conflicts, section numbers will be aliased with
        ``<docname>/<id>``. Translators supporting single document builds
        can use the assembled numbers when preparing sections.

        See ``HTML5Translator#get_secnumber()`` for an example.
        """
        new_secnumbers: dict[str, tuple[int, ...]] = {}

        for docname, secnums in self.env.toc_secnumbers.items():
            for id, secnum in secnums.items():
                alias = f'{docname}/{id}'
                new_secnumbers[alias] = secnum

        return {self.config.root_doc: new_secnumbers}

    def assemble_toc_fignumbers(
        self,
    ) -> dict[str, dict[str, dict[str, tuple[int, ...]]]]:
        """Assemble TOC figure numbers for a single document.

        This call will resolve all figure numbers on the root document.
        Sphinx can have refid conflicts when building for a single document.
        To avoid conflicts, figure numbers will be aliased with
        ``<docname>/<id>``. Translators supporting single document builds
        can use the assembled numbers when preparing figures.

        See ``HTML5Translator#add_fignumber()`` for an example.
        """
        new_fignumbers: dict[str, dict[str, tuple[int, ...]]] = {}

        for docname, fignumlist in self.env.toc_fignumbers.items():
            for figtype, fignums in fignumlist.items():
                alias = f'{docname}/{figtype}'
                new_fignumbers.setdefault(alias, {})
                for id, fignum in fignums.items():
                    new_fignumbers[alias][id] = fignum

        return {self.config.root_doc: new_fignumbers}

    def write_documents(self, _docnames: Set[str]) -> None:
        self.prepare_writing(self.env.all_docs.keys())

        with progress_message(__('assembling single document'), nonl=False):
            doctree = self.assemble_doctree()
            self.env.toc_secnumbers = self.assemble_toc_secnumbers()
            self.env.toc_fignumbers = self.assemble_toc_fignumbers()

        with progress_message(__('writing')):
            self.write_doc_serialized(self.config.root_doc, doctree)
            self.write_doc(self.config.root_doc, doctree)
