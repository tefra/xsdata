from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Genre(StrEnum):
    FICTION = "fiction"
    BIOGRAPHY = "biography"


@dataclass(kw_only=True)
class Title:
    value: str = field()


class BookAvailable(StrEnum):
    YES = "yes"
    NO = "no"


@dataclass(kw_only=True)
class Book:
    class Meta:
        name = "book"

    title: Title = field(
        metadata={
            "type": "Element",
        }
    )
    genre: Genre = field(
        metadata={
            "type": "Element",
        }
    )
    publisher: Book.Publisher = field(
        metadata={
            "type": "Element",
        }
    )
    available: BookAvailable = field(
        metadata={
            "type": "Element",
        }
    )

    @dataclass(kw_only=True)
    class Publisher:
        name: str = field(
            metadata={
                "type": "Element",
            }
        )
