from __future__ import annotations

from dataclasses import dataclass, field

__NAMESPACE__ = "xsdata"


@dataclass(kw_only=True)
class Alphas:
    class Meta:
        name = "alphas"
        namespace = "xsdata"

    alpha: str = field(
        metadata={
            "type": "Element",
        }
    )


@dataclass(kw_only=True)
class Bravos:
    class Meta:
        name = "bravos"
        namespace = "xsdata"

    bravo: list[int] = field(
        default_factory=list,
        metadata={
            "type": "Element",
            "min_occurs": 1,
        },
    )


@dataclass(kw_only=True)
class Charlie:
    class Meta:
        name = "charlie"
        namespace = "xsdata"

    value: str = field()
    lang: object | None = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )


@dataclass(kw_only=True)
class Charlies:
    class Meta:
        name = "charlies"
        namespace = "xsdata"

    charlie: list[Charlie] = field(
        default_factory=list,
        metadata={
            "type": "Element",
            "min_occurs": 1,
        },
    )


@dataclass(kw_only=True)
class Wrapper:
    class Meta:
        name = "wrapper"
        namespace = "xsdata"

    alphas: str = field(
        metadata={
            "wrapper": "alphas",
            "name": "alpha",
            "type": "Element",
        }
    )
    bravos: list[int] = field(
        default_factory=list,
        metadata={
            "wrapper": "bravos",
            "name": "bravo",
            "type": "Element",
            "min_occurs": 1,
        },
    )
    charlies: list[Charlie] = field(
        default_factory=list,
        metadata={
            "wrapper": "charlies",
            "name": "charlie",
            "type": "Element",
            "min_occurs": 1,
        },
    )
