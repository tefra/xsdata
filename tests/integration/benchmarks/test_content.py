from dataclasses import dataclass, field
from typing import Any

import pytest

from tests.fixtures.python.models import (
    BaseA,
    BaseB,
    BaseC,
    ChoiceType,
    Paragraph,
    Span,
    TypeA,
    TypeB,
)
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.generics import AnyElement
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.serializers import XmlSerializer


@dataclass
class Bases:
    base: list[BaseA] = field(default_factory=list, metadata={"type": "Element"})


@dataclass
class Extensions:
    item: list[object] = field(
        default_factory=list, metadata={"type": "Wildcard", "namespace": "##any"}
    )


def make_wildcard() -> Extensions:
    return Extensions(
        item=[
            AnyElement(
                qname="{urn:any}item",
                text="",
                attributes={"id": str(index)},
                children=[
                    AnyElement(qname="{urn:any}name", text="abc"),
                    AnyElement(qname="{urn:any}price", text="15.95"),
                ],
            )
            for index in range(200)
        ]
    )


def make_compound() -> ChoiceType:
    choices = [
        item
        for index in range(100)
        for item in (TypeA(x=index), TypeB(x=index, y="abc"), index, index + 0.5)
    ]
    return ChoiceType(choice=choices)


def make_mixed() -> Paragraph:
    content = [
        item for index in range(200) for item in (f"text {index}", Span(content="abc"))
    ]
    return Paragraph(content=content)


def make_xsi_type() -> Bases:
    bases = [
        item
        for _ in range(100)
        for item in (BaseA(x="a"), BaseB(x="a", y="b"), BaseC(x="a", y="b", z="c"))
    ]
    return Bases(base=bases)


@pytest.fixture(params=[make_wildcard, make_compound, make_mixed, make_xsi_type])
def obj(request) -> Any:
    return request.param()


class TestContent:
    @pytest.mark.benchmark(group="Content: parse xml")
    def test_parse_xml(self, benchmark, obj) -> None:
        # The first run builds the binding metadata, leave it out of the measurements
        context = XmlContext()
        source = XmlSerializer(context=context).render(obj).encode()
        parser = XmlParser(context=context)
        parser.from_bytes(source, type(obj))
        assert benchmark(parser.from_bytes, source, type(obj)) == obj

    @pytest.mark.benchmark(group="Content: write xml")
    def test_write_xml(self, benchmark, obj) -> None:
        serializer = XmlSerializer(context=XmlContext())
        expected = serializer.render(obj)
        assert benchmark(serializer.render, obj) == expected
