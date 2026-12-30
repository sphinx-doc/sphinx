from __future__ import annotations

from abc import abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from target.bug15048_range import Range


class AbstractArray:
    @property
    @abstractmethod
    def range(self) -> Range:
        """Range of the indexes."""
