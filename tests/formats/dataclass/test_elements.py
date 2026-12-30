from decimal import Decimal
from enum import StrEnum
from unittest import mock
from unittest.case import TestCase
from xml.etree.ElementTree import QName

from tests import make
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.elements import XmlType, XmlVar
from xsdata.models.datatype import XmlDateTime
from xsdata.utils.testing import XmlMetaFactory, XmlVarFactory


class XmlVarTests(TestCase):
    def setUp(self) -> None:
        self.context = XmlContext()

    def test_property_qname(self) -> None:
        var = XmlVarFactory.create(name="a", local_name="A", namespaces=("B",))
        self.assertEqual("{B}A", var.qname)

    def test_property_wrapper_qname(self) -> None:
        var = XmlVarFactory.create(
            name="a", local_name="A", wrapper="AA", namespaces=("B",)
        )
        self.assertEqual("{B}AA", var.wrapper_qname)

    def test_property_clazz(self) -> None:
        TypeA = make.model("TypeA", x=int)
        var = XmlVarFactory.create(name="foo")
        self.assertIsNone(var.clazz)

        var = XmlVarFactory.create(name="foo", types=(TypeA,))
        self.assertEqual(TypeA, var.clazz)

    def test_property_is_clazz_union(self) -> None:
        TypeA = make.model("TypeA", x=int)
        var = XmlVarFactory.create(name="foo", types=(TypeA,))
        self.assertFalse(var.is_clazz_union)

        var = XmlVarFactory.create(name="foo", types=(TypeA, int))
        self.assertTrue(var.is_clazz_union)

    def test_property_element_types(self) -> None:
        TypeA = make.model("TypeA", x=int)
        ChoiceType = make.model(
            "ChoiceType",
            choice=make.elements(
                list[object],
                choices=(
                    {"name": "a", "type": TypeA},
                    {"name": "int", "type": int},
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
        meta = self.context.build(ChoiceType)
        var = meta.choices[0]
        self.assertEqual((TypeA, int, Decimal), var.element_types)

    def test_find_choice(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENTS,
            name="foo",
            elements={
                "{a}a": XmlVarFactory.create(
                    xml_type=XmlType.ELEMENT, name="a", namespaces=("a",)
                ),
                "b": XmlVarFactory.create(xml_type=XmlType.ELEMENT, name="b"),
            },
        )

        self.assertIsNone(var.find_choice("a"))
        self.assertEqual("a", var.find_choice("{a}a").name)
        self.assertEqual("b", var.find_choice("b").name)

        var.elements.clear()
        var.wildcards = [
            XmlVarFactory.create(
                xml_type=XmlType.WILDCARD,
                name="target",
                namespaces=("foo",),
            ),
            XmlVarFactory.create(
                xml_type=XmlType.WILDCARD,
                name="other",
                namespaces=("!foo",),
            ),
        ]

        self.assertEqual(var.wildcards[1], var.find_choice("{a}a"))
        self.assertEqual(var.wildcards[0], var.find_choice("{foo}a"))

    def test_find_value_choice(self) -> None:
        TypeA = make.model("TypeA", x=int)
        ChoiceType = make.model(
            "ChoiceType",
            choice=make.elements(
                list[object],
                choices=(
                    {"name": "a", "type": TypeA},
                    {"name": "int", "type": int},
                    {"name": "float", "type": float},
                    {"name": "qname", "type": QName},
                    {
                        "name": "tokens",
                        "type": list[Decimal],
                        "tokens": True,
                        "default_factory": list,
                    },
                ),
            ),
        )
        meta = self.context.build(ChoiceType)
        var = meta.choices[0]

        self.assertEqual(var.elements["tokens"], var.find_value_choice(["1.2"], False))
        tokens = [Decimal("1.2")]
        self.assertEqual(var.elements["tokens"], var.find_value_choice(tokens, False))
        self.assertEqual(var.elements["tokens"], var.find_value_choice([], False))
        self.assertIsNone(var.find_value_choice(None, False))
        self.assertEqual(var.elements["qname"], var.find_value_choice("foo", False))
        self.assertEqual(var.elements["int"], var.find_value_choice(1, False))
        self.assertEqual(var.elements["a"], var.find_value_choice(TypeA(1), True))
        der = make.model("Der", TypeA)
        self.assertEqual(var.elements["a"], var.find_value_choice(der(1), True))

    def test_find_type_choice(self) -> None:
        TypeA = make.model("TypeA", x=int)
        count = XmlVarFactory.create(name="count", types=(int,))
        name = XmlVarFactory.create(name="name", types=(str,))
        names = XmlVarFactory.create(name="names", types=(str,), tokens_factory=list)
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENTS,
            name="compound",
            elements={"count": count, "name": name, "names": names},
        )

        self.assertEqual(name, var.find_type_choice("1"))
        self.assertEqual(count, var.find_type_choice(1))
        self.assertEqual(names, var.find_type_choice(["1"]))
        self.assertIsNone(var.find_type_choice([1]))
        self.assertIsNone(var.find_type_choice([]))
        self.assertIsNone(var.find_type_choice(1.5))

        var.elements["any"] = XmlVarFactory.create(
            name="any", types=(object,), any_type=True
        )
        self.assertEqual(var.elements["any"], var.find_type_choice(1.5))
        self.assertEqual(count, var.find_type_choice(1))
        self.assertIsNone(var.find_type_choice(None))
        self.assertIsNone(var.find_type_choice([1]))

        der = make.model("Der", TypeA)
        self.assertEqual(var.elements["any"], var.find_type_choice(der(1)))
        var.elements["a"] = XmlVarFactory.create(name="a", types=(TypeA,))
        self.assertEqual(var.elements["a"], var.find_type_choice(der(1)))

    def test_find_value_choice_with_empty_tokens(self) -> None:
        name = XmlVarFactory.create(name="name", types=(str,), nillable=True)
        first = XmlVarFactory.create(name="first", tokens_factory=list)
        second = XmlVarFactory.create(name="second", tokens_factory=list, nillable=True)
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENTS, name="compound", elements={"name": name}
        )
        self.assertIsNone(var.find_value_choice([], False))

        var.elements["first"] = first
        self.assertEqual(first, var.find_value_choice([], False))

        var.elements["other"] = XmlVarFactory.create(name="o", tokens_factory=list)
        self.assertIsNone(var.find_value_choice([], False))

        var.elements["second"] = second
        self.assertEqual(second, var.find_value_choice([], False))

    def test_find_value_choice_with_str_enum(self) -> None:
        color = StrEnum("Color", {"RED": "red"})
        name = XmlVarFactory.create(name="name", types=(str,))
        colors = XmlVarFactory.create(
            name="colors", types=(color,), tokens_factory=list
        )
        choice = XmlVarFactory.create(name="color", types=(color,))
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENTS,
            name="compound",
            elements={"name": name, "colors": colors, "color": choice},
        )

        self.assertEqual(choice, var.find_value_choice(color.RED, False))
        self.assertEqual(colors, var.find_value_choice([color.RED], False))
        self.assertEqual(name, var.find_value_choice("red", False))

    def test_find_value_choice_with_format(self) -> None:
        raw = XmlVarFactory.create(name="raw", types=(bytes,), format="base64")
        raws = XmlVarFactory.create(
            name="raws", types=(bytes,), format="base16", tokens_factory=list
        )
        code = XmlVarFactory.create(name="code", types=(int,))
        name = XmlVarFactory.create(name="name", types=(str,))
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENTS,
            name="compound",
            elements={"raw": raw, "raws": raws, "code": code},
        )

        self.assertEqual(raw, var.find_value_choice(b"a", False))
        self.assertEqual(raw, var.find_value_choice("YWJj", False))
        self.assertEqual(raws, var.find_value_choice(["00", "FF"], False))
        self.assertEqual(code, var.find_value_choice("1234", False))
        self.assertIsNone(var.find_value_choice("not base64", False))

        # A choice without a format is always a better match
        var.elements["name"] = name
        self.assertEqual(name, var.find_value_choice("YWJj", False))

    def test_find_value_choice_with_primitive_subclass(self) -> None:
        zoned = type("Zoned", (XmlDateTime,), {})
        when = XmlVarFactory.create(name="when", types=(XmlDateTime,))
        count = XmlVarFactory.create(name="count", types=(int,))
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENTS,
            name="compound",
            elements={"when": when, "count": count},
        )

        self.assertEqual(when, var.find_value_choice(zoned(2024, 1, 2, 3, 4, 5), False))
        self.assertIsNone(var.find_value_choice(True, False))

    def test_is_optional(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.ATTRIBUTE, name="att")

        self.assertTrue(var.is_optional(None))
        self.assertFalse(var.is_optional("foo"))

        var.default = lambda: [1, 2, 3]
        self.assertTrue(var.is_optional([1, 2, 3]))

        var.required = True
        self.assertFalse(var.is_optional([1, 2, 3]))

    def test_match_namespace(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.WILDCARD, name="foo")
        self.assertTrue(var.match_namespace("a"))

        var = XmlVarFactory.create(
            xml_type=XmlType.WILDCARD, name="foo", namespaces=("tns",)
        )
        self.assertFalse(var.match_namespace("a"))
        self.assertTrue(var.match_namespace("{tns}a"))

        var = XmlVarFactory.create(
            xml_type=XmlType.WILDCARD, name="foo", namespaces=("##any",)
        )
        self.assertTrue(var.match_namespace("a"))
        self.assertTrue(var.match_namespace("{tns}a"))

        var = XmlVarFactory.create(
            xml_type=XmlType.WILDCARD, name="foo", namespaces=("",)
        )
        self.assertTrue(var.match_namespace("a"))
        self.assertFalse(var.match_namespace("{tns}a"))

        var = XmlVarFactory.create(
            xml_type=XmlType.WILDCARD, name="foo", namespaces=("!tns",)
        )
        self.assertTrue(var.match_namespace("{foo}a"))
        self.assertFalse(var.match_namespace("{tns}a"))
        self.assertFalse(var.match_namespace("a"))

        var = XmlVarFactory.create(
            xml_type=XmlType.WILDCARD, name="foo", namespaces=("!",)
        )
        self.assertTrue(var.match_namespace("{foo}a"))
        self.assertFalse(var.match_namespace("a"))

        var.namespace_matches["{tns}cached"] = True
        self.assertTrue(var.match_namespace("{tns}cached"))


class XmlMetaTests(TestCase):
    def setUp(self) -> None:
        self.context = XmlContext()
        self.meta = XmlMetaFactory.create(
            clazz=make.model("TypeA", x=int),
            qname="a",
            choices=[],
            wildcards=[],
            attributes={},
            elements={},
            any_attributes=[],
        )

    def test__repr__(self) -> None:
        self.assertIn("XmlMeta(", repr(self.meta))

    def test_property_element_types(self) -> None:
        TypeA = make.model("TypeA", x=int)
        TypeB = make.model("TypeB", x=int, y=str)
        UnionType = make.model("UnionType", element=TypeA | TypeB)
        meta = self.context.build(UnionType)
        self.assertEqual((TypeA, TypeB), meta.element_types)

    def test_find_attribute(self) -> None:
        a = XmlVarFactory.create(xml_type=XmlType.ATTRIBUTE, name="a")
        b = XmlVarFactory.create(xml_type=XmlType.ATTRIBUTE, name="b")

        self.meta.attributes[a.qname] = a
        self.meta.attributes[b.qname] = b

        self.assertEqual(a, self.meta.find_attribute("a"))
        self.assertEqual(b, self.meta.find_attribute("b"))

    @mock.patch.object(XmlVar, "match_namespace")
    def test_find_any_attributes(self, mock_match_namespace) -> None:
        mock_match_namespace.side_effect = [False, False, False, True]

        attributes = [
            XmlVarFactory.create(xml_type=XmlType.ATTRIBUTES, name="any"),
            XmlVarFactory.create(
                xml_type=XmlType.ATTRIBUTES, local_name="other", name="any"
            ),
        ]
        self.meta.any_attributes = attributes

        self.assertIsNone(self.meta.find_any_attributes("a"))
        self.assertEqual(attributes[1], self.meta.find_any_attributes("a"))

        mock_match_namespace.assert_has_calls([mock.call("a") for _ in range(4)])

    def test_find_wildcard(self) -> None:
        wildcards = [
            XmlVarFactory.create(xml_type=XmlType.WILDCARD, namespaces=("a",)),
            XmlVarFactory.create(xml_type=XmlType.WILDCARD, namespaces=("b",)),
            XmlVarFactory.create(
                xml_type=XmlType.WILDCARD,
                namespaces=["##any"],
                elements={
                    "{c}root": XmlVarFactory.create(
                        xml_type=XmlType.ELEMENT, name="root", namespaces=("c",)
                    ),
                },
            ),
        ]

        self.assertIsNone(self.meta.find_wildcard("a"))
        self.meta.wildcards = wildcards

        self.assertIs(wildcards[0], self.meta.find_wildcard("{a}root"))
        self.assertIs(wildcards[1], self.meta.find_wildcard("{b}root"))
        self.assertIs(
            wildcards[2].elements["{c}root"], self.meta.find_wildcard("{c}root")
        )
        self.assertIs(wildcards[2], self.meta.find_wildcard("{c}random"))

    def test_find_any_wildcard(self) -> None:
        TypeDuplicate = make.model("TypeDuplicate", x=int, x1=make.var(str, name="x"))
        ExtendedType = make.model(
            "ExtendedType", wildcard=make.wildcard(object | None, default=None)
        )
        meta = self.context.build(TypeDuplicate)
        self.assertIsNone(meta.find_any_wildcard())

        meta = self.context.build(ExtendedType)
        self.assertEqual("wildcard", meta.find_any_wildcard().qname)

    def test_find_children(self) -> None:
        TypeDuplicate = make.model("TypeDuplicate", x=int, x1=make.var(str, name="x"))
        TypeA = make.model("TypeA", x=int)
        TypeB = make.model("TypeB", x=int, y=str)
        ChoiceType = make.model(
            "ChoiceType",
            choice=make.elements(
                list[object],
                choices=(
                    {"name": "a", "type": TypeA},
                    {"name": "b", "type": TypeB},
                    {"name": "int", "type": int},
                ),
            ),
        )
        Paragraph = make.model(
            "Paragraph",
            meta={"name": "p"},
            content=make.wildcard(list[object], default_factory=list, mixed=True),
        )
        meta = self.context.build(TypeDuplicate)
        self.assertIsNone(next(meta.find_children("a"), None))
        self.assertEqual(["x", "x1"], [el.name for el in meta.find_children("x")])

        meta = self.context.build(TypeB)
        self.assertEqual("x", next(meta.find_children("x")).qname)
        self.assertEqual("y", next(meta.find_children("y")).qname)

        meta = self.context.build(ChoiceType)
        self.assertIsNone(next(meta.find_children("404"), None))
        self.assertEqual("a", next(meta.find_children("a")).qname)
        self.assertEqual("b", next(meta.find_children("b")).qname)
        self.assertEqual("int", next(meta.find_children("int")).qname)

        meta = self.context.build(Paragraph)
        self.assertEqual("content", next(meta.find_children("404")).qname)
        self.assertTrue(next(meta.find_children("content")).is_wildcard)
