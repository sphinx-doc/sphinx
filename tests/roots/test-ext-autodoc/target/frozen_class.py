class FrozenMeta(type):
    def __setattr__(cls, name, value):
        raise RuntimeError


class Frozen(metaclass=FrozenMeta):
    value: int = 1


class Regular:
    value = 2  # type: int  # ruff: ignore[legacy-type-comment]
