class Base:
    #: docstring
    inheritedattr = None

    def inheritedmeth(self):
        """Inherited function."""

    @classmethod
    def inheritedclassmeth(cls):
        """Inherited class method."""

    @staticmethod
    def inheritedstaticmeth(cls):  # ruff: ignore[bad-staticmethod-argument]
        """Inherited static method."""


class AnotherBase:
    #: docstring
    def another_inheritedmeth(self):
        """Another inherited function."""


class Derived(Base, AnotherBase):
    def inheritedmeth(self):
        # no docstring here
        pass


class MyList(list):  # ruff: ignore[subclass-builtin]
    def meth(self):
        """docstring"""


class SourceOrderBase:
    def zebra(self):
        """Defined first in the source."""

    def alpha(self):
        """Defined second in the source."""


class SourceOrderDerived(SourceOrderBase):
    pass
