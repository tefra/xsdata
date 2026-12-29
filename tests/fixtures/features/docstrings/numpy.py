from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Genre(StrEnum):
    """
    Properties
    ----------
    FICTION
        Novels and '''short''' stories, see C:\\Books
    BIOGRAPHY
        Lives of real people
    """

    FICTION = "fiction"
    BIOGRAPHY = "biography"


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

    The files are in C:\\Books, sorted by:

    - "author" & "title", e.g. The books of one author are together, also
      the ones with several authors
    - "edition"

    Parameters
    ----------
    title
        The full title, '''subtitle''' included, exactly as it is printed on
        the cover
    genre
    publisher
        Who printed this copy
    available
        - Definition: If the copy can be borrowed
        - Since: 2.1
    """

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
        """
        A publishing house, see the publishers
        (https://example.com/publishers)

        Its name is in one of these:

        - the cover
        - the first page

        Parameters
        ----------
        name
            The '''registered''' name
        """

        name: str = field(
            metadata={
                "type": "Element",
            }
        )
