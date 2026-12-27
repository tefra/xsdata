from random import Random

generator = Random()


def unique_id() -> int:
    """Return a random number, that's also unique among the cached classes.

    The `id()` of an object can be reused after it's garbage collected,
    and a counter starts over when the classes are loaded from the cache.
    It has its own generator, `random.seed()` would repeat the numbers.
    """
    return generator.getrandbits(128)
