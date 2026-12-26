from uuid import uuid4


def unique_id() -> int:
    """Return a random number, that's also unique among the cached classes.

    The `id()` of an object can be reused after it's garbage collected,
    and a counter starts over when the classes are loaded from the cache.
    """
    return uuid4().int
