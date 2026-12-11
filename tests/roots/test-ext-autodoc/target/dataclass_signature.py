from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Point:
    x: int
    y: int = 0


@dataclass
class Documented:
    """A documented dataclass."""

    x: int
    y: int = 0
