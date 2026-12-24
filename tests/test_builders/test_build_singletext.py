"""Test the build process with Single Text builder with the test root."""

from __future__ import annotations

from inspect import cleandoc
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from typing import Any

    from sphinx.testing.util import SphinxTestApp


def with_singletext_app(*args: Any, **kw: Any) -> pytest.MarkDecorator:
    return pytest.mark.sphinx(
        *args, buildername='singletext', testroot='build-singletext', **kw
    )


@with_singletext_app()
def test_secnums(app: SphinxTestApp) -> None:
    app.build(force_all=True)
    index = (app.outdir / 'index.txt').read_text(encoding='utf8')
    expect = cleandoc("""
        1. Section A
        ************


        2. Section B
        ************


        2.1. Sub Ba
        ===========


        2.2. Sub Bb
        ===========
    """)
    assert index.splitlines() == expect.splitlines()

    app.config.text_secnumber_suffix = ' '
    app.build(force_all=True)
    index = (app.outdir / 'index.txt').read_text(encoding='utf8')
    expect = cleandoc("""
        1 Section A
        ***********


        2 Section B
        ***********


        2.1 Sub Ba
        ==========


        2.2 Sub Bb
        ==========
    """)
    assert index.splitlines() == expect.splitlines()

    app.config.text_add_secnumbers = False
    app.build(force_all=True)
    index = (app.outdir / 'index.txt').read_text(encoding='utf8')
    expect = cleandoc("""
        Section A
        *********


        Section B
        *********


        Sub Ba
        ======


        Sub Bb
        ======
    """)
    assert index.splitlines() == expect.splitlines()
