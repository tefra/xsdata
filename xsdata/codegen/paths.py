"""The places of the attrs in the content of a class.

A place is the way from the outermost container to an element. Every step is
(name, id, min occurs, max occurs) and the last one is the element itself.
An attr has many places when the same element appears more than once.
"""

import math
from itertools import takewhile

GROUP = "g"
SEQUENCE = "s"
CHOICE = "c"
ELEMENT = "e"

Step = tuple[str, int, int, int]
Place = tuple[Step, ...]


def repetitions(steps: Place) -> int:
    """Return how many times the last step can repeat, along with its parents."""
    return math.prod([step[3] for step in steps])


def steps_until(place: Place, container: int | None) -> Place:
    """Return the steps up to a container, or none if it's not there."""
    for position, step in enumerate(place, start=1):
        if step[1] == container and step[0] != ELEMENT:
            return place[:position]

    return ()


def steps_below(place: Place, container: int | None) -> Place:
    """Return the steps below a container, or the whole place if it's not there."""
    return place[len(steps_until(place, container)) :]


def is_exclusive(first: Place, second: Place) -> bool:
    """Return whether two places are in different branches of a choice."""
    pairs = zip(first[:-1], second[:-1], strict=False)
    shared = [a for a, _b in takewhile(lambda pair: pair[0] == pair[1], pairs)]
    return first[:-1] != second[:-1] and bool(shared) and shared[-1][0] == CHOICE


def occurrences(content: list[Place], selected: list[Place]) -> tuple[int, int]:
    """Count how many of the selected elements the content can have.

    Args:
        content: All the places of a class
        selected: The places to count

    Returns:
        The min and max occurrences.
    """
    if len(selected) > 1:
        return _count(content, selected, 0, SEQUENCE)

    (place,) = selected
    low = math.prod([step[2] for step in place])
    if low and _has_alternative(content, place):
        low = 0

    return low, repetitions(place)


def _has_alternative(content: list[Place], place: Place) -> bool:
    """Return whether a choice of the place has more options."""
    return any(
        other[: depth + 1] == place[: depth + 1]
        and other[depth + 1] != place[depth + 1]
        and repetitions(other) > 0
        for depth, step in enumerate(place)
        if step[0] == CHOICE
        for other in content
    )


def _count(
    places: list[Place], selected: list[Place], depth: int, container: str
) -> tuple[int, int]:
    children: dict[Step, list[Place]] = {}
    for place in places:
        children.setdefault(place[depth], []).append(place)

    ranges = []
    for step, inner in children.items():
        name, _index, mi, ma = step
        if ma == 0:
            continue
        matches = [place for place in selected if place[depth] == step]
        if not matches or name == ELEMENT:
            low = high = int(bool(matches))
        else:
            low, high = _count(inner, matches, depth + 1, name)
        ranges.append((low * mi, high * ma))

    if not ranges:
        return 0, 0

    lows, highs = zip(*ranges, strict=True)
    if container == CHOICE:
        return min(lows), max(highs)

    return sum(lows), sum(highs)
