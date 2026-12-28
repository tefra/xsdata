from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Genre(StrEnum):
    FICTION = "fiction"
    BIOGRAPHY = "biography"


Genre.FICTION.__doc__ = "Novels and '''short''' stories, see C:\\Books"
Genre.BIOGRAPHY.__doc__ = "Lives of real people"


@dataclass(kw_only=True)
class Title:
    """
    Known as "title", "name" or "heading".
    """

    value: str = field()


class BookAvailable(StrEnum):
    YES = "yes"
    NO = "no"


@dataclass(kw_only=True)
class Book:
    """
    A book in the library. '''Every copy''' has its own entry, also when
    the title and the edition are the same.

    The files are in C:\\Books, sorted by "author", "title".
    """

    class Meta:
        name = "book"

    title: Title = field(
        metadata={
            "type": "Element",
            "doc": (
                "The full title, '''subtitle''' included, exactly as it is "
                "printed on the cover"
            ),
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
            "doc": "Who printed this copy",
        }
    )
    available: BookAvailable = field(
        metadata={
            "type": "Element",
        }
    )

    @dataclass(kw_only=True)
    class Publisher:
        """
        A publishing house.
        """

        name: str = field(
            metadata={
                "type": "Element",
                "doc": "The '''registered''' name",
            }
        )
