"""Tests for sphinx.builders.latex.theming."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from sphinx.builders.latex.theming import UserTheme
from sphinx.errors import ThemeError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    'data',
    [
        b'docclass = report\n',
        b'[theme]\ndocclass = a\ndocclass = b\n',
        b'[theme]\ndocclass = \xff\xfe\n',
    ],
)
def test_user_theme_malformed_or_undecodable_config(
    tmp_path: Path, data: bytes
) -> None:
    conf = tmp_path / 'theme.conf'
    conf.write_bytes(data)

    with pytest.raises(ThemeError, match='failed to read theme config'):
        UserTheme('bad', conf)


def test_user_theme_valid_config(tmp_path: Path) -> None:
    conf = tmp_path / 'theme.conf'
    conf.write_text(
        '[theme]\ndocclass = book\nwrapperclass = mytheme\npapersize = a4paper\n',
        encoding='utf-8',
    )

    theme = UserTheme('mytheme', conf)
    assert theme.docclass == 'book'
    assert theme.wrapperclass == 'mytheme'
    assert theme.papersize == 'a4paper'
