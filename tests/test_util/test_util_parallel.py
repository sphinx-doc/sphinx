"""Tests for parallel building utilities."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from sphinx.errors import SphinxParallelError
from sphinx.util import parallel
from sphinx.util.parallel import ParallelTasks

if TYPE_CHECKING:
    from typing import Any


def test_add_task_reraises_worker_error(monkeypatch: pytest.MonkeyPatch) -> None:
    terminated = False

    class DummyProcess:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

    class DummyContext:
        def Process(self, *args: Any, **kwargs: Any) -> DummyProcess:
            return DummyProcess()

    def dummy_pipe(duplex: bool = True) -> tuple[object, object]:
        return object(), object()

    def dummy_get_context(method: str) -> DummyContext:
        return DummyContext()

    monkeypatch.setattr(
        parallel,
        'multiprocessing',
        SimpleNamespace(Pipe=dummy_pipe, get_context=dummy_get_context),
    )
    tasks = ParallelTasks(1)

    def fail_join() -> bool:
        message = 'worker failed'
        worker_traceback = 'worker traceback'
        raise SphinxParallelError(message, worker_traceback)

    def terminate() -> None:
        nonlocal terminated
        terminated = True

    monkeypatch.setattr(tasks, '_join_one', fail_join)
    monkeypatch.setattr(tasks, 'terminate', terminate)

    with pytest.raises(SphinxParallelError, match='worker failed'):
        tasks.add_task(lambda: None)

    assert terminated
