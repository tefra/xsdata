import sys
import unittest
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum, IntEnum, StrEnum
from typing import Any
from xml.etree.ElementTree import QName

import pytest

from tests.fixtures.datatypes import Telephone
from xsdata.exceptions import ConverterError
from xsdata.formats.converter import Converter, ProxyConverter, converter
from xsdata.models.datatype import XmlDate, XmlDuration, XmlPeriod
from xsdata.models.enums import UseType


class ConverterFactoryTests(unittest.TestCase):
    def test_deserialize(self) -> None:
        with self.assertRaises(ConverterError) as cm:
            converter.deserialize("a", [int])

        self.assertEqual("`a` is not a valid `int`", str(cm.exception))

        self.assertFalse(converter.deserialize("false", [int, bool]))
        self.assertEqual(1, converter.deserialize("1", [int, bool]))

    def test_serialize(self) -> None:
        self.assertEqual(None, converter.serialize(None))
        self.assertEqual("1", converter.serialize(1))
        self.assertEqual("1 2 3", converter.serialize([1, "2", 3]))
        self.assertEqual("1 2 3", converter.serialize((1, "2", 3)))
        self.assertEqual("2020-01-02", converter.serialize(XmlDate(2020, 1, 2)))
        self.assertEqual(None, converter.serialize(None))
        self.assertEqual("1", converter.serialize(1))
        self.assertEqual("1.5", converter.serialize(1.5))
        self.assertEqual("true", converter.serialize(True))
        self.assertEqual("optional", converter.serialize(UseType.OPTIONAL))
        self.assertEqual("0.0000000877683", converter.serialize(Decimal("8.77683E-8")))
        self.assertEqual("8.77683E-08", converter.serialize(float("8.77683E-8")))

    def test_serialize_tokens_skips_none(self) -> None:
        class MaybeEnum(Enum):
            NONE = None
            ONE = 1

        self.assertEqual("1 3", converter.serialize([1, None, 3]))
        self.assertEqual("1.5", converter.serialize((None, 1.5)))
        self.assertEqual("", converter.serialize([None]))
        self.assertEqual("1", converter.serialize([MaybeEnum.ONE, MaybeEnum.NONE]))
        self.assertEqual("", converter.serialize([MaybeEnum.NONE]))

    def test_test(self) -> None:
        self.assertTrue(converter.test("1", [int]))
        self.assertTrue(converter.test("1", [float]))
        self.assertFalse(converter.test("1", [float], strict=True))
        self.assertFalse(converter.test(None, [int]))

        self.assertFalse(converter.test("a", [int]))
        self.assertTrue(converter.test("01", [int]))
        self.assertFalse(converter.test("01", [int], strict=True))
        self.assertTrue(converter.test("1", [int]))

        self.assertTrue(converter.test("0", [float]))
        self.assertFalse(converter.test("0", [float], strict=True))

        self.assertTrue(converter.test("INF", [float], strict=True))
        self.assertTrue(converter.test("inf", [float], strict=True))
        self.assertTrue(converter.test("+INF", [float], strict=True))
        self.assertTrue(converter.test("+inf", [float], strict=True))
        self.assertTrue(converter.test("-INF", [float], strict=True))
        self.assertTrue(converter.test("-inf", [float], strict=True))
        self.assertTrue(converter.test("NAN", [float], strict=True))
        self.assertTrue(converter.test("NaN", [float], strict=True))
        self.assertTrue(converter.test("nan", [float], strict=True))
        self.assertTrue(converter.test("-NAN", [float], strict=True))

        self.assertTrue(converter.test(".0", [float]))
        self.assertFalse(converter.test(".0", [float], strict=True))
        self.assertTrue(converter.test("1.0", [float]))

    def test_unknown_converter(self) -> None:
        class A:
            pass

        with self.assertRaises(ConverterError) as cm:
            converter.serialize(A())

        self.assertEqual(
            f"No converter registered for `{A.__qualname__}`", str(cm.exception)
        )

    def test_type_converter_with_unregistered_base(self) -> None:
        class Base(int):
            pass

        class Child(Base):
            pass

        self.assertIs(converter.type_converter(int), converter.type_converter(Child))

    def test_type_converter_with_mixin_enums(self) -> None:
        class Color(StrEnum):
            RED = "red"

        class Level(IntEnum):
            ONE = 1

        self.assertIs(Color.RED, converter.deserialize(" red ", [Color]))
        self.assertIs(Level.ONE, converter.deserialize("1", [Level]))
        self.assertEqual("red", converter.serialize(Color.RED))
        self.assertEqual("1", converter.serialize(Level.ONE))

        with self.assertRaises(ConverterError):
            converter.deserialize("blue", [Color])

    def test_register_converter(self) -> None:
        class MinusOneInt(int):
            pass

        class MinusOneIntConverter(Converter):
            def deserialize(self, value: str, **kwargs: Any) -> Any:
                return int(value) - 1

            def serialize(self, value: Any, **kwargs: Any) -> str:
                return str(value)

        self.assertEqual(1, converter.deserialize("1", [MinusOneInt]))

        converter.register_converter(MinusOneInt, MinusOneIntConverter())
        self.assertEqual(1, converter.deserialize("2", [MinusOneInt]))
        self.assertEqual(2, converter.deserialize("3", [MinusOneInt]))
        self.assertEqual("3", converter.serialize(MinusOneInt("3")))
        converter.unregister_converter(MinusOneInt)

    def test_register_converter_with_lambda(self) -> None:
        class MinusOneInt(int):
            pass

        converter.register_converter(MinusOneInt, lambda x: int(x) - 1)
        self.assertEqual(1, converter.deserialize("2", [MinusOneInt]))
        self.assertEqual(2, converter.deserialize("3", [MinusOneInt]))
        converter.unregister_converter(MinusOneInt)


class StrConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(str)

    def test_deserialize(self) -> None:
        self.assertEqual("a", self.converter.deserialize("a"))
        self.assertEqual("1", self.converter.deserialize(1))

    def test_serialize(self) -> None:
        self.assertEqual("a", self.converter.serialize("a"))
        self.assertEqual("1", self.converter.serialize(1))


class StringConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(str)

    def test_deserialize(self) -> None:
        string = "foo"
        self.assertIs(string, self.converter.deserialize(string))
        self.assertEqual("1", self.converter.deserialize(1))

    def test_serialize(self) -> None:
        string = "foo"
        self.assertIs(string, self.converter.serialize(string))
        self.assertEqual("1", self.converter.serialize(1))


class BoolConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(bool)

    def test_deserialize(self) -> None:
        for invalid in ("True", "False", 1, 0):
            with self.assertRaises(ConverterError):
                self.converter.deserialize(invalid)

        self.assertTrue(self.converter.deserialize("true"))
        self.assertTrue(self.converter.deserialize("1"))
        self.assertFalse(self.converter.deserialize("false"))
        self.assertFalse(self.converter.deserialize("0"))
        self.assertTrue(self.converter.deserialize(True))
        self.assertFalse(self.converter.deserialize(False))

    def test_serialize(self) -> None:
        self.assertEqual("true", self.converter.serialize(True))
        self.assertEqual("false", self.converter.serialize(False))


class IntConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(int)

    def test_deserialize(self) -> None:
        with self.assertRaises(ConverterError):
            self.converter.deserialize("a")

        self.assertEqual(2, self.converter.deserialize("2"))
        self.assertEqual(2, self.converter.deserialize("+2"))
        self.assertEqual(-2, self.converter.deserialize("-2"))

    def test_deserialize_with_python_only_forms(self) -> None:
        for value in ("1_000", "\u0661\u0662", "\uff11"):
            for data_type in (int, float, Decimal):
                with self.subTest(value=value, data_type=data_type):
                    with self.assertRaises(ConverterError):
                        converter.deserialize(value, [data_type])

                    actual = converter.deserialize(value, [data_type, str])
                    self.assertEqual(value, actual)

    def test_serialize(self) -> None:
        self.assertEqual("2", self.converter.serialize(2))


class FloatConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(float)

    def test_deserialize(self) -> None:
        with self.assertRaises(ConverterError):
            self.converter.deserialize("a")

        self.assertEqual(2.0, self.converter.deserialize("2"))
        self.assertEqual(2.1, self.converter.deserialize("2.1"))

    def test_serialize(self) -> None:
        self.assertEqual("2.1", self.converter.serialize(2.1))
        self.assertEqual("INF", self.converter.serialize(float("inf")))
        self.assertEqual("INF", self.converter.serialize(float("+inf")))
        self.assertEqual("-INF", self.converter.serialize(float("-inf")))
        self.assertEqual("NaN", self.converter.serialize(float("nan")))
        self.assertEqual("8.77683E-08", self.converter.serialize(float("8.77683E-8")))

    def test_serialize_float_subclass(self) -> None:
        class CustomFloat(float):
            def __repr__(self) -> str:
                return f"CustomFloat({float.__repr__(self)})"

        self.assertEqual("1.23456", converter.serialize(CustomFloat(1.23456)))
        self.assertEqual("1E20", converter.serialize(CustomFloat(1e20)))
        self.assertEqual("8.77683E-08", converter.serialize(CustomFloat(8.77683e-8)))
        self.assertEqual("INF", converter.serialize(CustomFloat("inf")))
        self.assertEqual("-INF", converter.serialize(CustomFloat("-inf")))
        self.assertEqual("NaN", converter.serialize(CustomFloat("nan")))


class BytesConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(bytes)

    def test_serialize_with_base16_format(self) -> None:
        inputs = [
            ("312d\n322d33", "312D322D33"),
            ("312D \t322D33", "312D322D33"),
        ]

        for actual, expected in inputs:
            obj = self.converter.deserialize(actual, format="base16")
            output = self.converter.serialize(obj, format="base16")

            self.assertIsInstance(obj, bytes)
            self.assertEqual(b"1-2-3", obj)
            self.assertEqual(expected, output)

    def test_serialize_with_base64_format(self) -> None:
        obj = self.converter.deserialize("MS0yLTM=", format="base64")
        output = self.converter.serialize(obj, format="base64")

        self.assertIsInstance(obj, bytes)
        self.assertEqual(b"1-2-3", obj)
        self.assertEqual("MS0yLTM=", output)

    def test_serialize_raises_exception(self) -> None:
        with self.assertRaises(ConverterError) as cm:
            self.converter.deserialize(1, format="foo")

        self.assertEqual("Input value must be 'str' got 'int'", str(cm.exception))

        with self.assertRaises(ConverterError):
            self.converter.deserialize("aaa", format="base16")

        with self.assertRaises(ConverterError):
            self.converter.deserialize("AA~AA", format="base64")

    def test_unknown_formats(self) -> None:
        with self.assertRaises(ConverterError):
            self.converter.serialize("foo")

        with self.assertRaises(ConverterError) as cm:
            self.converter.serialize("foo", format="foo")

        self.assertEqual("Unknown format 'foo'", str(cm.exception))

        with self.assertRaises(ConverterError):
            self.converter.deserialize("foo")

        with self.assertRaises(ConverterError):
            self.converter.deserialize("foo", format="foo")


class DecimalConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(Decimal)

    def test_deserialize(self) -> None:
        with self.assertRaises(ConverterError):
            self.converter.deserialize("a")

        self.assertEqual(Decimal(1), self.converter.deserialize("1"))

    def test_serialize(self) -> None:
        self.assertEqual("2.1", self.converter.serialize(Decimal("2.1")))
        self.assertEqual("INF", self.converter.serialize(Decimal("inf")))
        self.assertEqual("INF", self.converter.serialize(Decimal("+inf")))
        self.assertEqual("-INF", self.converter.serialize(Decimal("-inf")))
        self.assertEqual(
            "0.0000000877683", self.converter.serialize(Decimal("8.77683E-8"))
        )


class DateTimeConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(datetime)

    def test_converter(self) -> None:
        original = "21 June 2018 15:40"
        fmt = "%d %B %Y %H:%M"
        obj = self.converter.deserialize(original, format=fmt)

        self.assertEqual(datetime(2018, 6, 21, 15, 40), obj)
        self.assertEqual(original, self.converter.serialize(obj, format=fmt))

    def test_serialize_raises_exception(self) -> None:
        with self.assertRaises(ConverterError):
            self.converter.serialize(datetime(2018, 6, 21, 15, 40))

        with self.assertRaises(ConverterError):
            self.converter.serialize(1, format="")

    def test_deserialize_raises_exception(self) -> None:
        with self.assertRaises(ConverterError):
            self.converter.deserialize("21 June 2018 15:40", format="%Y")

        with self.assertRaises(ConverterError):
            self.converter.deserialize(1, format="%Y")

        with self.assertRaises(ConverterError):
            self.converter.deserialize("21 June 2018 15:40")

        with self.assertRaises(ConverterError):
            self.converter.deserialize("21 June 2018 15:40", format="")


class DateConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(date)

    def test_converter(self) -> None:
        original = "21 June 2018"
        fmt = "%d %B %Y"
        obj = self.converter.deserialize(original, format=fmt)

        self.assertEqual(date(2018, 6, 21), obj)
        self.assertEqual(original, self.converter.serialize(obj, format=fmt))


class TimeConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(time)

    def test_converter(self) -> None:
        original = "1255"
        fmt = "%H%M"
        obj = self.converter.deserialize(original, format=fmt)

        self.assertEqual(time(12, 55), obj)
        self.assertEqual(original, self.converter.serialize(obj, format=fmt))


class QNameConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(QName)

    def test_deserialize(self) -> None:
        convert = self.converter.deserialize

        invalid = ["a:b", "", " ", "{a}1b", "{a} b", "{|}b", "a a"]

        for inv in invalid:
            with self.assertRaises(ConverterError):
                convert(inv)

        self.assertEqual(QName("{a}b"), convert("{a}b"))
        self.assertEqual(QName("{urn:a-b}c"), convert("{urn:a-b}c"))
        self.assertEqual(QName("a"), convert("a", ns_map={}))
        self.assertEqual(QName("aa", "b"), convert("a:b", ns_map={"a": "aa"}))

    def test_serialize(self) -> None:
        ns_map = {"c_prefix": "c"}
        convert = self.converter.serialize

        self.assertEqual("a", convert(QName("a"), ns_map=ns_map))
        self.assertEqual("a", convert(QName("a")))
        self.assertEqual("ns1:b", convert(QName("a", "b"), ns_map=ns_map))
        self.assertEqual("{a}b", convert(QName("a", "b")))
        self.assertEqual("c_prefix:c", convert(QName("c", "c"), ns_map=ns_map))
        self.assertEqual("{c}c", convert(QName("c", "c")))


class EnumA(Enum):
    A = QName("a", "b")
    B = Decimal("+inf")
    C = 2.1
    D = (2.1, "a")
    E = (2.1, "a", float("nan"))
    F = (2.1, "a", 2)
    G = "x y z"
    H = Telephone(1, 2, 3)
    J = (Telephone(1, 2, 3), Telephone(4, 5, 6))


class EnumConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(Enum)

    @pytest.mark.skipif(
        sys.version_info == (3, 11, 1, "final", 0),
        reason="https://github.com/python/cpython/issues/100098",
    )
    def test_deserialize(self) -> None:
        convert = self.converter.deserialize
        self.assertEqual(EnumA.C, convert("2.1", data_type=EnumA))
        self.assertEqual(EnumA.C, convert(2.1, data_type=EnumA))
        self.assertEqual(EnumA.E, convert(["2.1", "a", "NaN"], data_type=EnumA))
        self.assertEqual(EnumA.F, convert([2.1, "a", 2], data_type=EnumA))
        self.assertEqual(EnumA.D, convert("  2.1  a ", data_type=EnumA))
        self.assertEqual(EnumA.G, convert("  x \n y z ", data_type=EnumA))
        self.assertEqual(EnumA.H, convert("1-2-3", data_type=EnumA))
        self.assertEqual(EnumA.J, convert(("1-2-3", "4-5-6"), data_type=EnumA))

        with self.assertRaises(ConverterError) as cm:
            convert(["2.1", "a", "NaN"], data_type=int)

        self.assertEqual("'<class 'int'>' is not an enum", str(cm.exception))

        with self.assertRaises(ConverterError):
            convert("nope", data_type=EnumA)

    def test_deserialize_preserves_exact_string_values(self) -> None:
        class Code(Enum):
            SINGLE = "A B"
            DOUBLE = "A  B"
            PADDED = " A B "

        for member in Code:
            value = self.converter.serialize(member)
            self.assertIs(member, self.converter.deserialize(value, data_type=Code))

        self.assertIs(Code.SINGLE, self.converter.deserialize("A\tB", data_type=Code))

    def test_deserialize_with_empty_enum_falls_back_to_next_type(self) -> None:
        class Empty(Enum):
            pass

        self.assertEqual(42, converter.deserialize("42", [Empty, int]))

    def test_serialize(self) -> None:
        ns_map = {}
        self.assertEqual("ns0:b", self.converter.serialize(EnumA.A, ns_map=ns_map))
        self.assertEqual("INF", self.converter.serialize(EnumA.B))
        self.assertEqual("2.1", self.converter.serialize(EnumA.C))


class ProxyConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = ProxyConverter(lambda x: int(x))

    def test_deserialize(self) -> None:
        with self.assertRaises(ConverterError):
            self.converter.deserialize("a")

        self.assertEqual(1, self.converter.deserialize("1"))

    def test_serialize(self) -> None:
        self.assertEqual("1", self.converter.serialize(1))


class XmlDurationConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(XmlDuration)

    def test_deserialize(self) -> None:
        self.assertIsInstance(self.converter.deserialize("P20M"), XmlDuration)

        with self.assertRaises(ConverterError):
            self.converter.deserialize("P-20M")

    def test_serialize(self) -> None:
        actual = self.converter.serialize(XmlDuration("PT3S"))
        self.assertEqual("PT3S", actual)
        self.assertNotIsInstance(actual, XmlDuration)


class XmlPeriodConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.converter = converter.type_converter(XmlPeriod)

    def test_deserialize(self) -> None:
        self.assertIsInstance(self.converter.deserialize("---15Z"), XmlPeriod)

        with self.assertRaises(ConverterError):
            self.converter.deserialize("---1Z")

    def test_serialize(self) -> None:
        actual = self.converter.serialize(XmlPeriod("---15Z"))
        self.assertEqual("---15Z", actual)
        self.assertNotIsInstance(actual, XmlPeriod)
