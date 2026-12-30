from dataclasses import field, make_dataclass
from typing import Any
from unittest import TestCase

from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.generics import AnyElement
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.nodes import UnionNode
from xsdata.models.enums import QNames
from xsdata.models.mixins import attribute


class UnionNodeTests(TestCase):
    def setUp(self) -> None:
        super().setUp()

        self.context = XmlContext()
        self.config = ParserConfig()

    def create_node(
        self,
        tp: Any,
        attrs: dict | None = None,
        nillable: bool = False,
        mixed_content: bool = False,
    ) -> UnionNode:
        metadata = {"type": "Element", "nillable": nillable}
        root = make_dataclass("Root", [("item", tp, field(metadata=metadata))])
        meta = self.context.build(root)
        meta.mixed_content = mixed_content

        return UnionNode(
            meta=meta,
            var=next(meta.find_children("item")),
            position=0,
            config=self.config,
            context=self.context,
            attrs=attrs or {},
            ns_map={},
        )

    def test_child(self) -> None:
        attrs = {"id": "1"}
        ns_map = {"ns0": "xsdata"}
        node = self.create_node(int)
        self.assertEqual(node, node.child("foo", attrs, ns_map, 10))

        self.assertEqual(1, node.level)
        self.assertEqual([("start", "foo", attrs, ns_map)], node.events)
        self.assertIsNot(attrs, node.events[0][2])

    def test_bind_appends_end_event_when_level_not_zero(self) -> None:
        node = self.create_node(int)
        node.level = 1
        objects = []

        self.assertFalse(node.bind("bar", "text", "tail", objects))
        self.assertEqual(0, len(objects))
        self.assertEqual(0, node.level)
        self.assertEqual([("end", "bar", "text", "tail")], node.events)

    def test_filter_fixed_attrs(self) -> None:
        a = make_dataclass(
            "A",
            [("x", int, field(init=False, default=1, metadata={"type": "Attribute"}))],
        )
        b = make_dataclass(
            "A",
            [("x", int, field(init=False, default=2, metadata={"type": "Attribute"}))],
        )

        node = self.create_node(a | b | int, attrs={"x": 2})
        self.assertEqual([b, int], node.candidates)

        for attrs in ({}, {QNames.XSI_TYPE: "xs:int"}, {QNames.XSI_NIL: "true"}):
            with self.subTest(attrs=attrs):
                node = self.create_node(a | b | int, attrs=attrs)
                self.assertEqual([a, b, int], node.candidates)

    def test_bind_returns_best_matching_object(self) -> None:
        item = make_dataclass(
            "Item", [("value", str), ("a", int, attribute()), ("b", int, attribute())]
        )
        item2 = make_dataclass("Item2", [("a", int, attribute())])
        attrs = {"a": "1", "b": 2}
        node = self.create_node(str | int | item2 | item, attrs=attrs)
        objects = []

        self.assertTrue(node.bind("item", "1", None, objects))
        self.assertIsInstance(objects[-1][1], item)
        self.assertEqual(1, objects[-1][1].a)
        self.assertEqual(2, objects[-1][1].b)
        self.assertEqual("1", objects[-1][1].value)
        self.assertEqual("item", objects[-1][0])

        self.assertEqual(2, len(node.events))
        self.assertEqual(("start", "item", attrs, {}), node.events[0])
        self.assertEqual(("end", "item", "1", None), node.events[1])
        self.assertIsNot(node.attrs, node.events[0][2])
        self.assertIs(node.ns_map, node.events[0][3])

        node = self.create_node(str | int | item2 | item)
        self.assertTrue(node.bind("item", "1", None, objects))
        self.assertEqual(1, objects[-1][1])

        node = self.create_node(str | int | item2 | item)
        self.assertTrue(node.bind("item", "a", None, objects))
        self.assertEqual(item(value="a"), objects[-1][1])

    def test_bind_with_fixed_elements(self) -> None:
        metadata = {"type": "Element"}
        first, second = (
            make_dataclass(
                name, [("x", int, field(init=False, default=x, metadata=metadata))]
            )
            for name, x in (("First", 1), ("Second", 2))
        )

        for text, expected in (("1", first()), ("2", second())):
            node = self.create_node(first | second)
            node.child("x", {}, {}, 0)
            node.bind("x", text, None, [])

            objects = []
            self.assertTrue(node.bind("item", None, None, objects))
            self.assertEqual([("item", expected)], objects)

    def test_bind_ignores_fail_on_unexpected_root(self) -> None:
        self.config.fail_on_unexpected_root = True
        first = make_dataclass("First", [("x", int, attribute())])
        second = make_dataclass("Second", [("y", int, attribute())])
        node = self.create_node(first | second, attrs={"y": "1"})
        objects = []

        self.assertTrue(node.bind("item", None, None, objects))
        self.assertEqual([("item", second(y=1))], objects)

    def test_bind_falsy_values(self) -> None:
        item = make_dataclass("Item", [("value", str)])

        for tp, text, expected in (
            (int, "0", 0),
            (float, "0.0", 0.0),
            (bool, "false", False),
        ):
            with self.subTest(tp=tp):
                objects = []
                node = self.create_node(item | tp)

                self.assertTrue(node.bind("item", text, None, objects))
                self.assertEqual([("item", expected)], objects)

    def test_bind_empty_content(self) -> None:
        item = make_dataclass("Item", [("a", int, attribute(optional=False))])

        for nillable, expected in ((False, ""), (True, None)):
            with self.subTest(nillable=nillable):
                objects = []
                node = self.create_node(str | item, nillable=nillable)

                self.assertTrue(node.bind("item", None, None, objects))
                self.assertEqual([("item", expected)], objects)

        node = self.create_node(str | item)
        node.child("child", {}, {}, 0)
        node.bind("child", None, None, [])
        with self.assertRaises(ParserError):
            node.bind("item", None, None, [])

    def test_bind_text_with_empty_list(self) -> None:
        items = field(default_factory=list, metadata={"type": "Element"})
        item = make_dataclass("Item", [("a", list[int], items)])

        objects = []
        node = self.create_node(str | item)
        self.assertTrue(node.bind("item", "a", None, objects))
        self.assertEqual([("item", "a")], objects)

    def test_bind_text_with_default_values(self) -> None:
        def make_item(*fields: tuple) -> type:
            return make_dataclass("Item", [*fields, ("a", int, attribute(default=5))])

        plain = make_item()
        text = make_item(("value", str, field(metadata={"type": "Text"})))
        wildcard = make_item(("value", object, field(metadata={"type": "Wildcard"})))

        for tp, content, expected in (
            (plain | str, "a", "a"),
            (plain | int, "7", 7),
            (plain | int, "a", plain()),
            (plain | str, None, plain()),
            (plain | str, " ", plain()),
            (text | str, "a", text(value="a")),
            (wildcard | str, "a", wildcard(value=AnyElement(text="a"))),
            (plain | make_item(), "a", plain()),
        ):
            with self.subTest(tp=tp, content=content):
                objects = []
                node = self.create_node(tp)

                self.assertTrue(node.bind("item", content, None, objects))
                self.assertEqual([("item", expected)], objects)

    def test_bind_text_with_children(self) -> None:
        child = field(default=5, metadata={"type": "Element"})
        item = make_dataclass("Item", [("a", int, child)])
        node = self.create_node(str | item)
        node.child("a", {}, {}, 0)
        node.bind("a", "1", None, [])

        objects = []
        self.assertTrue(node.bind("item", "text", None, objects))
        self.assertEqual([("item", item(a=1))], objects)

        node = self.create_node(str | item)
        node.child("a", {}, {}, 0)
        node.bind("a", "invalid", None, [])
        with self.assertRaises(ParserError):
            node.bind("item", "\n  ", None, [])

    def test_bind_with_unknown_content(self) -> None:
        required = make_dataclass("Item", [("a", int, attribute(optional=False))])
        optional = make_dataclass("Item", [("a", int, attribute(default=5))])
        bigger = make_dataclass(
            "Item", [("a", int, attribute(default=5)), ("c", int, attribute(default=5))]
        )
        child = field(default=5, metadata={"type": "Element"})
        element = make_dataclass("Item", [("i", int, child)])
        anys = field(default_factory=dict, metadata={"type": "Attributes"})
        wildcard = make_dataclass("Item", [("anys", dict, anys)])
        self.config.fail_on_unknown_properties = False

        for tp, attrs, children, text, expected in (
            (required | str, {"b": "1"}, (), "x", "x"),
            (required | str, {}, ("i",), None, ""),
            (optional | int, {"b": "1"}, (), "7", 7),
            (optional | int, {}, ("i",), "7", 7),
            (optional | str, {"a": "1"}, (), "x", optional(a=1)),
            (optional | bigger, {"a": "1"}, (), "x", optional(a=1)),
            (element | str, {}, ("i",), "x", element(i=1)),
            (element | str, {}, ("j", "i"), "x", "x"),
            (wildcard | str, {"b": "1"}, (), "x", wildcard(anys={"b": "1"})),
            (required | str, {"a": "x"}, (), "x", None),
        ):
            with self.subTest(tp=tp, attrs=attrs, children=children):
                objects = []
                node = self.create_node(tp, attrs=attrs)
                for name in children:
                    node.child(name, {}, {}, 0)
                for name in reversed(children):
                    node.bind(name, "1", None, [])

                if expected is None:
                    with self.assertRaises(ParserError):
                        node.bind("item", text, None, objects)
                else:
                    self.assertTrue(node.bind("item", text, None, objects))
                    self.assertEqual([("item", expected)], objects)

        self.config.fail_on_unknown_attributes = True
        node = self.create_node(required | str, attrs={"b": "1"})
        with self.assertRaises(ParserError):
            node.bind("item", "x", None, [])

        objects = []
        node = self.create_node(required | str, attrs={QNames.XSI_TYPE: "xs:string"})
        self.assertTrue(node.bind("item", "x", None, objects))
        self.assertEqual([("item", "x")], objects)

    def test_bind_with_mixed_content(self) -> None:
        item = make_dataclass("Item", [("a", int, attribute())])

        objects = []
        node = self.create_node(str | item, mixed_content=True)
        self.assertTrue(node.bind("item", "a", " tail ", objects))
        self.assertEqual([("item", "a"), (None, " tail ")], objects)

        objects = []
        node = self.create_node(str | item, mixed_content=True)
        self.assertTrue(node.bind("item", "a", None, objects))
        self.assertEqual([("item", "a")], objects)

    def test_bind_raises_parser_error_on_failure(self) -> None:
        item = make_dataclass("Item", [("a", int, attribute(optional=False))])
        item2 = make_dataclass("Item2", [("b", int, attribute(optional=False))])
        node = self.create_node(item | item2)

        with self.assertRaises(ParserError) as cm:
            node.bind("item", None, None, [])

        self.assertEqual("Failed to parse union node: item", str(cm.exception))
