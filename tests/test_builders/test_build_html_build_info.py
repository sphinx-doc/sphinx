"""Tests for sphinx.builders.html._build_info."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from sphinx.builders.html._build_info import BuildInfo

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ('content', 'expected_match'),
    [
        ('', 'unknown version'),
        ('invalid header\n', 'unknown version'),
        ('# Sphinx build info version 1\n', 'missing config entry'),
        ('# Sphinx build info version 1\n# comment\n', 'missing config entry'),
        (
            '# Sphinx build info version 1\n# comment\nnot config\ntags: xyz\n',
            'missing config entry',
        ),
        (
            '# Sphinx build info version 1\n# comment\nconfig: abc\n',
            'missing tags entry',
        ),
        (
            '# Sphinx build info version 1\n# comment\nconfig: abc\nnot tags\n',
            'missing tags entry',
        ),
    ],
)
def test_build_info_load_broken_or_truncated(
    tmp_path: Path, content: str, expected_match: str
) -> None:
    build_info_path = tmp_path / '.buildinfo'
    build_info_path.write_text(content, encoding='utf-8')

    with pytest.raises(ValueError, match=expected_match):
        BuildInfo.load(build_info_path)


def test_build_info_dump_and_load_round_trip(tmp_path: Path) -> None:
    build_info_path = tmp_path / '.buildinfo'
    original = BuildInfo()
    original.config_hash = 'abc123'
    original.tags_hash = 'def456'

    original.dump(build_info_path)
    loaded = BuildInfo.load(build_info_path)

    assert loaded == original
