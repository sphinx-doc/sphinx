"""Target for the #14131 regression test.

The special members of ``ClassWithSpecialMembers`` have no docstring of
their own; ``__eq__`` and ``__str__`` only inherit the generic docstrings
of ``object`` (e.g. "Return self==value."), while ``__and__`` has no
inherited docstring at all.
"""


class ClassWithSpecialMembers:  # ruff: ignore[eq-without-hash]
    """Class with special members."""

    def __call__(self):
        """Call the instance."""

    def __eq__(self, other):
        # No docstring; only ``object.__eq__``'s generic docstring exists.
        return isinstance(other, ClassWithSpecialMembers)

    def __str__(self):
        # No docstring; only ``object.__str__``'s generic docstring exists.
        return 'ClassWithSpecialMembers'

    def __and__(self, other):
        # No docstring, and ``object`` defines no ``__and__``.
        return NotImplemented


class BaseWithDocumentedSpecial:  # ruff: ignore[eq-without-hash]
    """Base class with documented special members."""

    def __eq__(self, other):
        """Compare by value."""
        return True


class ChildWithInheritedSpecialDoc(BaseWithDocumentedSpecial):  # ruff: ignore[eq-without-hash]
    """Child class inheriting a documented special member."""

    def __eq__(self, other):
        # No docstring; inherits "Compare by value." from the base class.
        return True
