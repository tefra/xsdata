from collections import defaultdict
from collections.abc import Callable, Generator, Iterable, Iterator, Sequence
from typing import (
    Any,
    TypeVar,
)

T = TypeVar("T")

# Exact builtin types that can never be generators, checked before the abc lookup.
SCALAR_TYPES = frozenset((str, int, float, bool, dict, type(None)))


def is_array(value: Any) -> bool:
    """Return whether the value is a list style type."""
    if type(value) in SCALAR_TYPES:
        return False

    if isinstance(value, tuple):
        return not hasattr(value, "_fields")

    return isinstance(value, (list, set, frozenset, Generator))


def unique_sequence(items: Iterable[T], key: str | None = None) -> list[T]:
    """Return a new unique list, preserving the original order.

    Args:
        items: The iterable to filter
        key: An optional callable to generate the unique keys

    Returns:
        A new unique list.
    """
    seen = set()

    def is_new(val: Any) -> bool:
        if key:
            val = getattr(val, key)

        if val in seen:
            return False

        seen.add(val)
        return True

    return [item for item in items if is_new(item)]


def remove(items: Iterable[T], predicate: Callable) -> list[T]:
    """Return a new list without the items that match the predicate."""
    return [x for x in items if not predicate(x)]


def group_by(items: Iterable[T], key: Callable) -> dict[Any, list[T]]:
    """Group the items of an iterable object by the result of the callable."""
    result = defaultdict(list)
    for item in items:
        result[key(item)].append(item)
    return result


def apply(items: Iterable, func: Callable) -> None:
    """Apply the given function to each item of the iterable object."""
    for item in items:
        func(item)


def find(items: Sequence, value: Any) -> int:
    """Return the index of the value in the given sequence.

    Args:
        items: The sequence to search in
        value: The value to search for

    Returns:
        The index in the sequence or -1 if the value is not found.
    """
    try:
        return items.index(value)
    except ValueError:
        return -1


def first(items: Iterator[T]) -> T | None:
    """Return the first item of the iterator."""
    return next(items, None)


def prepend(target: list, *args: Any) -> None:
    """Prepend items to the target list."""
    target[:0] = args


def connected_components(lists: list[list[Any]]) -> Iterator[list[Any]]:
    """Merge lists of lists that share common elements."""
    neighbors = defaultdict(set)
    for each in lists:
        for item in each:
            neighbors[item].update(each)

    def component(node: Any, neigh: dict[Any, set], see: set[Any]) -> Iterator[Any]:
        nodes = {node}
        while nodes:
            next_node = nodes.pop()
            see.add(next_node)
            nodes |= neigh[next_node] - see
            yield next_node

    seen: set[Any] = set()
    for item in neighbors:
        if item not in seen:
            yield sorted(component(item, neighbors, seen))


def find_connected_component(groups: list[list[Any]], value: Any) -> int:
    """Find the list index that contains the given value."""
    for index, group in enumerate(groups):
        if value in group:
            return index

    return -1
