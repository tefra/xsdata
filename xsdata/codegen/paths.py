"""The places of the attrs in the content of a class.

A place is the way from the outermost container to an element. Every step is
(name, id, min occurs, max occurs) and the last one is the element itself.
An attr has many places when the same element appears more than once.
"""

import math
from itertools import product, takewhile

GROUP = "g"
SEQUENCE = "s"
CHOICE = "c"
ELEMENT = "e"
OPEN = "o"
ALTERNATIVE = "t"

Step = tuple[str, int, int, int]
Place = tuple[Step, ...]
Tree = dict[Step, "Tree"]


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


def is_open(places: list[Place]) -> bool:
    """Return whether an attr is open content, that goes between all the others."""
    return any(step[0] == OPEN for place in places for step in place)


def alternative_of(places: list[Place]) -> int | None:
    """Return the id of the alternative type an attr belongs to, if any."""
    return next((x[0][1] for x in places if x[0][0] == ALTERNATIVE), None)


def is_exclusive(first: Place, second: Place) -> bool:
    """Return whether two places are in different branches of a choice."""
    shared = _shared_steps(first[:-1], second[:-1])
    return first[:-1] != second[:-1] and _is_choice(first, second, len(shared))


def is_before(first: Place, second: Place) -> bool:
    """Return whether an element comes first, when both can occur together."""
    shared = _shared_steps(first, second)
    return (
        bool(shared)
        and not _is_choice(first, second, len(shared))
        and _position(first) < _position(second)
    )


def is_mixed(first: list[Place], second: list[Place]) -> bool:
    """Return whether two elements can come both before and after each other.

    The elements of an even sequence, like (a,b)*, always take turns.
    Open content goes anywhere between the others.
    """
    if first and second and is_open([*first, *second]):
        return True

    is_single = len(first) == len(second) == 1
    orders = set()
    for a, b in product(first, second):
        shared = _shared_steps(a, b)
        own = (*a[len(shared) :], *b[len(shared) :])
        if repetitions(shared) > 1 and not (
            is_single
            and shared[-1][0] != CHOICE
            and all(step[2] == step[3] == 1 for step in own)
        ):
            return True

        orders.add(is_before(a, b) - is_before(b, a))

    return {1, -1} <= orders


def _is_choice(first: Place, second: Place, shared: int) -> bool:
    """Return whether two places split in a choice or in alternative types."""
    split = [step[0] for x in (first, second) for step in x[shared : shared + 1]]
    return split == [ALTERNATIVE] * 2 or (shared > 0 and first[shared - 1][0] == CHOICE)


def _shared_steps(first: Place, second: Place) -> Place:
    pairs = zip(first, second, strict=False)
    return tuple(a for a, _b in takewhile(lambda pair: pair[0] == pair[1], pairs))


def _position(place: Place) -> int:
    """Return the position of an element, or of the one it substitutes."""
    return next((-1 - step[1] for step in place if step[1] < 0), place[-1][1])


def build_tree(places: list[Place]) -> Tree:
    """Merge the places of a class into a tree, without the prohibited ones."""
    tree: Tree = {}
    for place in places:
        if repetitions(place) == 0:
            continue

        node = tree
        for step in place:
            node = node.setdefault(step, {})

    return tree


def occurrences(tree: Tree, selected: list[Place]) -> tuple[int, int]:
    """Count how many of the selected elements the content can have.

    Args:
        tree: The tree with all the places of a class
        selected: The places to count

    Returns:
        The min and max occurrences.
    """
    if len(selected) > 1:
        return _count(tree, selected, 0, SEQUENCE)

    (place,) = selected
    low = math.prod([step[2] for step in place])
    if low and _has_alternative(tree, place):
        low = 0

    return low, repetitions(place)


def _has_alternative(tree: Tree, place: Place) -> bool:
    """Return whether a choice of the place has more options."""
    for step in place:
        tree = tree[step]
        if step[0] == CHOICE and len(tree) > 1:
            return True

    return False


def _count(
    tree: Tree, selected: list[Place], depth: int, container: str
) -> tuple[int, int]:
    matches: dict[Step, list[Place]] = {}
    for place in selected:
        matches.setdefault(place[depth], []).append(place)

    ranges = []
    for step, inner in tree.items():
        name, _index, mi, ma = step
        if step not in matches or name == ELEMENT:
            low = high = int(step in matches)
        else:
            low, high = _count(inner, matches[step], depth + 1, name)
        ranges.append((low * mi, high * ma))

    if not ranges:
        return 0, 0

    lows, highs = zip(*ranges, strict=True)
    if container == CHOICE or all(step[0] == ALTERNATIVE for step in tree):
        return min(lows), max(highs)

    return sum(lows), sum(highs)
