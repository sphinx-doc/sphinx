"""Tests for sphinx.ext.linkcode."""

from __future__ import annotations

import types

import pytest

from sphinx.ext.linkcode import LinkcodeError, doctree_read


def test_doctree_read_missing_linkcode_resolve_raises_linkcode_error():
    app = types.SimpleNamespace(
        env=types.SimpleNamespace(config=types.SimpleNamespace()),
        builder=types.SimpleNamespace(),
    )
    doctree = types.SimpleNamespace(findall=lambda _cls: [])

    with pytest.raises(LinkcodeError, match='linkcode_resolve'):
        doctree_read(app, doctree)


def test_doctree_read_non_callable_linkcode_resolve_raises_linkcode_error():
    app = types.SimpleNamespace(
        env=types.SimpleNamespace(config=types.SimpleNamespace(linkcode_resolve=None)),
        builder=types.SimpleNamespace(),
    )
    doctree = types.SimpleNamespace(findall=lambda _cls: [])

    with pytest.raises(LinkcodeError, match='linkcode_resolve'):
        doctree_read(app, doctree)
