"""Tests for sphinx.util.index_entries."""

from __future__ import annotations

import pytest

from sphinx.util.index_entries import split_index_msg


def test_split_index_msg_seealso_error_reports_entry_type() -> None:
    with pytest.raises(ValueError, match=r"invalid seealso index entry 'onlyone'"):
        split_index_msg('seealso', 'onlyone')


def test_split_index_msg_see_error_reports_entry_type() -> None:
    with pytest.raises(ValueError, match=r"invalid see index entry 'onlyone'"):
        split_index_msg('see', 'onlyone')


def test_split_index_msg_valid_entries() -> None:
    assert split_index_msg('single', 'foo') == ['foo']
    assert split_index_msg('single', 'foo; bar') == ['foo', 'bar']
    assert split_index_msg('pair', 'foo; bar') == ['foo', 'bar']
    assert split_index_msg('triple', 'foo; bar; baz') == ['foo', 'bar', 'baz']
    assert split_index_msg('see', 'foo; bar') == ['foo', 'bar']
    assert split_index_msg('seealso', 'foo; bar') == ['foo', 'bar']
