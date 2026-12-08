class Base:
    def __init__(self, value):
        """Initialize with a value.

        :param value: The initial value.
        """


class Intermediate(Base):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)


class Mixin:
    pass


class Derived(Mixin, Intermediate):
    """A class with an inherited constructor and an empty mixin."""
