from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Bare:
    name: str
    count: int


class Documented:
    """Documented(name)

    Docstring.
    """

    def __init__(self, name: str) -> None:
        pass
