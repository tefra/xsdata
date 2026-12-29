from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

from xsdata.models.datatype import XmlDate


@dataclass(kw_only=True)
class Address:
    class Meta:
        target_namespace = "urn:features"

    street: str = field(
        metadata={
            "type": "Element",
            "namespace": "urn:features",
        }
    )
    zip: Decimal = field(
        metadata={
            "type": "Element",
            "namespace": "urn:features",
        }
    )
    country: str = field(
        init=False,
        default="US",
        metadata={
            "type": "Attribute",
        },
    )


class Genre(StrEnum):
    """
    :cvar FICTION: Novels and '''short''' stories, see C:\\Books
    :cvar BIOGRAPHY: Lives of real people
    """

    FICTION = "fiction"
    BIOGRAPHY = "biography"


@dataclass(kw_only=True)
class Title:
    """
    Known as "title", "name" or "heading".
    """

    class Meta:
        target_namespace = "urn:features"

    value: str = field()


@dataclass(kw_only=True)
class Alpha:
    class Meta:
        name = "alpha"
        namespace = "urn:features"

    a: bool = field(
        init=False,
        default=True,
        metadata={
            "type": "Attribute",
        },
    )


@dataclass(kw_only=True)
class Alphas:
    class Meta:
        name = "alphas"
        namespace = "urn:features"

    alpha: str = field(
        metadata={
            "type": "Element",
        }
    )


class BookAvailable(StrEnum):
    YES = "yes"
    NO = "no"


@dataclass(kw_only=True)
class Bravo:
    class Meta:
        name = "bravo"
        namespace = "urn:features"

    b: bool = field(
        init=False,
        default=True,
        metadata={
            "type": "Attribute",
        },
    )


@dataclass(kw_only=True)
class Bravos:
    class Meta:
        name = "bravos"
        namespace = "urn:features"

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
        namespace = "urn:features"

    value: str = field()
    lang: object | None = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )


@dataclass(kw_only=True)
class Color:
    class Meta:
        name = "color"
        namespace = "urn:features"

    r: int = field(
        metadata={
            "type": "Element",
        }
    )


class Color1(StrEnum):
    RED = "red"
    BLUE = "blue"


@dataclass(kw_only=True)
class Comment:
    class Meta:
        name = "comment"
        namespace = "urn:features"

    value: str = field()


@dataclass(kw_only=True)
class Head:
    class Meta:
        name = "head"
        namespace = "urn:features"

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
        namespace = "urn:features"

    x: int = field(
        metadata={
            "type": "Element",
        }
    )
    y: int = field(
        metadata={
            "type": "Element",
        }
    )


@dataclass(kw_only=True)
class Item1:
    class Meta:
        name = "item"
        target_namespace = "urn:features"

    value: str = field(
        metadata={
            "type": "Element",
            "namespace": "urn:features",
        }
    )


@dataclass(kw_only=True)
class Member:
    class Meta:
        name = "member"
        namespace = "urn:features"

    x: int = field(
        metadata={
            "type": "Element",
        }
    )


@dataclass(kw_only=True)
class Member1:
    class Meta:
        name = "member"
        target_namespace = "urn:features"

    y: str = field(
        metadata={
            "type": "Element",
            "namespace": "urn:features",
        }
    )


class Unit(StrEnum):
    M = "m"
    KG = "kg"
    PERCENT_SIGN = "%"
    NA = "NA"


@dataclass(kw_only=True)
class Measurement:
    class Meta:
        target_namespace = "urn:features"

    value: float = field()
    unit: Unit | None = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )


@dataclass(kw_only=True)
class Products:
    class Meta:
        target_namespace = "urn:features"

    product: list[Products.Product] = field(
        default_factory=list,
        metadata={
            "type": "Element",
            "namespace": "urn:features",
        },
    )

    @dataclass(kw_only=True)
    class Product:
        quantity: int = field(
            metadata={
                "type": "Element",
                "namespace": "urn:features",
                "max_exclusive": 100,
            }
        )
        usprice: Decimal = field(
            metadata={
                "name": "USPrice",
                "type": "Element",
                "namespace": "urn:features",
            }
        )
        comment: Comment | None = field(
            default=None,
            metadata={
                "type": "Element",
                "namespace": "urn:features",
            },
        )
        ship_date: XmlDate | None = field(
            default=None,
            metadata={
                "name": "shipDate",
                "type": "Element",
                "namespace": "urn:features",
            },
        )
        part_num: str = field(
            metadata={
                "name": "partNum",
                "type": "Attribute",
                "pattern": r"^(?:\d{3}-[A-Z]{2})$",
            }
        )


@dataclass(kw_only=True)
class Book:
    """
    A book in the library. '''Every copy''' has its own entry, also when
    the title and the edition are the same.

    The files are in C:\\Books, sorted by:

    - "author" & "title", e.g. The books of one author are together, also
      the ones with several authors
    - "edition"

    :ivar title: The full title, '''subtitle''' included, exactly as it
        is printed on the cover
    :ivar genre:
    :ivar publisher: Who printed this copy
    :ivar available:

        - Definition: If the copy can be borrowed
        - Since: 2.1
    """

    class Meta:
        name = "book"
        namespace = "urn:features"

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
    publisher: str = field(
        metadata={
            "wrapper": "publisher",
            "name": "name",
            "type": "Element",
        }
    )
    available: BookAvailable = field(
        metadata={
            "type": "Element",
        }
    )


@dataclass(kw_only=True)
class Charlies:
    class Meta:
        name = "charlies"
        namespace = "urn:features"

    charlie: list[Charlie] = field(
        default_factory=list,
        metadata={
            "type": "Element",
            "min_occurs": 1,
        },
    )


@dataclass(kw_only=True)
class Clashes:
    class Meta:
        name = "clashes"
        namespace = "urn:features"

    anonymous: int = field(
        metadata={
            "wrapper": "anonymous",
            "name": "value",
            "type": "Element",
        }
    )
    typed: str = field(
        metadata={
            "wrapper": "typed",
            "name": "value",
            "type": "Element",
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
        }
    )
    color: Color1 = field(
        default=Color1.BLUE,
        metadata={
            "type": "Element",
        },
    )


@dataclass(kw_only=True)
class Compound:
    class Meta:
        name = "compound"
        namespace = "urn:features"

    alpha_or_bravo_or_charlie: list[Alpha | Bravo | list[str]] = field(
        default_factory=list,
        metadata={
            "type": "Elements",
            "choices": (
                {
                    "name": "alpha",
                    "type": Alpha,
                },
                {
                    "name": "bravo",
                    "type": Bravo,
                },
                {
                    "name": "charlie",
                    "type": list[str],
                    "default_factory": list,
                    "tokens": True,
                },
            ),
            "min_occurs": 1,
        },
    )


@dataclass(kw_only=True)
class Wrapper:
    class Meta:
        name = "wrapper"
        namespace = "urn:features"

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


@dataclass(kw_only=True)
class Order1:
    class Meta:
        name = "Order"
        target_namespace = "urn:features"

    ship_to: Address = field(
        metadata={
            "name": "shipTo",
            "type": "Element",
            "namespace": "urn:features",
        }
    )
    bill_to: Address = field(
        metadata={
            "name": "billTo",
            "type": "Element",
            "namespace": "urn:features",
        }
    )
    comment: Comment | None = field(
        default=None,
        metadata={
            "type": "Element",
            "namespace": "urn:features",
        },
    )
    products: Products = field(
        metadata={
            "type": "Element",
            "namespace": "urn:features",
        }
    )
    order_date: XmlDate | None = field(
        default=None,
        metadata={
            "name": "orderDate",
            "type": "Attribute",
        },
    )


@dataclass(kw_only=True)
class Order(Order1):
    class Meta:
        name = "order"
        namespace = "urn:features"


@dataclass(kw_only=True)
class Features:
    class Meta:
        name = "features"
        namespace = "urn:features"

    order: Order = field(
        metadata={
            "type": "Element",
        }
    )
    clashes: Clashes = field(
        metadata={
            "type": "Element",
        }
    )
    compound: Compound = field(
        metadata={
            "type": "Element",
        }
    )
    wrapper: Wrapper = field(
        metadata={
            "type": "Element",
        }
    )
    book: Book = field(
        metadata={
            "type": "Element",
        }
    )
    weight: Measurement = field(
        metadata={
            "type": "Element",
        }
    )
