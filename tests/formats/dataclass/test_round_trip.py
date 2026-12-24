"""A model instance must be equal to the original after a round trip."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Any

import pytest

from xsdata.formats.dataclass import serializers
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.generics import AnyElement, DerivedElement
from xsdata.formats.dataclass.parsers import (
    DictDecoder,
    JsonParser,
    XmlParser,
    handlers,
)
from xsdata.formats.dataclass.serializers import (
    DictEncoder,
    JsonSerializer,
    PycodeSerializer,
    XmlSerializer,
)
from xsdata.formats.dataclass.serializers.config import SerializerConfig


class Range(Enum):
    LOW = (1, 2)
    HIGH = (3, 4)


@dataclass(frozen=True, slots=True)
class Shape:
    name: str | None = field(default=None, metadata={"type": "Element"})


@dataclass(frozen=True, slots=True)
class Polygon(Shape):
    points: tuple[int, ...] = field(default=(), metadata={"type": "Element"})


@dataclass(frozen=True, slots=True)
class Drawing:
    shape: Shape | None = field(default=None, metadata={"type": "Element"})
    shapes: tuple[Shape, ...] = field(default=(), metadata={"type": "Element"})
    layer: tuple[str, ...] = field(
        default=(), metadata={"type": "Element", "wrapper": "layers"}
    )
    range: Range | None = field(default=None, metadata={"type": "Element"})
    ranges: tuple[Range, ...] = field(default=(), metadata={"type": "Element"})
    grid: tuple[tuple[int, ...], ...] = field(
        default=(), metadata={"type": "Element", "tokens": True}
    )
    tags: tuple[str, ...] = field(
        default=(), metadata={"type": "Attribute", "tokens": True}
    )


@dataclass(frozen=True, slots=True)
class LayeredDrawing(Drawing):
    depth: int | None = field(default=None, metadata={"type": "Element"})


@dataclass(frozen=True, slots=True)
class Album:
    drawing: Drawing | None = field(default=None, metadata={"type": "Element"})
    item: tuple[object, ...] = field(
        default=(),
        metadata={
            "type": "Elements",
            "choices": (
                {"name": "shape", "type": Shape},
                {"name": "raw", "type": bytes, "format": "base64"},
                {"name": "size", "type": tuple[int, ...], "tokens": True},
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class Note:
    content: tuple[object, ...] = field(
        default=(),
        metadata={"type": "Wildcard", "namespace": "##any", "mixed": True},
    )


def xml_round_trip(obj: Any, handler: type) -> Any:
    xml = XmlSerializer().render(obj)
    return XmlParser(handler=handler).from_string(xml, type(obj))


def pycode_round_trip(obj: Any) -> Any:
    namespace: dict[str, Any] = {}
    exec(PycodeSerializer().render(obj, var_name="result"), namespace)
    return namespace["result"]


FORMATS: dict[str, Callable[[Any], Any]] = {
    "xml-lxml": lambda obj: xml_round_trip(obj, handlers.LxmlEventHandler),
    "xml-native": lambda obj: xml_round_trip(obj, handlers.XmlEventHandler),
    "tree": lambda obj: XmlParser().parse(
        serializers.TreeSerializer().render(obj), type(obj)
    ),
    "json": lambda obj: JsonParser().from_string(
        JsonSerializer().render(obj), type(obj)
    ),
    "dict": lambda obj: DictDecoder().decode(DictEncoder().encode(obj), type(obj)),
    "pycode": pycode_round_trip,
}

SAMPLES = {
    "base type": Drawing(shape=Shape("a"), shapes=(Shape("b"),)),
    "subclass": Drawing(shape=Polygon("a", (1,)), shapes=(Shape("b"), Polygon("c"))),
    "wrapper": Album(drawing=Drawing(layer=("a", "b"))),
    "wrapper of a subclass": Album(drawing=LayeredDrawing(layer=("a",), depth=1)),
    "enum of lists": Drawing(range=Range.HIGH, ranges=(Range.LOW, Range.HIGH)),
    "tokens": Drawing(grid=((1, 2), (3,)), tags=("x", "y")),
    "compound": Album(item=(Shape("a"), Polygon("b", (1, 2)), b"\x00\xff", (1, 2))),
    "derived": Album(item=(DerivedElement(qname="raw", value=b"\x00\xff"),)),
    "mixed": Note(content=("a", AnyElement(qname="emphasis", text="b", tail="c"))),
    "empty mixed": Note(),
}


@pytest.mark.parametrize("sample", SAMPLES)
@pytest.mark.parametrize("name", FORMATS)
def test_round_trip(name: str, sample: str) -> None:
    obj = SAMPLES[sample]
    actual = FORMATS[name](obj)

    if sample == "derived" and name in ("xml-lxml", "xml-native", "tree"):
        # The qname is only necessary to select the choice
        obj = Album(item=(b"\x00\xff",))

    assert actual == obj


def test_slots_model_is_not_the_replaced_class() -> None:
    # Hold on to the classes that slots replaced, or they might get collected
    subclasses = Shape.__subclasses__()

    assert Polygon in subclasses
    assert list(XmlContext.get_subclasses(Shape)) == [Polygon]


def test_absent_nillable_tokens() -> None:
    @dataclass
    class Item:
        ints: list[int] | None = field(
            default=None,
            metadata={"type": "Element", "tokens": True, "nillable": True},
        )

    absent = Item()
    xml = XmlSerializer().render(absent)
    assert "nil" not in xml
    assert XmlParser().from_string(xml, Item) == absent

    for obj in (absent, Item(ints=[1, 2])):
        assert JsonParser().from_string(JsonSerializer().render(obj), Item) == obj


def test_mixed_content_choices() -> None:
    @dataclass
    class Mixed:
        content: list[object] = field(
            default_factory=list,
            metadata={
                "type": "Wildcard",
                "namespace": "##any",
                "mixed": True,
                "choices": (
                    {"name": "hex", "type": bytes, "format": "base16"},
                    {"name": "date", "type": date, "format": "%d/%m/%Y"},
                    {"name": "num", "type": int, "nillable": True},
                ),
            },
        )

    xml = (
        "<Mixed>a<hex>0AFF</hex>b<date>24/12/2026</date><num>1</num>"
        '<num xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:nil="true"/>'
        "</Mixed>"
    )
    config = SerializerConfig(xml_declaration=False)
    obj = XmlParser().from_string(xml, Mixed)

    assert XmlSerializer(config=config).render(obj).strip() == xml


def test_empty_tokens_attributes() -> None:
    @dataclass
    class Item:
        a: list[int] = field(
            default_factory=list,
            metadata={"type": "Attribute", "tokens": True, "required": True},
        )
        b: list[int] = field(
            default_factory=list,
            metadata={"type": "Attribute", "tokens": True},
        )

    xml = XmlSerializer().render(Item())
    assert '<Item a=""/>' in xml
    assert XmlParser().from_string(xml, Item) == Item()
