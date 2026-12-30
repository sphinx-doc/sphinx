"""Tests for sphinx.ext.apidoc._shared helpers."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import patch

from sphinx.ext.apidoc._shared import _remove_old_files

if TYPE_CHECKING:
    from pathlib import Path


def test_remove_old_files_skips_directories(tmp_path: Path) -> None:
    matching_dir = tmp_path / 'dir.rst'
    matching_dir.mkdir()
    old_file = tmp_path / 'old.rst'
    old_file.write_text('old', encoding='utf-8')
    kept_file = tmp_path / 'new.rst'
    kept_file.write_text('new', encoding='utf-8')
    nested_old = matching_dir / 'nested_old.rst'
    nested_old.write_text('nested', encoding='utf-8')

    with patch('sphinx.ext.apidoc._shared.LOGGER.warning') as mock_warn:
        _remove_old_files([kept_file], tmp_path, 'rst')

    assert not old_file.exists()
    assert not nested_old.exists()
    assert kept_file.exists()
    assert matching_dir.is_dir()
    mock_warn.assert_not_called()
