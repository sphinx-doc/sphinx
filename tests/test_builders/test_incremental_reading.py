"""Test the Builder class."""

from __future__ import annotations

import os
import sys
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from sphinx.testing.util import SphinxTestApp


@pytest.mark.sphinx(
    'dummy',
    testroot='root',
    srcdir='test_builder',
    freshenv=True,
)
def test_incremental_reading(app: SphinxTestApp) -> None:
    # first reading
    updated = app.builder.read()
    assert set(updated) == app.env.found_docs == set(app.env.all_docs)
    assert updated == sorted(updated)  # sorted by alphanumeric

    # test if exclude_patterns works ok
    assert 'subdir/excluded' not in app.env.found_docs

    # before second reading, add, modify and remove source files
    (app.srcdir / 'new.txt').write_text('New file\n========\n', encoding='utf8')
    app.env.all_docs['index'] = 0  # mark as modified
    (app.srcdir / 'autodoc.txt').unlink()

    # second reading
    updated = app.builder.read()

    assert set(updated) == {'index', 'new'}
    assert 'autodoc' not in app.env.all_docs
    assert 'autodoc' not in app.env.found_docs


@pytest.mark.sphinx(
    'dummy',
    testroot='warnings',
    freshenv=True,
)
def test_incremental_reading_for_missing_files(app: SphinxTestApp) -> None:
    # first reading
    updated = app.builder.read()
    assert set(updated) == app.env.found_docs == set(app.env.all_docs)

    # second reading
    updated = app.builder.read()

    # "index" is listed up to updated because it contains references
    # to nonexisting downloadable or image files
    assert set(updated) == {'index'}

    sys.modules.pop('autodoc_fodder', None)


def test_incremental_reading_symlink_retarget(
    tmp_path: Path, make_app: Callable[..., SphinxTestApp]
) -> None:
    # Retargeting a symlinked include to an older file is a change (#14944).
    srcdir = tmp_path / 'src'
    extdir = tmp_path / 'ext'
    srcdir.mkdir()
    extdir.mkdir()
    (srcdir / 'conf.py').write_text(
        "project = 'Demo'\nexclude_patterns = ['link.txt']\n", encoding='utf-8'
    )
    (srcdir / 'index.rst').write_text(
        'Title\n=====\n\n.. include:: link.txt\n', encoding='utf-8'
    )
    target_a = extdir / 'a.txt'
    target_b = extdir / 'b.txt'
    target_a.write_text('TOKEN_A\n', encoding='utf-8')
    target_b.write_text('TOKEN_B\n', encoding='utf-8')
    # Both targets predate the first build, as in the reported bug.
    old = 1_000_000_000_000_000_000
    os.utime(target_a, ns=(old, old))
    os.utime(target_b, ns=(old, old))
    link = srcdir / 'link.txt'
    try:
        link.symlink_to(target_a)
    except (NotImplementedError, OSError):
        pytest.skip('symlinks not supported')

    app = make_app('dummy', srcdir=srcdir)
    assert app.builder.read() == ['index']

    link.unlink()
    link.symlink_to(target_b)
    # Ensure the link itself is newer than the recorded document time,
    # without relying on wall-clock resolution.
    newer_ns = (app.env.all_docs['index'] + 1_000_000) * 1_000
    try:
        os.utime(link, ns=(newer_ns, newer_ns), follow_symlinks=False)
    except (NotImplementedError, OSError):
        pytest.skip('cannot set symlink mtime')

    assert app.builder.read() == ['index']
