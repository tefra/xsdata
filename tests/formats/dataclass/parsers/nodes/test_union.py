from typing import Any
from unittest import TestCase

from tests import make
from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.generics import AnyElement
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.nodes import UnionNode
from xsdata.models.enums import Namespace, QNames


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
        root = make.model("Root", item=make.element(tp, nillable=nillable))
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
        a = make.model("A", x=make.attribute(int, init=False, default=1))
        b = make.model("A", x=make.attribute(int, init=False, default=2))

        node = self.create_node(a | b | int, attrs={"x": 2})
        self.assertEqual([b, int], node.candidates)

        for attrs in ({}, {QNames.XSI_TYPE: "xs:int"}, {QNames.XSI_NIL: "true"}):
            with self.subTest(attrs=attrs):
                node = self.create_node(a | b | int, attrs=attrs)
                self.assertEqual([a, b, int], node.candidates)

    def test_bind_returns_best_matching_object(self) -> None:
        item = make.model(
            "Item",
            value=str,
            a=make.attribute(int, default=None),
            b=make.attribute(int, default=None),
        )
        item2 = make.model("Item2", a=make.attribute(int, default=None))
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
        first, second = (
            make.model(name, x=make.element(int, init=False, default=x))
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
        first = make.model("First", x=make.attribute(int, default=None))
        second = make.model("Second", y=make.attribute(int, default=None))
        node = self.create_node(first | second, attrs={"y": "1"})
        objects = []

        self.assertTrue(node.bind("item", None, None, objects))
        self.assertEqual([("item", second(y=1))], objects)

    def test_bind_falsy_values(self) -> None:
        item = make.model("Item", value=str)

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
        item = make.model("Item", a=make.attribute(int))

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
        item = make.model("Item", a=make.element(list[int], default_factory=list))

        objects = []
        node = self.create_node(str | item)
        self.assertTrue(node.bind("item", "a", None, objects))
        self.assertEqual([("item", "a")], objects)

    def test_bind_text_with_default_values(self) -> None:
        a = make.attribute(int, default=5)
        plain = make.model("Item", a=a)
        text = make.model("Item", value=make.text(str), a=a)
        wildcard = make.model("Item", value=make.wildcard(object), a=a)

        for tp, content, expected in (
            (plain | str, "a", "a"),
            (plain | int, "7", 7),
            (plain | int, "a", plain()),
            (plain | str, None, plain()),
            (plain | str, " ", plain()),
            (text | str, "a", text(value="a")),
            (wildcard | str, "a", wildcard(value=AnyElement(text="a"))),
            (plain | make.model("Item", a=a), "a", plain()),
        ):
            with self.subTest(tp=tp, content=content):
                objects = []
                node = self.create_node(tp)

                self.assertTrue(node.bind("item", content, None, objects))
                self.assertEqual([("item", expected)], objects)

    def test_bind_text_with_children(self) -> None:
        item = make.model("Item", a=make.element(int, default=5))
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
        required = make.model("Item", a=make.attribute(int))
        optional = make.model("Item", a=make.attribute(int, default=5))
        bigger = make.model(
            "Item", a=make.attribute(int, default=5), c=make.attribute(int, default=5)
        )
        element = make.model("Item", i=make.element(int, default=5))
        anys = make.attributes(dict, default_factory=dict)
        wildcard = make.model("Item", anys=anys)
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

    def test_bind_reports_what_the_winner_skips(self) -> None:
        a = make.model("A", a=make.element(int, default=None))
        b = make.model("B", b=make.element(int, default=None))
        nested = make.model("Nested", n=make.element(a | b, default=None))
        other = make.model("Other", n=make.element(a | b), z=make.attribute(int))
        required = make.model("Required", c=make.element(int))
        attrs = f'xmlns:xsi="{Namespace.XSI.uri}" xsi:foo="1" y="1"'

        for tp, xml, expected in (
            (b | a, f"<item {attrs}><b>1</b><x/></item>", ["B:x", "B:@y"]),
            (a | nested, "<item><n><b>1</b><x/></n></item>", ["B:x"]),
            (nested | other, '<item z="1"><n><b>1</b><x/></n></item>', ["B:x"]),
            (
                a | bool,
                f"<item {attrs}>true<x/><w/><x/></item>",
                ["Root:item/x", "Root:item/w", "Root:item/x", "Root:item/@y"],
            ),
            (required | str, "<item><x/></item>", ["Root:item/x"]),
        ):
            with self.subTest(xml=xml):
                skipped = []
                self.config.fail_on_unknown_properties = False
                self.config.on_skip = lambda clazz, path, to=skipped: to.append(
                    f"{clazz.__name__}:{path}"
                )
                root = make.model("Root", item=make.element(tp))
                parser = XmlParser(config=self.config)
                parser.from_string(f"<Root>{xml}</Root>", root)
                self.assertEqual(expected, skipped)

    def test_bind_nested_unions_once_per_class(self) -> None:
        leaf = make.model("Leaf", x=make.element(int))
        broken = make.model("Broken", x=make.element(int), y=make.element(int))
        n = make.element(broken | leaf)
        a, b, c, d = (make.model(name, n=n) for name in "ABCD")
        first = make.model("First", n=make.element(a | b))
        second = make.model("Second", n=make.element(c | d))
        root = make.model("Root", item=make.element(first | second))
        created = []

        def factory(clazz: type, params: dict) -> Any:
            created.append(clazz.__name__)
            return clazz(**params)

        self.config.class_factory = factory
        xml = "<Root><item><n><n><x>1</x></n></n></item></Root>"
        obj = XmlParser(config=self.config).from_string(xml, root)

        self.assertEqual(root(item=first(n=a(n=leaf(x=1)))), obj)
        expected = ["Broken", "Leaf", "A", "B", "First", "C", "D", "Second", "Root"]
        self.assertEqual(expected, created)

    def test_bind_nested_unions_with_other_namespaces(self) -> None:
        leaf = make.model("Leaf", x=make.element(int))
        n = make.element(leaf | int, namespace="n")
        a = make.model("A", n=n, meta={"namespace": "a"})
        b = make.model("B", n=n, meta={"namespace": "b"})
        root = make.model("Root", item=make.element(a | b))
        xml = '<Root><item><n xmlns="n"><x xmlns="b">1</x></n></item></Root>'

        obj = XmlParser().from_string(xml, root)
        self.assertEqual(b(n=leaf(x=1)), obj.item)

    def test_bind_with_mixed_content(self) -> None:
        item = make.model("Item", a=make.attribute(int, default=None))

        objects = []
        node = self.create_node(str | item, mixed_content=True)
        self.assertTrue(node.bind("item", "a", " tail ", objects))
        self.assertEqual([("item", "a"), (None, " tail ")], objects)

        objects = []
        node = self.create_node(str | item, mixed_content=True)
        self.assertTrue(node.bind("item", "a", None, objects))
        self.assertEqual([("item", "a")], objects)

    def test_bind_raises_parser_error_on_failure(self) -> None:
        item = make.model("Item", a=make.attribute(int))
        item2 = make.model("Item2", b=make.attribute(int))
        node = self.create_node(item | item2)

        with self.assertRaises(ParserError) as cm:
            node.bind("item", None, None, [])

        self.assertEqual("Failed to parse union node: item", str(cm.exception))
