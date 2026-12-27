from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

from tests.fixtures.typemapping.house import House

if TYPE_CHECKING:
    from tests.fixtures.typemapping.city import City


@dataclass
class Villa(House):
    city: Optional["City"] = None


@dataclass
class Estate:
    wildcard: list[object] = field(default_factory=list, metadata={"type": "Wildcard"})
    compound: list[object] = field(
        default_factory=list,
        metadata={"type": "Elements", "choices": ({"name": "id", "type": int},)},
    )
