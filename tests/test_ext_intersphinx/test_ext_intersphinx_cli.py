"""Tests for the intersphinx CLI helper."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sphinx.ext.intersphinx._cli import inspect_main

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Any, NoReturn

    import pytest


def test_inspect_main_value_error_with_percent(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Single-arg ValueError containing '%' must not crash with TypeError."""
    inv_file = tmp_path / 'objects.inv'
    inv_file.write_bytes(b'# Sphinx inventory version %s\n')

    assert inspect_main([str(inv_file)]) == 1
    captured = capsys.readouterr()
    assert '%s' in captured.err


def test_inspect_main_empty_value_error(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Empty ValueError() must not crash with IndexError."""

    def raise_empty(*args: Any, **kwargs: Any) -> NoReturn:
        raise ValueError

    monkeypatch.setattr('sphinx.ext.intersphinx._cli._load_inventory', raise_empty)
    monkeypatch.setattr(
        'sphinx.ext.intersphinx._cli._fetch_inventory_data',
        lambda *args, **kwargs: (b'', ''),
    )

    assert inspect_main(['objects.inv']) == 1
    captured = capsys.readouterr()
    assert captured.out == ''


def test_inspect_main_formatted_value_error(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Multi-arg printf-style ValueError keeps formatted stderr output."""

    def raise_formatted(*args: Any, **kwargs: Any) -> NoReturn:
        msg = 'intersphinx inventory %r not fetchable due to %s'
        url = 'https://example.com/objects.inv'
        reason = 'boom'
        err = ValueError(msg, url, reason)
        raise err

    monkeypatch.setattr(
        'sphinx.ext.intersphinx._cli._fetch_inventory_data', raise_formatted
    )

    assert inspect_main(['https://example.com/objects.inv']) == 1
    captured = capsys.readouterr()
    assert (
        "intersphinx inventory 'https://example.com/objects.inv' "
        'not fetchable due to boom'
    ) in captured.err
