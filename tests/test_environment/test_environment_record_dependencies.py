"""Tests for ``record_dependencies``."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

import pytest

from sphinx.util._pathlib import _StrPath

if TYPE_CHECKING:
    from sphinx.testing.util import SphinxTestApp


@pytest.mark.sphinx('html', testroot='environment-record-dependencies')
def test_record_dependencies_cleared(app: SphinxTestApp) -> None:
    app.builder.read()
    assert 'index' not in app.env.dependencies
    assert app.env.dependencies['api'] == {_StrPath('example_module.py')}


@pytest.mark.sphinx('html', testroot='environment-record-dependencies')
@pytest.mark.parametrize('absolute', [False, True])
def test_modified_dependency_is_outdated(app: SphinxTestApp, absolute: bool) -> None:
    app.build()
    env = app.env
    module = app.srcdir / 'example_module.py'
    dependency = module if absolute else _StrPath('example_module.py')
    env.dependencies['api'] = {dependency}

    _, changed, _ = env.get_outdated_files(config_changed=False)
    assert 'api' not in changed

    # one second after the document was read
    mtime = env.all_docs['api'] * 1_000 + 1_000_000_000
    os.utime(module, ns=(mtime, mtime))
    _, changed, _ = env.get_outdated_files(config_changed=False)
    assert changed == {'api'}
