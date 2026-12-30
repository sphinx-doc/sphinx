"""Tests for sphinx.util.tags."""

from __future__ import annotations

from sphinx.util.tags import Tags


def test_eval_condition_invalidates_cache_on_add_and_remove() -> None:
    tags = Tags(['a'])

    assert tags.eval_condition('a') is True
    assert tags.eval_condition('b') is False
    assert tags.eval_condition('a and b') is False

    tags.add('b')
    assert tags.eval_condition('b') is True
    assert tags.eval_condition('a and b') is True

    tags.remove('a')
    assert tags.eval_condition('a') is False
    assert tags.eval_condition('a and b') is False


def test_eval_condition_keeps_cache_on_noop_add_and_remove() -> None:
    tags = Tags(['a'])
    assert tags.eval_condition('a and not b') is True

    tags.add('a')
    tags.remove('b')
    assert 'a and not b' in tags._condition_cache
