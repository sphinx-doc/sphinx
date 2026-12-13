from enum import Enum, StrEnum


class TmpEnum(str, Enum):  # ruff: ignore[replace-str-enum]
    """A string enum with a str mixin."""

    FOO = 'foo'
    """The foo value."""

    BAR = 'bar'
    """The bar value."""


class TmpStrEnum(StrEnum):
    """A StrEnum."""

    FOO = 'foo'
    """The foo value."""

    BAR = 'bar'
    """The bar value."""
