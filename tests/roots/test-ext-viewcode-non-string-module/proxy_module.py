class Proxy:
    """Return a callable for any attribute, like ``lxml.builder.ElementMaker``."""

    def __getattribute__(self, name):
        return lambda: name


def func():
    """A function."""


#: A proxy object.
proxy = Proxy()
