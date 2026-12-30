"""Test the autodoc type_comments helpers."""

from __future__ import annotations

import ast
from unittest.mock import patch

from sphinx.ext.autodoc._dynamic._type_comments import get_type_comment


def test_get_type_comment_tab_indented() -> None:
    tab_source = (
        '\tdef foo(self, x):\n'
        '\t\t# type: (int) -> str\n'
        '\t\treturn str(x)\n'
    )
    with patch(
        'sphinx.ext.autodoc._dynamic._type_comments.getsource',
        return_value=tab_source,
    ):
        sig = get_type_comment(object(), bound_method=True)

    assert sig is not None
    assert list(sig.parameters) == ['x']
    assert isinstance(sig.parameters['x'].annotation, ast.Name)
    assert sig.parameters['x'].annotation.id == 'int'
    assert sig.return_annotation == 'str'


def test_get_type_comment_space_indented() -> None:
    space_source = (
        '    def foo(self, x):\n'
        '        # type: (int) -> str\n'
        '        return str(x)\n'
    )
    with patch(
        'sphinx.ext.autodoc._dynamic._type_comments.getsource',
        return_value=space_source,
    ):
        sig = get_type_comment(object(), bound_method=True)

    assert sig is not None
    assert list(sig.parameters) == ['x']
    assert isinstance(sig.parameters['x'].annotation, ast.Name)
    assert sig.parameters['x'].annotation.id == 'int'
    assert sig.return_annotation == 'str'


def test_get_type_comment_top_level() -> None:
    top_source = (
        'def bar(x):\n'
        '    # type: (int) -> str\n'
        '    return str(x)\n'
    )
    with patch(
        'sphinx.ext.autodoc._dynamic._type_comments.getsource',
        return_value=top_source,
    ):
        sig = get_type_comment(object(), bound_method=False)

    assert sig is not None
    assert list(sig.parameters) == ['x']
    assert isinstance(sig.parameters['x'].annotation, ast.Name)
    assert sig.parameters['x'].annotation.id == 'int'
    assert sig.return_annotation == 'str'
