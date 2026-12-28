from unittest import TestCase

from xsdata.models.mixins import TypeRef
from xsdata.models.xsd import List, MaxLength, Restriction, SimpleType, Union


class ListTests(TestCase):
    def test_is_attribute(self) -> None:
        obj = List()
        self.assertTrue(obj.is_property)

    def test_real_name(self) -> None:
        obj = List()
        self.assertEqual("value", obj.real_name)

    def test_real_type(self) -> None:
        obj = List()
        self.assertEqual([], list(obj.attr_types))

        obj.simple_type = SimpleType(union=Union(member_types="foo bar"))
        self.assertEqual([TypeRef("foo"), TypeRef("bar")], list(obj.attr_types))

        restriction = Restriction(base="bar", max_length=MaxLength(value=4))
        union = Union(simple_types=[SimpleType(restriction=restriction)])
        obj.simple_type = SimpleType(union=union)
        self.assertEqual([TypeRef("bar")], list(obj.attr_types))

        obj.item_type = "foo"
        self.assertEqual([TypeRef("foo")], list(obj.attr_types))

    def test_get_restrictions(self) -> None:
        obj = List()
        self.assertEqual({"tokens": True}, obj.get_restrictions())
