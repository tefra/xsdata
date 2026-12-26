from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


@dataclass(kw_only=True)
class Color:
    class Meta:
        name = "color"

    r: int = field(
        metadata={
            "type": "Element",
            "namespace": "",
        }
    )


class Color1(StrEnum):
    RED = "red"
    BLUE = "blue"


@dataclass(kw_only=True)
class Head:
    class Meta:
        name = "head"

    any_element: object | None = field(
        default=None,
        metadata={
            "type": "Wildcard",
            "namespace": "##any",
        },
    )
    any_attributes: dict[str, str] = field(
        default_factory=dict,
        metadata={
            "type": "Attributes",
            "namespace": "##any",
        },
    )


@dataclass(kw_only=True)
class Item:
    class Meta:
        name = "item"

    x: int = field(
        metadata={
            "type": "Element",
            "namespace": "",
        }
    )
    y: int = field(
        metadata={
            "type": "Element",
            "namespace": "",
        }
    )


@dataclass(kw_only=True)
class Item1:
    class Meta:
        name = "item"

    value: str = field(
        metadata={
            "type": "Element",
            "namespace": "",
        }
    )


@dataclass(kw_only=True)
class Member:
    class Meta:
        name = "member"

    x: int = field(
        metadata={
            "type": "Element",
            "namespace": "",
        }
    )


@dataclass(kw_only=True)
class Member1:
    class Meta:
        name = "member"

    y: str = field(
        metadata={
            "type": "Element",
            "namespace": "",
        }
    )


@dataclass(kw_only=True)
class Root:
    class Meta:
        name = "root"

    anonymous: int = field(
        metadata={
            "wrapper": "anonymous",
            "name": "value",
            "type": "Element",
            "namespace": "",
        }
    )
    typed: str = field(
        metadata={
            "wrapper": "typed",
            "name": "value",
            "type": "Element",
            "namespace": "",
        }
    )
    item: Item = field(
        metadata={
            "type": "Element",
        }
    )
    member: int = field(
        metadata={
            "wrapper": "member",
            "name": "x",
            "type": "Element",
            "namespace": "",
        }
    )
    color: Color1 = field(
        default=Color1.BLUE,
        metadata={
            "type": "Element",
            "namespace": "",
        },
    )
