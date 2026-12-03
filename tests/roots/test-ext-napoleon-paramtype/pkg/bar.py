class Bar:
    """The bar."""

    def list(self) -> None:
        """A list method."""

    @staticmethod
    def int() -> float:
        """An int method."""
        return 1.0


def google_iterator():
    """Yield a documented generic type.

    Yields:
        typing.Iterator[int]: integers
    """
    yield 1


def numpy_iterator():
    """Yield a documented generic type with an alias and an inner subscript.

    Yields
    ------
    Iterator[tuple[int, str]] | None
        items
    """
    yield (1, 'one')
