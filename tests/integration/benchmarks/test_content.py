from decimal import Decimal
from typing import Any
from xml.etree.ElementTree import QName

import pytest

from tests import make
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.generics import AnyElement, DerivedElement
from xsdata.formats.dataclass.parsers import JsonParser, XmlParser
from xsdata.formats.dataclass.serializers import JsonSerializer, XmlSerializer

__NAMESPACE__ = "xsdata"


def make_wildcard() -> Any:
    Extensions = make.model(
        "Extensions",
        item=make.wildcard(list[object], default_factory=list, namespace="##any"),
    )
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


def make_compound() -> Any:
    TypeA = make.model("TypeA", x=int)
    TypeB = make.model("TypeB", x=int, y=str)
    UnionType = make.model("UnionType", element=TypeA | TypeB)
    ChoiceType = make.model(
        "ChoiceType",
        choice=make.elements(
            list[object],
            choices=(
                {"name": "a", "type": TypeA},
                {"name": "b", "type": TypeB},
                {"name": "int", "type": int},
                {"name": "float", "type": float},
                {"name": "qname", "type": QName},
                {"name": "union", "type": UnionType, "namespace": "foo"},
                {
                    "name": "tokens",
                    "type": list[Decimal],
                    "tokens": True,
                    "default_factory": list,
                },
                {
                    "wildcard": True,
                    "type": object,
                    "namespace": "http://www.w3.org/1999/xhtml",
                },
            ),
        ),
    )
    choices = [
        item
        for index in range(100)
        for item in (TypeA(x=index), TypeB(x=index, y="abc"), index, index + 0.5)
    ]
    return ChoiceType(choice=choices)


def make_mixed() -> Any:
    Span = make.model("Span", meta={"name": "span"}, content=str)
    Paragraph = make.model(
        "Paragraph",
        meta={"name": "p"},
        content=make.wildcard(
            list[object],
            default_factory=list,
            mixed=True,
            choices=({"name": "span", "type": Span},),
        ),
    )
    content = [
        item for index in range(200) for item in (f"text {index}", Span(content="abc"))
    ]
    return Paragraph(content=content)


def make_xsi_type() -> Any:
    BaseA = make.model("BaseA", x=str)
    BaseB = make.model("BaseB", BaseA, y=str)
    BaseC = make.model("BaseC", BaseB, z=str)
    Bases = make.model("Bases", base=make.element(list[BaseA], default_factory=list))
    bases = [
        item
        for _ in range(100)
        for item in (BaseA(x="a"), BaseB(x="a", y="b"), BaseC(x="a", y="b", z="c"))
    ]
    return Bases(base=bases)


def make_union() -> Any:
    types, obj = int, 1
    for _ in range(5):
        First = make.model("First", item=types)
        Second = make.model("Second", item=types, y=str)
        types, obj = First | Second, Second(item=obj, y="a")

    Unions = make.model("Unions", item=make.element(list[types], default_factory=list))
    return Unions(item=[obj] * 20)


def make_lists() -> Any:
    Lists = make.model(
        "Lists",
        wrapped=make.element(list[int], default_factory=list, wrapper="items"),
        tokens=make.element(list[list[int]], default_factory=list, tokens=True),
        first=make.element(list[int], default_factory=list, sequence=1),
        second=make.element(list[str], default_factory=list, sequence=1),
        choice=make.elements(
            list[object],
            default_factory=list,
            choices=({"name": "a", "type": int}, {"name": "b", "type": object}),
        ),
    )
    return Lists(
        wrapped=[1] * 100,
        tokens=[[1, 2, 3]] * 100,
        first=[1] * 100,
        second=["abc"] * 100,
        choice=[DerivedElement(qname="b", value=1)] * 100,
    )


def make_namespaces() -> Any:
    """Return an object of a class, that is used in many namespaces."""
    Shared = make.model(
        "Shared",
        meta={"namespace": "urn:shared"},
        **{f"field{index}": str for index in range(20)},
    )
    parents = {
        f"parent{index}": make.model(
            "Parent", meta={"namespace": f"urn:{index}"}, shared=Shared
        )
        for index in range(20)
    }
    Root = make.model("Root", **parents)
    shared = Shared(*["abc"] * 20)
    return Root(*[parent(shared=shared) for parent in parents.values()])


@pytest.fixture(
    params=[
        make_wildcard,
        make_compound,
        make_mixed,
        make_xsi_type,
        make_union,
        make_lists,
    ]
)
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

    @pytest.mark.benchmark(group="Content: parse json")
    def test_parse_json(self, benchmark, obj) -> None:
        context = XmlContext()
        source = JsonSerializer(context=context).render(obj)
        parser = JsonParser(context=context)
        parser.from_string(source, type(obj))
        assert benchmark(parser.from_string, source, type(obj)) == obj

    @pytest.mark.benchmark(group="Content: write json")
    def test_write_json(self, benchmark, obj) -> None:
        serializer = JsonSerializer(context=XmlContext())
        expected = serializer.render(obj)
        assert benchmark(serializer.render, obj) == expected

    @pytest.mark.benchmark(group="Content: first parse")
    def test_first_parse(self, benchmark) -> None:
        obj = make_namespaces()
        source = XmlSerializer().render(obj).encode()

        def parse() -> Any:
            return XmlParser(context=XmlContext()).from_bytes(source, type(obj))

        assert benchmark(parse) == obj
