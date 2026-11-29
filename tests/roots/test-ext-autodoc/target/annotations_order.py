from __future__ import annotations

TYPE_CHECKING = False
if TYPE_CHECKING:
    Fruits: tuple[str, ...]
    """Fruits a basket holds."""


class Basket:
    """A basket of fruits."""

    handles: int
    """Handles of the basket."""

    def __init__(self, *fruits: str) -> None:
        """Fill the basket."""
        self.fruits: tuple[str, ...] = fruits
