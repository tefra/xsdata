from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional, Union

from tests.fixtures.python.typemapping.house import House

if TYPE_CHECKING:
    from tests.fixtures.python.typemapping.city import City


@dataclass
class Villa(House):
    city: Optional["City"] = None


@dataclass
class Estate:
    home: Union["House", "City", None] = None
    wildcard: list[object] = field(default_factory=list, metadata={"type": "Wildcard"})
    compound: list[object] = field(
        default_factory=list,
        metadata={
            "type": "Elements",
            "choices": (
                {"name": "id", "type": int},
                {"wildcard": True, "type": object, "namespace": "##any"},
            ),
        },
    )
