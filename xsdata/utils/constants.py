from collections.abc import Sequence
from typing import Any

EMPTY_MAP: dict = {}
EMPTY_SEQUENCE: Sequence = []

DEFAULT_ATTR_NAME = "value"


def return_true(*_: Any) -> bool:
    """A dummy function that always returns true."""
    return True


def return_input(obj: Any) -> Any:
    """A dummy function that always returns input."""
    return obj
