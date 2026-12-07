class CallableData:
    """Callable data with a callback signature."""

    def __call__(self, value: int) -> int:
        return value


value = CallableData()
