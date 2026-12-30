import warnings
from enum import Enum
from unittest import mock

from tests import make
from xsdata.exceptions import ParserError
from xsdata.formats.converter import ConverterFactory
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.parsers import DictDecoder, XmlParser
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.utils import ParserUtils
from xsdata.models.enums import Namespace, ProcessType, QNames
from xsdata.utils.testing import FactoryTestCase, XmlMetaFactory, XmlVarFactory


class ParserUtilsTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.ctx = XmlContext()

    def test_xsi_type(self) -> None:
        ns_map = {"bar": "xsdata"}
        attrs = {}
        self.assertIsNone(ParserUtils.xsi_type(attrs, ns_map))

        attrs = {QNames.XSI_TYPE: "foo"}
        self.assertEqual("foo", ParserUtils.xsi_type(attrs, ns_map))

        attrs = {QNames.XSI_TYPE: "bar:foo"}
        self.assertEqual("{xsdata}foo", ParserUtils.xsi_type(attrs, ns_map))

    def test_xsi_nil(self) -> None:
        attrs = {}
        self.assertIsNone(ParserUtils.xsi_nil(attrs))

        attrs = {QNames.XSI_NIL: "true"}
        self.assertTrue(ParserUtils.xsi_nil(attrs))

        attrs = {QNames.XSI_NIL: " 1 "}
        self.assertTrue(ParserUtils.xsi_nil(attrs))

        for value in ("false", "0", "t"):
            self.assertIs(False, ParserUtils.xsi_nil({QNames.XSI_NIL: value}))

    @mock.patch.object(ConverterFactory, "deserialize", return_value=2)
    def test_parse_value(self, mock_deserialize) -> None:
        self.assertEqual(1, ParserUtils.parse_value(None, [int], 1))
        self.assertIsNone(ParserUtils.parse_value(None, [int], lambda: 1))

        self.assertEqual(2, ParserUtils.parse_value("1", [int], None))
        mock_deserialize.assert_called_once_with("1", [int], ns_map=None, format=None)

    def test_parse_value_with_tokens_true(self) -> None:
        actual = ParserUtils.parse_value(" 1 2 3", [int], list, None, list)
        self.assertEqual([1, 2, 3], actual)

        actual = ParserUtils.parse_value(["1", "2", "3"], [int], list, None, tuple)
        self.assertEqual((1, 2, 3), actual)

        actual = ParserUtils.parse_value(None, [int], lambda: [1, 2, 3], None, list)
        self.assertEqual([1, 2, 3], actual)

    @mock.patch.object(ConverterFactory, "deserialize", return_value=2)
    def test_parse_value_with_ns_map(self, mock_to_python) -> None:
        ns_map = {"a": 1}
        ParserUtils.parse_value(" 1 2 3", [int], list, ns_map, list)
        ParserUtils.parse_value(" 1 2 3", [str], None, ns_map)

        self.assertEqual(4, mock_to_python.call_count)
        mock_to_python.assert_has_calls(
            [
                mock.call("1", [int], ns_map=ns_map, format=None),
                mock.call("2", [int], ns_map=ns_map, format=None),
                mock.call("3", [int], ns_map=ns_map, format=None),
                mock.call(" 1 2 3", [str], ns_map=ns_map, format=None),
            ]
        )

    @mock.patch.object(ConverterFactory, "deserialize", return_value=2)
    def test_parse_value_with_format(self, mock_to_python) -> None:
        ParserUtils.parse_value(" 1 2 3", [str], list, format="Nope")
        self.assertEqual(1, mock_to_python.call_count)
        mock_to_python.assert_called_once_with(
            " 1 2 3", [str], ns_map=None, format="Nope"
        )

    def test_parse_any_attributes(self) -> None:
        attrs = {QNames.XSI_TYPE: "xsd:string", "a": "b"}
        ns_map = {"xsi": Namespace.XSI.uri, "xsd": Namespace.XS.uri}

        result = ParserUtils.parse_any_attributes(attrs, ns_map)
        expected = {
            QNames.XSI_TYPE: "{http://www.w3.org/2001/XMLSchema}string",
            "a": "b",
        }
        self.assertEqual(expected, result)

    def test_parse_any_attribute(self) -> None:
        ns_map = {"xsi": Namespace.XSI.uri, "xsd": Namespace.XS.uri}
        value = ParserUtils.parse_any_attribute("a", "xsd:string", ns_map)
        self.assertEqual("{http://www.w3.org/2001/XMLSchema}string", value)

        ns_map["http"] = "happens"
        value = ParserUtils.parse_any_attribute("a", "http://www.com", ns_map)
        self.assertEqual("http://www.com", value)

        for value in ("xsd:a/xsd:b", "xsd:f(x) + 1", "xsd:a xsd:b", "xsd:10"):
            actual = ParserUtils.parse_any_attribute("a", value, ns_map)
            self.assertEqual(value, actual)

        ns_map[None] = "xsdata"
        value = ParserUtils.parse_any_attribute("a", "foo", ns_map)
        self.assertEqual("foo", value)

        value = ParserUtils.parse_any_attribute(QNames.XSI_TYPE, "foo", ns_map)
        self.assertEqual("{xsdata}foo", value)

    def test_normalize_content(self) -> None:
        self.assertIsNone(ParserUtils.normalize_content(" "))
        self.assertEqual(" ", ParserUtils.normalize_content(" ", mixed=True))
        self.assertIsNone(ParserUtils.normalize_content("\n  ", mixed=True))
        self.assertEqual("\n a", ParserUtils.normalize_content("\n a"))

    def test_accepts_empty_text(self) -> None:
        var = XmlVarFactory.create("value", types=(str,), required=True)
        self.assertTrue(ParserUtils.accepts_empty_text(var))

        var = XmlVarFactory.create("value", types=(str,), nillable=True)
        self.assertTrue(ParserUtils.accepts_empty_text(var))

        var = XmlVarFactory.create("value", types=(int, bytes), required=True)
        self.assertTrue(ParserUtils.accepts_empty_text(var))

        var = XmlVarFactory.create("value", types=(int,), required=True)
        self.assertFalse(ParserUtils.accepts_empty_text(var))

        enum = Enum("Fixture", {"A": "a", "EMPTY": ""})
        var = XmlVarFactory.create("value", types=(enum,), required=True)
        self.assertTrue(ParserUtils.accepts_empty_text(var))

        enum = Enum("Fixture", {"A": "a"})
        var = XmlVarFactory.create("value", types=(enum,), required=True)
        self.assertFalse(ParserUtils.accepts_empty_text(var))

        var = XmlVarFactory.create("value", types=(str,))
        self.assertFalse(ParserUtils.accepts_empty_text(var))

        var = XmlVarFactory.create("value", types=(str,), required=True, default="a")
        self.assertFalse(ParserUtils.accepts_empty_text(var))

        var = XmlVarFactory.create(
            "value", types=(str,), required=True, default=lambda: "a"
        )
        self.assertFalse(ParserUtils.accepts_empty_text(var))

    def test_validate_fixed_value(self) -> None:
        TypeA = make.model("TypeA", x=int)
        meta = XmlMetaFactory.create(clazz=TypeA, qname="foo")
        var = XmlVarFactory.create("fixed", default="a")
        with self.assertRaises(ParserError) as cm:
            ParserUtils.validate_fixed_value(meta, var, "b")

        self.assertEqual("Fixed value mismatch foo:fixed, `a != b`", str(cm.exception))

        var = XmlVarFactory.create("fixed", default=lambda: "a")
        with self.assertRaises(ParserError):
            ParserUtils.validate_fixed_value(meta, var, "b")

        var = XmlVarFactory.create("fixed", default=lambda: " a ")
        ParserUtils.validate_fixed_value(meta, var, "  a  ")

        var = XmlVarFactory.create("fixed", default=lambda: float("nan"))
        ParserUtils.validate_fixed_value(meta, var, float("nan"))

        var = XmlVarFactory.create("fixed", default=lambda: ProcessType.LAX)
        ParserUtils.validate_fixed_value(meta, var, "lax")

    def test_reject_missing(self) -> None:
        TypeA = make.model(
            "TypeA",
            given=make.element(str),
            value=make.text(int),
            price=make.element(float, name="Price"),
            items=make.element(list[str], name="item", wrapper="items"),
            choice=make.elements(
                int | str,
                choices=({"name": "a", "type": int}, {"name": "b", "type": str}),
            ),
            id=make.attribute(str, name="ID"),
            fixed=make.element(str, init=False),
            optional=make.element(str | None, default=None),
        )

        with self.assertRaises(ParserError) as xml:
            XmlParser().from_string("<TypeA><given>a</given></TypeA>", TypeA)

        with self.assertRaises(ParserError) as obj:
            DictDecoder().decode({"given": "a"}, TypeA)

        expected = (
            "Missing text, element Price, element items, element a or b, "
            "attribute ID in TypeA"
        )
        self.assertEqual(expected, str(xml.exception))
        self.assertEqual(expected, str(obj.exception))

    def test_reject_missing_keeps_other_errors(self) -> None:
        TypeA = make.model("TypeA", x=make.element(int))
        config = ParserConfig(class_factory=mock.Mock(side_effect=TypeError("a")))
        with self.assertRaisesRegex(TypeError, "^a$"):
            XmlParser(config=config).from_string("<TypeA><x>1</x></TypeA>", TypeA)

        with self.assertRaisesRegex(ParserError, "^a$"):
            DictDecoder(config=config).decode({"x": 1}, TypeA)

    def test_parse_var_with_error(self) -> None:
        TypeA = make.model("TypeA", x=int)
        meta = XmlMetaFactory.create(clazz=TypeA, qname="foo")
        var = XmlVarFactory.create("fixed", default="a")
        config = ParserConfig()

        with warnings.catch_warnings(record=True) as w:
            result = ParserUtils.parse_var(meta, var, config, "a", types=[int, float])

        expected = (
            "Failed to convert value for `TypeA.fixed`\n"
            "  `a` is not a valid `int | float`"
        )
        self.assertEqual("a", result)
        self.assertEqual(expected, str(w[-1].message))

        config.fail_on_converter_warnings = True
        with self.assertRaises(ParserError) as cm:
            ParserUtils.parse_var(meta, var, config, "a", types=[int, float])

        self.assertEqual(expected, str(cm.exception))
