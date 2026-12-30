"""Tests for sphinx.util._importer."""

from __future__ import annotations

import pytest

from sphinx.errors import ExtensionError
from sphinx.util._importer import import_object


@pytest.mark.parametrize('name', ['', '.foo'])
def test_import_object_empty_module_name_raises_extension_error(name: str) -> None:
    with pytest.raises(ExtensionError, match=r'Could not import'):
        import_object(name, source='test')
