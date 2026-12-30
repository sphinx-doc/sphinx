"""Test sphinx.util._serialise."""

from __future__ import annotations

import json

from sphinx.util._serialise import stable_str


def test_stable_str_dict_with_tuple_keys() -> None:
    d1 = {('b', 1): 'two', ('a', 2): 'one'}
    d2 = {('a', 2): 'one', ('b', 1): 'two'}
    result1 = stable_str(d1)
    result2 = stable_str(d2)
    assert result1 == result2
    assert json.loads(result1) == {"['1', 'b']": 'two', "['2', 'a']": 'one'}


def test_stable_str_dict_with_mixed_key_types() -> None:
    d1 = {'a': 1, (1, 2): 2}
    d2 = {(1, 2): 2, 'a': 1}
    assert stable_str(d1) == stable_str(d2)
    assert json.loads(stable_str(d1)) == {"['1', '2']": '2', 'a': '1'}


def test_stable_str_dict_with_frozenset_keys() -> None:
    d1 = {frozenset({2, 1}): 'x'}
    d2 = {frozenset({1, 2}): 'x'}
    assert stable_str(d1) == stable_str(d2)
