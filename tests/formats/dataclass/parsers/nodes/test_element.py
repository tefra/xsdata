import copy
from unittest import mock
from xml.etree import ElementTree as etree

from tests import make
from tests.fixtures.xsd.books import Books
from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.elements import XmlType
from xsdata.formats.dataclass.models.generics import AnyElement, DerivedElement
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.nodes import (
    ElementNode,
    PrimitiveNode,
    SkipNode,
    StandardNode,
    UnionNode,
    WildcardNode,
)
from xsdata.formats.dataclass.parsers.utils import ParserUtils
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.serializers.config import SerializerConfig
from xsdata.models.enums import DataType, Namespace, QNames
from xsdata.utils.testing import FactoryTestCase, XmlMetaFactory, XmlVarFactory


class ElementNodeTests(FactoryTestCase):
    def setUp(self) -> None:
        TypeC = make.model("TypeC", x=int, y=str, z=float)
        super().setUp()
        self.context = XmlContext()
        self.meta = XmlMetaFactory.create(clazz=TypeC, qname="foo", wildcards=[])
        self.node = ElementNode(
            position=0,
            meta=self.meta,
            context=self.context,
            config=ParserConfig(),
            attrs={},
            ns_map={},
        )

    def test_bind(self) -> None:
        SequentialType = make.model(
            "SequentialType",
            a0=make.attribute(str | None, default=None),
            a1=make.attributes(dict[str, str], default_factory=dict),
            x0=make.text(int | None, default=None),
            x1=make.element(list[int], default_factory=list),
            x2=make.element(list[int], default_factory=list),
        )
        node = ElementNode(
            position=0,
            meta=self.context.build(SequentialType),
            context=self.context,
            config=ParserConfig(),
            attrs={"a": "b", "a0": "0"},
            ns_map={"ns0": "xsdata"},
        )

        objects = [("x1", 1), ("x2", 2), ("x2", 3)]
        expected = SequentialType(a0="0", a1={"a": "b"}, x0=1, x1=[1], x2=[2, 3])

        self.assertTrue(node.bind("foo", "1", "tail", objects))
        self.assertListEqual(objects, [("foo", expected)])

    def test_bind_nil_value(self) -> None:
        self.node.xsi_nil = True
        objects = []

        self.assertTrue(self.node.bind("foo", None, None, objects))
        self.assertEqual(("foo", None), objects[-1])

    def test_bind_nil_value_without_required_content(self) -> None:
        fixture = make.model(
            "Fixture",
            reason=make.attribute(str),
            value=make.element(int | None, default=None),
        )
        self.node.meta = self.context.build(fixture)
        self.node.attrs = {QNames.XSI_NIL: "true", "reason": "r"}
        self.node.xsi_nil = True

        objects = []
        self.assertTrue(self.node.bind("foo", None, None, objects))
        self.assertEqual(("foo", fixture(reason="r")), objects[-1])

        self.node.attrs = {QNames.XSI_NIL: "true"}
        fixture = make.model(
            "Fixture",
            value=make.element(int | None),
            items=make.element(list[int], default_factory=list),
        )
        self.node.meta = self.context.build(fixture)
        self.assertTrue(self.node.bind("foo", None, None, objects))
        self.assertEqual(("foo", fixture(value=None)), objects[-1])

        self.node.attrs["reason"] = "r"
        fixture = make.model(
            "Fixture",
            value=make.text(str | None, nillable=True),
            reason=make.attribute(str, default=""),
        )
        self.node.meta = self.context.build(fixture)
        self.assertTrue(self.node.bind("foo", None, None, objects))
        self.assertEqual(("foo", fixture(value=None, reason="r")), objects[-1])

        fixture = make.model(
            "Fixture",
            value=make.element(int | None, nillable=True),
            reason=make.attribute(str, default=""),
        )
        self.node.meta = self.context.build(fixture)
        self.assertTrue(self.node.bind("foo", None, None, objects))
        self.assertEqual(("foo", None), objects[-1])

    def test_bind_nillable_type(self) -> None:
        NillableType = make.model(
            "NillableType",
            meta={"nillable": True},
            value=make.var(str | None, default="abc"),
        )

        self.node.meta = self.context.build(NillableType)
        self.node.xsi_nil = True

        objects = []
        self.assertTrue(self.node.bind("foo", None, None, objects))
        self.assertEqual(("foo", NillableType(None)), objects[-1])

        fixture = make.model(
            "Fixture", meta={"nillable": True}, value=make.element(int | None)
        )
        self.node.meta = self.context.build(fixture)
        self.assertTrue(self.node.bind("foo", None, None, objects))
        self.assertEqual(("foo", fixture(value=None)), objects[-1])

        fixture = make.model("Fixture", meta={"nillable": True})
        self.node.meta = self.context.build(fixture)
        self.assertTrue(self.node.bind("foo", None, None, objects))
        self.assertEqual(("foo", fixture()), objects[-1])

    def test_bind_fixed_value(self) -> None:
        FixedType = make.model(
            "FixedType", value=make.var(str, init=False, default="abc")
        )
        self.node.meta = self.context.build(FixedType)

        objects = []
        self.assertTrue(self.node.bind("foo", "abc", None, objects))
        self.assertEqual(("foo", FixedType()), objects[-1])

    def test_bind_with_derived_element(self) -> None:
        TypeA = make.model("TypeA", x=int)
        self.node.meta = self.context.build(TypeA)
        self.node.derived_factory = DerivedElement

        objects = []
        self.assertTrue(self.node.bind("foo", "2", None, objects))
        self.assertEqual("foo", objects[-1][0])
        self.assertEqual(DerivedElement("foo", TypeA(2)), objects[-1][1])

    def test_bind_with_wildcard_var(self) -> None:
        TypeA = make.model("TypeA", x=int)
        ExtendedType = make.model(
            "ExtendedType",
            a=make.element(TypeA | None, default=None),
            wildcard=make.wildcard(object | None, default=None),
        )
        self.node.meta = self.context.build(ExtendedType)
        self.node.attrs = {"a": "b"}
        self.node.ns_map = {"ns0": "xsdata"}

        objects = [("a", "1"), ("b", "2")]
        expected = ExtendedType(
            a="1",
            wildcard=AnyElement(
                text="text",
                tail="tail",
                children=[AnyElement(qname="b", text="2")],
                attributes={"a": "b"},
            ),
        )

        self.assertTrue(self.node.bind("foo", "text", "tail", objects))
        self.assertEqual("foo", objects[-1][0])
        self.assertEqual(expected, objects[-1][1])

    def test_bind_with_mixed_flag_true(self) -> None:
        TypeB = make.model("TypeB", x=int, y=str)
        self.node.meta = self.context.build(TypeB)
        self.node.attrs = {"a": "b"}
        self.node.ns_map = {"ns0": "xsdata"}
        self.node.mixed = True

        objects = [("x", 1), ("y", "a")]
        self.assertTrue(self.node.bind("foo", "text", "\n  ", objects))
        self.assertEqual(1, len(objects))
        self.assertEqual(TypeB(x=1, y="a"), objects[-1][1])

        objects = [("x", 1), ("y", "a")]
        self.assertTrue(self.node.bind("foo", "text", " tail ", objects))
        self.assertEqual(2, len(objects))
        self.assertEqual(None, objects[-1][0])
        self.assertEqual(" tail ", objects[-1][1])

    def test_bind_with_mixed_content_var(self) -> None:
        Paragraph = make.model(
            "Paragraph",
            meta={"name": "p"},
            content=make.wildcard(list[object], default_factory=list, mixed=True),
        )
        self.node.meta = self.context.build(Paragraph)
        self.node.attrs = {"a": "b"}
        self.node.ns_map = {"ns0": "xsdata"}

        objects = [("a", 1)]
        expected = Paragraph(content=["text", AnyElement(qname="a", text="1")])

        self.assertTrue(self.node.bind("foo", "text", "tail", objects))
        self.assertListEqual([("foo", expected)], objects)

    def test_bind_with_mixed_content_choices(self) -> None:
        choices = (
            {"name": "hex", "type": bytes, "format": "base16"},
            {"name": "num", "type": int, "nillable": True},
        )
        fixture = make.model(
            "Fixture",
            content=make.wildcard(list[object], mixed=True, choices=choices),
        )
        self.node.meta = self.context.build(fixture)

        objects = [("hex", b"\n\xff"), ("num", 1), ("num", None)]
        expected = fixture(
            content=[
                AnyElement(qname="hex", text="0AFF"),
                AnyElement(qname="num", text="1"),
                AnyElement(qname="num", attributes={QNames.XSI_NIL: "true"}),
            ]
        )

        self.assertTrue(self.node.bind("foo", None, None, objects))
        self.assertListEqual([("foo", expected)], objects)

    def test_bind_with_child_tail_and_wildcard_var(self) -> None:
        TypeA = make.model("TypeA", x=int)
        ExtendedType = make.model(
            "ExtendedType",
            a=make.element(TypeA | None, default=None),
            wildcard=make.wildcard(object | None, default=None),
        )
        parser = XmlParser(context=self.context)
        xml = "<ExtendedType><a>1</a>tail</ExtendedType>"

        actual = parser.from_string(xml, ExtendedType)
        self.assertEqual(ExtendedType(a=TypeA(1)), actual)

    def test_bind_text_with_missing_text(self) -> None:
        fixture = make.model("Fixture", value=make.text(str))
        self.node.meta = self.context.build(fixture)

        params = {}
        self.assertTrue(self.node.bind_text(params, None))
        self.assertEqual({"value": ""}, params)

    def test_bind_text_with_missing_bytes_text(self) -> None:
        fixture = make.model("Fixture", value=make.text(bytes, format="base64"))
        self.node.meta = self.context.build(fixture)

        params = {}
        self.assertTrue(self.node.bind_text(params, None))
        self.assertEqual({"value": b""}, params)

    def test_bind_text_with_missing_text_and_unsupported_var(self) -> None:
        fixture = make.model("Fixture", value=make.text(int))
        self.node.meta = self.context.build(fixture)

        params = {}
        self.assertFalse(self.node.bind_text(params, None))
        self.assertEqual({}, params)

    def test_bind_text_with_empty_value(self) -> None:
        child = make.model("Child", value=make.text(int))
        parent = make.model("Parent", child=make.element(child, empty_value="5"))
        self.node.meta = self.context.build(parent)
        var = next(self.node.meta.find_children("child"))

        for text, xsi_nil, expected in (
            (None, False, 5),
            ("", False, 5),
            ("6", False, 6),
            (None, True, None),
        ):
            with self.subTest(text=text, xsi_nil=xsi_nil):
                node = self.node.build_node("child", var, {}, {}, 0)
                node.xsi_nil = xsi_nil
                params = {}
                self.assertTrue(node.bind_text(params, text))
                self.assertEqual({"value": expected}, params)

    def test_bind_wild_text(self) -> None:
        ExtendedListType = make.model(
            "ExtendedListType",
            wildcard=make.wildcard(list[object], default_factory=list),
        )
        ExtendedType = make.model(
            "ExtendedType", wildcard=make.wildcard(object | None, default=None)
        )
        self.node.meta = self.context.build(ExtendedType)
        var = self.node.meta.wildcards[0]

        params = {}
        self.node.bind_wild_text(params, var, None, None)
        self.assertEqual(0, len(params))

        params = {}
        self.node.bind_wild_text(params, var, "txt", "tail")
        expected = AnyElement(text="txt", tail="tail")
        self.assertEqual({"wildcard": expected}, params)

        self.node.attrs = {"a": "b"}
        self.node.ns_map = {"ns0": "a"}
        self.node.bind_wild_text(params, var, "txt", "tail")
        expected = AnyElement(
            text="txt", tail="tail", children=[expected], attributes=self.node.attrs
        )
        self.assertEqual({"wildcard": expected}, params)

        self.node.meta = self.context.build(ExtendedListType)
        var = self.node.meta.wildcards[0]

        params = {}
        self.node.bind_wild_text(params, var, "txt", "tail")
        self.assertEqual({"wildcard": ["txt"]}, params)

        self.node.bind_wild_text(params, var, None, "tail")
        self.assertEqual({"wildcard": ["txt"]}, params)

        self.node.bind_wild_text(params, var, "first", None)
        self.assertEqual({"wildcard": ["first", "txt"]}, params)

    def test_bind_wild_text_skips_attributes_with_a_field(self) -> None:
        Extensible = make.model(
            "Extensible",
            index=make.attribute(int),
            others=make.attributes(dict[str, str], namespace="urn:o"),
            content=make.wildcard(object),
        )

        self.node.meta = self.context.build(Extensible)
        self.node.attrs = {"index": "1", "{urn:o}a": "b", "unknown": "c"}

        params = {}
        self.node.bind_wild_text(params, self.node.meta.wildcards[0], "txt", None)
        expected = AnyElement(text="txt", attributes={"unknown": "c"})
        self.assertEqual({"content": expected}, params)

    def test_bind_attrs(self) -> None:
        AttrsType = make.model(
            "AttrsType",
            index=make.attribute(int),
            attrs=make.attributes(dict[str, str], namespace="##any"),
            fixed=make.attribute(str, init=False, default="ignored"),
        )
        self.node.meta = self.context.build(AttrsType)
        self.node.attrs = {
            "index": "0",
            "fixed": "ignored",
            "{what}ever": "qname",
            "extended": "attr",
        }

        params = {}
        self.node.bind_attrs(params)

        expected = {"attrs": {"extended": "attr", "{what}ever": "qname"}, "index": 0}
        self.assertEqual(expected, params)

    def test_bind_attrs_with_fail_on_unknown_attributes(self) -> None:
        AttrsType = make.model(
            "AttrsType",
            index=make.attribute(int),
            attrs=make.attributes(dict[str, str], namespace="##any"),
            fixed=make.attribute(str, init=False, default="ignored"),
        )
        self.node.meta = self.context.build(AttrsType)
        self.node.config.fail_on_unknown_attributes = True
        self.node.attrs = {
            "index": "0",
            "fixed": "ignored",
            "{what}ever": "qname",
            "extended": "attr",
        }

        params = {}
        self.node.bind_attrs(params)

        expected = {"attrs": {"extended": "attr", "{what}ever": "qname"}, "index": 0}
        self.assertEqual(expected, params)

    def test_bind_with_fail_on_unknown_attributes(self) -> None:
        TypeA = make.model("TypeA", x=int)
        ExtendedType = make.model(
            "ExtendedType",
            a=make.element(TypeA | None, default=None),
            wildcard=make.wildcard(object | None, default=None),
        )
        self.node.meta = self.context.build(ExtendedType)
        self.node.config.fail_on_unknown_attributes = True
        self.node.attrs = {"a": "b"}

        objects = [("a", "1")]
        with self.assertRaises(ParserError) as cm:
            self.node.bind("foo", "text", "tail", objects)

        self.assertEqual("Unknown attribute ExtendedType:a", str(cm.exception))

    def test_bind_with_fail_on_unknown_attributes_ignores_xsi_attributes(self) -> None:
        ExtendedType = make.model(
            "ExtendedType", wildcard=make.wildcard(object | None, default=None)
        )
        self.node.meta = self.context.build(ExtendedType)
        self.node.config.fail_on_unknown_attributes = True
        self.node.attrs = {QNames.XSI_TYPE: "b"}

        objects = []
        self.node.bind("foo", "text", "tail", objects)
        self.assertEqual(1, len(objects))

    @mock.patch("xsdata.formats.dataclass.parsers.nodes.element.logger.warning")
    def test_bind_objects(self, mock_warning) -> None:
        TypeC = make.model(
            "TypeC",
            x=int,
            y=str,
            z=float,
            fixed=make.var(str, init=False, default="ignored"),
        )
        self.node.meta = self.context.build(TypeC)

        objects = [("x", 1), ("x", 2), ("z", 3.0), ("fixed", "ignored")]

        params = {}
        self.node.bind_objects(params, objects)
        self.assertEqual({"x": 1, "z": 3.0}, params)

        mock_warning.assert_called_once_with("Unassigned parsed object %s", "x")

    def test_bind_wild_var(self) -> None:
        ExtendedType = make.model(
            "ExtendedType", wildcard=make.wildcard(object | None, default=None)
        )
        self.node.meta = self.context.build(ExtendedType)
        x = make.model("x", value=int)

        params = {}
        objects = [("x", x(1)), ("y", 2), ("z", 3.0)]
        self.node.bind_objects(params, objects)
        expected = {
            "wildcard": AnyElement(
                children=[
                    x(1),
                    AnyElement(qname="y", text="2"),
                    AnyElement(qname="z", text="3.0"),
                ]
            )
        }
        self.assertEqual(expected, params)

    def test_bind_wild_list_var(self) -> None:
        ExtendedListType = make.model(
            "ExtendedListType",
            wildcard=make.wildcard(list[object], default_factory=list),
        )
        self.node.meta = self.context.build(ExtendedListType)

        params = {}
        objects = [("x", 1), ("x", 2), ("z", 3.0)]
        self.node.bind_objects(params, objects)
        expected = {
            "wildcard": [
                AnyElement(qname="x", text="1"),
                AnyElement(qname="x", text="2"),
                AnyElement(qname="z", text="3.0"),
            ]
        }
        self.assertEqual(expected, params)

    def test_bind_object_with_fixed_value(self) -> None:
        fixture = make.model(
            "Fixture",
            a=make.element(str, init=False, default="x"),
            b=make.element(list[str], init=False),
        )
        self.node.meta = self.context.build(fixture)

        params = {}
        self.assertTrue(self.node.bind_object(params, "a", "x"))
        self.assertTrue(self.node.bind_object(params, "b", "x"))
        self.assertEqual({}, params)

        with self.assertRaises(ParserError) as cm:
            self.node.bind_object(params, "a", "y")

        self.assertEqual("Fixed value mismatch Fixture:a, `x != y`", str(cm.exception))

    def test_prepare_generic_value(self) -> None:
        actual = self.node.prepare_generic_value(None, 1)
        self.assertEqual(1, actual)

        actual = self.node.prepare_generic_value("a", 1)
        expected = AnyElement(qname="a", text="1")
        self.assertEqual(expected, actual)

        actual = self.node.prepare_generic_value("a", "foo")
        expected = AnyElement(qname="a", text="foo")
        self.assertEqual(expected, actual)

        fixture = make.model("Fixture", content=str)
        actual = self.node.prepare_generic_value("a", fixture("foo"))
        self.assertEqual(fixture("foo"), actual)

    def test_bind_untyped_choice_keeps_the_element_name(self) -> None:
        Span = make.model(
            "Span", meta={"name": "span", "target_namespace": "xsdata"}, content=str
        )
        note = make.model("Note", content=str)
        long_span = make.model("LongSpan", Span)
        fixture = make.model(
            "Fixture",
            choice=make.elements(
                list[object],
                choices=(
                    {"name": "ref", "type": str},
                    {"name": "num", "type": int},
                    {"name": "span", "type": Span},
                    {"name": "all", "type": object},
                ),
            ),
        )
        xml = (
            f'<Fixture xmlns:xs="{Namespace.XS.uri}" xmlns:xsi="{Namespace.XSI.uri}"'
            ' xmlns:x="xsdata">'
            "<ref>a</ref><all/><all>b</all>"
            '<all xsi:type="xs:short">1</all><all xsi:type="xs:boolean">true</all>'
            '<all xsi:type="x:span">c</all><num>2</num>'
            '<all xsi:type="LongSpan">d</all><span xsi:type="LongSpan">e</span>'
            '<all xsi:type="Note">f</all></Fixture>'
        )

        obj = XmlParser(context=self.context).from_string(xml, fixture)

        expected = [
            "a",
            AnyElement(qname="all", text=""),
            AnyElement(qname="all", text="b"),
            DerivedElement(qname="all", value=1),
            True,
            DerivedElement(qname="all", value=Span(content="c")),
            2,
            DerivedElement(qname="all", value=long_span("d")),
            long_span("e"),
            note("f"),
        ]
        self.assertEqual(expected, obj.choice)

        config = SerializerConfig(xml_declaration=False)
        serializer = XmlSerializer(context=self.context, config=config)
        ns_map = {"xs": Namespace.XS.uri, "xsi": Namespace.XSI.uri, "x": "xsdata"}
        self.assertEqual(
            etree.canonicalize(xml),
            etree.canonicalize(serializer.render(obj, ns_map=ns_map)),
        )

    def test_bind_tail_of_non_wildcard_attaches_to_wildcard_parent(self) -> None:
        Span = make.model("Span", meta={"name": "span"}, content=str)
        Paragraph = make.model(
            "Paragraph",
            meta={"name": "p"},
            content=make.wildcard(list[object], default_factory=list, mixed=True),
        )
        self.node.meta = self.context.build(Paragraph)
        expected_inner_node = Span(content="This is a note inside the paragraph.")
        expected_first_text = "This is before the note."
        expected_tail = "This is after the note."
        expected_outer_node = Paragraph(
            content=[expected_first_text, expected_inner_node, expected_tail]
        )
        objects = []

        inner_node = ElementNode(
            position=0,
            meta=self.context.build(Span),
            context=self.context,
            config=ParserConfig(),
            attrs={},
            ns_map={},
            mixed=True,
        )

        self.assertTrue(
            inner_node.bind(
                qname="span",
                text=expected_inner_node.content,
                tail=expected_tail,
                objects=objects,
            )
        )

        self.assertListEqual(
            objects, [("span", expected_inner_node), (None, expected_tail)]
        )

        outer_node = ElementNode(
            position=0,
            meta=self.context.build(Paragraph),
            context=self.context,
            config=ParserConfig(),
            attrs={},
            ns_map={},
        )
        self.assertTrue(
            outer_node.bind(
                qname="p",
                text=expected_first_text,
                tail=None,
                objects=objects,
            )
        )

        self.assertListEqual(objects, [("p", expected_outer_node)])

    def test_bind_tail_of_wildcard_attaches_to_wildcard_parent(self) -> None:
        Paragraph = make.model(
            "Paragraph",
            meta={"name": "p"},
            content=make.wildcard(list[object], default_factory=list, mixed=True),
        )
        self.node.meta = self.context.build(Paragraph)
        subparagraph = Paragraph(
            content=["This is a subparagraph inside the paragraph."],
        )
        objects = [
            (None, "This is before the subparagraph."),
            ("p", subparagraph),
            (None, "This is after the subparagraph."),
        ]
        self.assertTrue(self.node.bind("foo", None, None, objects))
        result = objects[-1][1]
        expected = Paragraph(
            content=[
                "This is before the subparagraph.",
                subparagraph,
                "This is after the subparagraph.",
            ]
        )
        self.assertEqual(result, expected)

    def test_child(self) -> None:
        TypeC = make.model("TypeC", x=int)
        var = XmlVarFactory.create(xml_type=XmlType.ELEMENT, name="a", types=(TypeC,))
        attrs = {"a": "b"}
        ns_map = {"ns0": "xsdata"}
        position = 1
        self.meta.elements[var.qname] = [var]

        actual = self.node.child("a", attrs, ns_map, position)
        self.assertIsInstance(actual, ElementNode)
        self.assertEqual(attrs, actual.attrs)
        self.assertEqual(ns_map, actual.ns_map)
        self.assertEqual(position, actual.position)

    def test_child_with_unique_element(self) -> None:
        TypeC = make.model("TypeC", x=int)
        single = XmlVarFactory.create(
            index=1, xml_type=XmlType.ELEMENT, name="cc", types=(TypeC,)
        )
        wildcard = XmlVarFactory.create(
            index=2, xml_type=XmlType.WILDCARD, name="cc", types=(object,)
        )
        self.meta.elements[single.qname] = [single]
        self.meta.wildcards.append(wildcard)

        attrs = {"a": "b"}
        ns_map = {"ns0": "xsdata"}
        position = 1

        actual = self.node.child("cc", attrs, ns_map, position)
        self.assertIsInstance(actual, ElementNode)
        self.assertIn(single.index, self.node.assigned)

        actual = self.node.child("cc", attrs, ns_map, position)
        self.assertIsInstance(actual, WildcardNode)
        self.assertNotIn(wildcard.index, self.node.assigned)

    @mock.patch.object(ElementNode, "build_node")
    def test_child_when_failed_to_build_next_node(self, mock_build_node) -> None:
        mock_build_node.return_value = None
        element = XmlVarFactory.create(xml_type=XmlType.ELEMENT, name="a")
        wildcard = XmlVarFactory.create(xml_type=XmlType.WILDCARD, name="a")

        self.meta.elements[element.qname] = [element]
        self.meta.wildcards.append(wildcard)

        with self.assertRaises(ParserError) as cm:
            self.node.child("a", {}, {}, 0)

        self.assertEqual("Unknown property foo:a", str(cm.exception))

        self.node.config.fail_on_unknown_properties = False

        actual = self.node.child("foobar", {}, {}, 0)
        self.assertIsInstance(actual, SkipNode)

        skipped = []
        clazz = self.node.meta.clazz
        self.node.config.on_skip = lambda *args: skipped.append(args)
        self.node.child("foobar", {}, {}, 0).child("nested", {}, {}, 0)
        self.node.reject_attrs([QNames.XSI_TYPE, "b"])
        self.assertEqual([(clazz, "foobar"), (clazz, "@b")], skipped)

    def test_child_with_ignored_element(self) -> None:
        Base = make.model(
            "Base",
            meta={"namespace": "b"},
            skip=make.ignored(object, default=None, name="Skip"),
            code=make.ignored(object, default=None, namespace=""),
            index=make.ignored(int, default=0),
        )
        Root = make.model(
            "Root",
            Base,
            meta={"namespace": "a"},
            skips=make.element(
                list[int],
                default_factory=list,
                name="Skip",
                namespace="b",
                wrapper="Skips",
            ),
            other=make.wildcard(object, namespace="b", default=None),
        )
        self.node.meta = self.context.build(Root)
        for qname in ("{b}Skip", "code"):
            self.assertIsInstance(self.node.child(qname, {}, {}, 0), SkipNode)

        actual = self.node.child("{b}Skip", {}, {}, 0, wrapper="{b}Skips")
        self.assertIsInstance(actual, PrimitiveNode)

        for qname, wrapper in (
            ("{a}Skip", None),
            ("index", None),
            ("code", "{b}Skips"),
        ):
            with self.assertRaises(ParserError):
                self.node.child(qname, {}, {}, 0, wrapper=wrapper)

    def test_build_node_with_fail_on_unknown_attributes(self) -> None:
        self.node.config.fail_on_unknown_attributes = True
        element = XmlVarFactory.create(xml_type=XmlType.ELEMENT, types=(int,))
        wildcard = XmlVarFactory.create(xml_type=XmlType.WILDCARD, types=(object,))
        ns_map = {"xs": Namespace.XS.uri}
        attrs = {QNames.XSI_TYPE: "xs:int"}

        for var, expected in ((element, PrimitiveNode), (wildcard, StandardNode)):
            with self.subTest(node=expected.__name__):
                actual = self.node.build_node("a", var, attrs, ns_map, 0)
                self.assertIsInstance(actual, expected)

                with self.assertRaises(ParserError) as cm:
                    self.node.build_node("a", var, {**attrs, "b": "1"}, ns_map, 0)

                self.assertEqual("Unknown attribute a:b", str(cm.exception))

    def test_build_node_with_dataclass_union_var(self) -> None:
        TypeB = make.model("TypeB", x=int, y=str)
        TypeC = make.model("TypeC", x=int, y=str, z=float)
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="a",
            types=(TypeC, TypeB),
        )
        attrs = {"a": "b"}
        ns_map = {"ns0": "xsdata"}
        actual = self.node.build_node(var.qname, var, attrs, ns_map, 10)

        self.assertIsInstance(actual, UnionNode)
        self.assertEqual(10, actual.position)
        self.assertIs(var, actual.var)
        self.assertEqual(attrs, actual.attrs)
        self.assertEqual(ns_map, actual.ns_map)
        self.assertEqual(0, actual.level)
        self.assertEqual(0, len(actual.events))

    @mock.patch.object(ParserUtils, "xsi_type", return_value="foo")
    @mock.patch.object(XmlContext, "fetch")
    def test_build_node_with_dataclass_var(self, mock_ctx_fetch, mock_xsi_type) -> None:
        TypeC = make.model("TypeC", x=int, y=str, z=float)
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="a",
            types=(TypeC,),
        )
        xsi_type = "foo"
        namespace = self.meta.namespace
        mock_ctx_fetch.return_value = self.meta
        mock_xsi_type.return_value = xsi_type

        attrs = {QNames.XSI_TYPE: "foo"}
        ns_map = {"ns0": "xsdata"}
        actual = self.node.build_node(var.qname, var, attrs, ns_map, 10)

        self.assertIsInstance(actual, ElementNode)
        self.assertEqual(10, actual.position)
        self.assertIs(mock_ctx_fetch.return_value, actual.meta)

        mock_xsi_type.assert_called_once_with(attrs, ns_map)
        mock_ctx_fetch.assert_called_once_with(var.clazz, namespace, xsi_type, None)

    @mock.patch.object(ParserUtils, "xsi_type", return_value="foo")
    @mock.patch.object(XmlContext, "fetch")
    def test_build_node_with_dataclass_var_and_mismatch_xsi_type(
        self, mock_ctx_fetch, mock_xsi_type
    ) -> None:
        TypeB = make.model("TypeB", x=int, y=str)
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="a",
            types=(TypeB,),
            derived=False,
        )
        xsi_type = "foo"
        namespace = self.meta.namespace
        mock_ctx_fetch.return_value = self.meta
        mock_xsi_type.return_value = xsi_type

        attrs = {QNames.XSI_TYPE: "foo"}
        ns_map = {"ns0": "xsdata"}
        actual = self.node.build_node(var.qname, var, attrs, ns_map, 10)

        self.assertIsInstance(actual, ElementNode)
        self.assertEqual(10, actual.position)
        self.assertEqual(DerivedElement, actual.derived_factory)
        self.assertIs(mock_ctx_fetch.return_value, actual.meta)

        mock_xsi_type.assert_called_once_with(attrs, ns_map)
        mock_ctx_fetch.assert_called_once_with(var.clazz, namespace, xsi_type, None)

    @mock.patch.object(XmlContext, "fetch")
    def test_build_node_with_dataclass_var_validates_nillable(
        self, mock_ctx_fetch
    ) -> None:
        TypeC = make.model("TypeC", x=int, y=str, z=float)
        var = XmlVarFactory.create(xml_type=XmlType.ELEMENT, name="a", types=(TypeC,))
        ns_map = {}
        nillable_meta = copy.deepcopy(self.meta)
        nillable_meta.nillable = True
        mock_ctx_fetch.side_effect = [self.meta, self.meta, nillable_meta]
        attrs = {QNames.XSI_NIL: "false"}

        self.assertIsNotNone(self.node.build_node(var.qname, var, attrs, ns_map, 10))

        attrs = {QNames.XSI_NIL: "true"}
        self.assertIsNone(self.node.build_node(var.qname, var, attrs, ns_map, 10))

        attrs = {QNames.XSI_NIL: "false"}
        self.assertIsNotNone(self.node.build_node(var.qname, var, attrs, ns_map, 10))

    def test_build_node_with_any_type_var_with_matching_xsi_type(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="a",
            types=(object,),
            any_type=True,
        )
        attrs = {QNames.XSI_TYPE: "bk:books"}
        ns_map = {"bk": "urn:books"}
        actual = self.node.build_node(var.qname, var, attrs, ns_map, 10)

        self.assertIsInstance(actual, ElementNode)
        self.assertEqual(10, actual.position)
        self.assertEqual(self.context.build(Books), actual.meta)
        self.assertEqual(attrs, actual.attrs)
        self.assertEqual(ns_map, actual.ns_map)
        self.assertFalse(actual.mixed)

    def test_build_node_with_any_type_var_with_datatype(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="a",
            types=(object,),
            any_type=True,
        )
        attrs = {QNames.XSI_TYPE: "xs:hexBinary"}
        ns_map = {Namespace.XS.prefix: Namespace.XS.uri}
        actual = self.node.build_node("b", var, attrs, ns_map, 10)

        self.assertIsInstance(actual, StandardNode)
        self.assertEqual("b", actual.qname)
        self.assertEqual(ns_map, actual.ns_map)
        self.assertEqual(DataType.HEX_BINARY, actual.datatype)
        self.assertIsNone(actual.derived_factory)

    def test_build_node_with_any_type_var_with_no_matching_xsi_type(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="a",
            local_name="aaa",
            types=(object,),
            any_type=True,
        )
        attrs = {QNames.XSI_TYPE: "noMatch"}
        actual = self.node.build_node(var.qname, var, attrs, {}, 10)

        self.assertIsInstance(actual, WildcardNode)
        self.assertEqual(10, actual.position)
        self.assertEqual(var, actual.var)
        self.assertEqual(attrs, actual.attrs)
        self.assertEqual({}, actual.ns_map)

    def test_build_node_with_any_type_var_with_no_xsi_type(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="a",
            local_name="aaaa",
            types=(object,),
            any_type=True,
        )
        attrs = {}
        actual = self.node.build_node(var.qname, var, attrs, {}, 10)

        self.assertIsInstance(actual, WildcardNode)
        self.assertEqual(10, actual.position)
        self.assertEqual(var, actual.var)
        self.assertEqual(attrs, actual.attrs)
        self.assertEqual({}, actual.ns_map)

    def test_build_node_with_any_type_var_with_no_xsi_type_and_type_exists(
        self,
    ) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="a",
            local_name="a",
            types=(object,),
            any_type=True,
        )
        attrs = {}
        a = make.model("a", a=int)
        actual = self.node.build_node(var.qname, var, attrs, {}, 10)

        self.assertIsInstance(actual, ElementNode)
        self.assertEqual(10, actual.position)
        self.assertEqual(self.context.build(a), actual.meta)
        self.assertEqual(attrs, actual.attrs)
        self.assertEqual({}, actual.ns_map)
        self.assertFalse(actual.mixed)

    def test_build_node_with_wildcard_var(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.WILDCARD, local_name="aaaaa")
        var.process_contents = "skip"

        actual = self.node.build_node(var.qname, var, {}, {}, 10)

        self.assertIsInstance(actual, WildcardNode)
        self.assertEqual(10, actual.position)
        self.assertEqual(var, actual.var)

    def test_build_node_with_primitive_var(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.TEXT, name="a", types=(int,), default=100
        )
        attrs = {QNames.XSI_NIL: "true"}
        ns_map = {"ns0": "xsdata"}
        actual = self.node.build_node(var.qname, var, attrs, ns_map, 10)

        self.assertIsInstance(actual, PrimitiveNode)
        self.assertEqual(ns_map, actual.ns_map)
        self.assertEqual(self.meta, actual.meta)
        self.assertEqual(var, actual.var)
        self.assertTrue(actual.xsi_nil)
