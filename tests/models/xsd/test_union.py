from unittest import TestCase

from xsdata.models.mixins import TypeRef
from xsdata.models.xsd import (
    Enumeration,
    List,
    MaxLength,
    Pattern,
    Restriction,
    SimpleType,
    Union,
)


class UnionTests(TestCase):
    def test_property_bases(self) -> None:
        obj = Union()
        self.assertEqual([], list(obj.bases))

        obj.member_types = "foo bar   "
        self.assertEqual(["foo", "bar"], list(obj.bases))

    def test_property_is_property(self) -> None:
        obj = Union()
        self.assertTrue(obj.is_property)

    def test_property_real_name(self) -> None:
        obj = Union()
        self.assertEqual("value", obj.real_name)

    def test_property_attr_types(self) -> None:
        obj = Union()
        obj.member_types = "thug life"
        self.assertEqual([TypeRef("thug"), TypeRef("life")], list(obj.attr_types))

        obj = Union(
            simple_types=[
                SimpleType(restriction=Restriction(base="foo")),
                SimpleType(restriction=Restriction(base="bar")),
            ]
        )

        self.assertEqual([TypeRef("foo"), TypeRef("bar")], list(obj.attr_types))

    def test_property_attr_types_with_facets(self) -> None:
        obj = Union(
            simple_types=[
                SimpleType(
                    restriction=Restriction(
                        base="foo",
                        patterns=[Pattern(value="a+")],
                        max_length=MaxLength(value=4),
                    )
                ),
                SimpleType(list=List(item_type="bar")),
                SimpleType(
                    restriction=Restriction(enumerations=[Enumeration(value="c")])
                ),
            ],
            member_types="thug life",
        )

        expected = [
            TypeRef("foo", {"max_length": 4, "pattern": "a+"}),
            TypeRef("bar"),
            TypeRef("thug"),
            TypeRef("life"),
        ]
        self.assertEqual(expected, list(obj.attr_types))

    def test_property_attr_types_with_nested_union(self) -> None:
        restriction = Restriction(base="foo", max_length=MaxLength(value=4))
        inner = Union(simple_types=[SimpleType(restriction=restriction)])
        obj = Union(simple_types=[SimpleType(union=inner)])
        self.assertEqual([TypeRef("foo", {"max_length": 4})], list(obj.attr_types))

        outer = Restriction(
            simple_type=SimpleType(union=inner), max_length=MaxLength(value=2)
        )
        obj = Union(simple_types=[SimpleType(restriction=outer)])
        self.assertEqual([TypeRef("foo", {"max_length": 2})], list(obj.attr_types))

    def test_get_restrictions(self) -> None:
        restriction = Restriction(base="foo", max_length=MaxLength(value=4))
        obj = Union(simple_types=[SimpleType(restriction=restriction)])
        self.assertEqual({}, obj.get_restrictions())

        obj.simple_types.append(SimpleType(list=List(item_type="bar")))
        self.assertEqual({"tokens": True}, obj.get_restrictions())
