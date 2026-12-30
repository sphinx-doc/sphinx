"""Tests for sphinx.util.png."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sphinx.util.png import IEND_CHUNK, read_png_depth, write_png_depth

if TYPE_CHECKING:
    from pathlib import Path


def test_read_png_depth_short_files(tmp_path: Path) -> None:
    for name, content in (
        ('empty.png', b''),
        ('header_only.png', b'\x89PNG\r\n\x1a\n'),
        ('just_under.png', b'x' * 33),
    ):
        path = tmp_path / name
        path.write_bytes(content)
        assert read_png_depth(path) is None


def test_write_and_read_png_depth(tmp_path: Path) -> None:
    path = tmp_path / 'sample.png'
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + IEND_CHUNK)
    assert read_png_depth(path) is None
    write_png_depth(path, 7)
    assert read_png_depth(path) == 7
