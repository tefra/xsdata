from collections.abc import Generator
from dataclasses import dataclass, field, make_dataclass
from enum import StrEnum
from io import StringIO
from unittest import TestCase
from xml.etree.ElementTree import QName
from xml.sax import ContentHandler
from xml.sax.saxutils import XMLGenerator

from tests.fixtures.books import BookForm
from tests.fixtures.datatypes import Telephone
from tests.fixtures.models import AttrsType, Paragraph, SequentialType, Span, TypeA
from xsdata.exceptions import SerializerError, XmlContextError, XmlWriterError
from xsdata.formats.dataclass.models.elements import XmlType
from xsdata.formats.dataclass.models.generics import AnyElement, DerivedElement
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.serializers.config import SerializerConfig
from xsdata.formats.dataclass.serializers.mixins import (
    EventGenerator,
    PrefixedName,
    XmlWriter,
)
from xsdata.models.datatype import XmlDate
from xsdata.models.enums import DataType, QNames
from xsdata.utils.testing import XmlVarFactory

# Default values for BookForm required fields
BOOK_DEFAULTS = {
    "author": "Test Author",
    "title": "Test Title",
    "genre": "Fiction",
    "price": 9.99,
    "pub_date": XmlDate(2020, 1, 1),
    "review": "Test review",
}


class XmlWriterImpl(XmlWriter):
    def build_handler(self) -> ContentHandler:
        return XMLGenerator(
            self.output,
            encoding="UTF-8",
            short_empty_elements=True,
        )


class XmlWriterTests(TestCase):
    def setUp(self) -> None:
        super().setUp()

        output = StringIO()
        config = SerializerConfig()
        self.writer = XmlWriterImpl(output=output, config=config, ns_map={})

    def test_write(self) -> None:
        events = iter(
            [
                ("start", "{http://www.w3.org/1999/xhtml}p"),
                ("attr", "class", "section"),
                ("data", "total:"),
                ("data", 105.22),
                ("start", "{http://www.w3.org/1999/xhtml}br"),
                ("end", "{http://www.w3.org/1999/xhtml}br"),
                ("end", "{http://www.w3.org/1999/xhtml}p"),
            ]
        )

        self.writer.write(events)

        lines = self.writer.output.getvalue().splitlines()

        self.assertEqual(2, len(lines))
        self.assertEqual('<?xml version="1.0" encoding="UTF-8"?>', lines[0])
        self.assertEqual(
            (
                '<xhtml:p xmlns:xhtml="http://www.w3.org/1999/xhtml" class="section">'
                "total:<xhtml:br/>105.22</xhtml:p>"
            ),
            lines[1],
        )

    def test_convert_with_schema_location(self) -> None:
        self.writer.config.schema_location = "foo bar"
        events = iter(
            [
                ("start", "root"),
                ("end", "root"),
            ]
        )

        self.writer.write(events)

        lines = self.writer.output.getvalue().splitlines()
        self.assertEqual(
            (
                '<root xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
                'xsi:schemaLocation="foo bar"/>'
            ),
            lines[1],
        )

    def test_convert_with_no_namespace_schema_location(self) -> None:
        self.writer.config.no_namespace_schema_location = "foo.xsd"
        events = iter(
            [
                ("start", "root"),
                ("end", "root"),
            ]
        )

        self.writer.write(events)

        lines = self.writer.output.getvalue().splitlines()
        self.assertEqual(
            (
                '<root xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
                'xsi:noNamespaceSchemaLocation="foo.xsd"/>'
            ),
            lines[1],
        )

    def test_convert_with_unhandled_event_raises_exception(self) -> None:
        events = iter([("reverse", "p")])

        with self.assertRaises(XmlWriterError) as cm:
            self.writer.write(events)

        self.assertEqual("Unhandled event: `reverse`", str(cm.exception))

    def test_convert_removes_xsi_nil_if_necessary(self) -> None:
        events = iter(
            [
                ("start", "root"),
                ("start", "a"),
                ("attr", QNames.XSI_NIL, "true"),
                ("end", "a"),
                ("start", "a"),
                ("attr", QNames.XSI_NIL, "true"),
                ("data", "0"),
                ("end", "a"),
                ("start", "a"),
                ("attr", QNames.XSI_NIL, "true"),
                ("data", ""),
                ("end", "a"),
                ("start", "a"),
                ("attr", QNames.XSI_NIL, "true"),
                ("data", None),
                ("end", "a"),
                ("start", "a"),
                ("attr", QNames.XSI_NIL, "true"),
                ("data", [""]),
                ("end", "a"),
                ("start", "a"),
                ("attr", QNames.XSI_NIL, "true"),
                ("data", []),
                ("end", "a"),
                ("end", "root"),
            ]
        )
        self.writer.write(events)

        lines = self.writer.output.getvalue().splitlines()
        expected = (
            "<root>"
            '<a xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:nil="true"/>'
            "<a>0</a>"
            "<a/>"
            '<a xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:nil="true"/>'
            "<a/>"
            '<a xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:nil="true"/>'
            "</root>"
        )

        self.assertEqual(expected, lines[1])

    def test_convert_resets_default_namespace_for_unqualified_elements(self) -> None:
        events = iter(
            [
                ("start", "{a}a"),
                ("start", "b"),
                ("data", "foo"),
                ("start", "b"),
                ("end", "{a}a"),
            ]
        )

        self.writer.ns_map = {None: "a"}
        self.writer.write(events)
        lines = self.writer.output.getvalue().splitlines()
        self.assertEqual('<a xmlns="a"><b xmlns="">foo<b/>', lines[1])

    def test_add_attribute(self) -> None:
        with self.assertRaises(XmlWriterError) as cm:
            self.writer.add_attribute("foo", "bar")

        self.assertEqual("Empty pending tag.", str(cm.exception))

        self.writer.start_tag("a")
        self.writer.add_attribute("a", "bar")
        self.writer.add_attribute("b", True)
        self.writer.add_attribute("c", "{")
        self.writer.add_attribute("d", "{a}b")
        self.writer.add_attribute("À30", "e")
        self.writer.add_attribute("a·b", "f")
        self.writer.add_attribute(QNames.XSI_TYPE, str(DataType.STRING))

        expected = {
            (None, "a"): "bar",
            (None, "b"): "true",
            (None, "c"): "{",
            (None, "d"): "{a}b",
            (None, "À30"): "e",
            (None, "a·b"): "f",
            ("http://www.w3.org/2001/XMLSchema-instance", "type"): "xs:string",
        }

        self.assertEqual(expected, self.writer.attrs)

    def test_add_attribute_raises_for_invalid_name(self) -> None:
        self.writer.start_tag("a")
        with self.assertRaises(XmlWriterError) as cm:
            self.writer.add_attribute('x"><XInclude href="/etc/passwd"/><a y="', "v")

        self.assertIn("Invalid attribute name", str(cm.exception))

    def test_is_xsi_type(self) -> None:
        self.assertFalse(self.writer.is_xsi_type("key", 1))
        self.assertFalse(self.writer.is_xsi_type(QNames.XSI_TYPE, 1))
        self.assertFalse(self.writer.is_xsi_type(QNames.XSI_TYPE, "a"))
        self.assertTrue(self.writer.is_xsi_type(QNames.XSI_TYPE, "{b}a"))
        self.assertFalse(self.writer.is_xsi_type("type", "{b}a"))
        self.assertTrue(self.writer.is_xsi_type("type", str(DataType.STRING)))


class EventGeneratorTests(TestCase):
    def setUp(self) -> None:
        self.generator = EventGenerator()

    def test_with_primitive_wrapper(self) -> None:
        @dataclass
        class PrimitiveWrapper:
            primitive_list: list[str] = field(
                metadata={
                    "wrapper": "PrimitiveList",
                    "type": "Element",
                    "name": "Value",
                }
            )

        obj = PrimitiveWrapper(primitive_list=["Value 1", "Value 2"])
        events = self.generator.generate(obj)
        expected = [
            ("start", "PrimitiveWrapper"),
            ("start", "PrimitiveList"),
            ("start", "Value"),
            ("data", "Value 1"),
            ("end", "Value"),
            ("start", "Value"),
            ("data", "Value 2"),
            ("end", "Value"),
            ("end", "PrimitiveList"),
            ("end", "PrimitiveWrapper"),
        ]
        self.assertEqual(expected, list(events))

    def test_with_wrapper_element(self) -> None:
        @dataclass
        class ElementObject:
            content: str = field(metadata={"type": "Element"})

        @dataclass
        class ElementWrapper:
            elements: list[ElementObject] = field(
                metadata={"wrapper": "Elements", "type": "Element", "name": "Object"}
            )

        obj = ElementWrapper(
            elements=[ElementObject(content="Hello"), ElementObject(content="World")]
        )
        events = self.generator.generate(obj)
        expected = [
            ("start", "ElementWrapper"),
            ("start", "Elements"),
            ("start", "Object"),
            ("start", "content"),
            ("data", "Hello"),
            ("end", "content"),
            ("end", "Object"),
            ("start", "Object"),
            ("start", "content"),
            ("data", "World"),
            ("end", "content"),
            ("end", "Object"),
            ("end", "Elements"),
            ("end", "ElementWrapper"),
        ]
        self.assertEqual(expected, list(events))

    def test_with_wrapper_namespace(self) -> None:
        @dataclass
        class NamespaceWrapper:
            items: list[str] = field(
                metadata={
                    "wrapper": "Items",
                    "type": "Element",
                    "name": "item",
                    "namespace": "ns",
                }
            )

        obj = NamespaceWrapper(items=["a", "b"])
        events = self.generator.generate(obj)
        expected = [
            ("start", "NamespaceWrapper"),
            ("start", "{ns}Items"),
            ("start", "{ns}item"),
            ("data", "a"),
            ("end", "{ns}item"),
            ("start", "{ns}item"),
            ("data", "b"),
            ("end", "{ns}item"),
            ("end", "{ns}Items"),
            ("end", "NamespaceWrapper"),
        ]

        self.assertEqual(expected, list(events))

    def test_with_derived_element(self) -> None:
        book = BookForm(**BOOK_DEFAULTS, id="123")
        obj = DerivedElement(qname="item", value=book)

        result = self.generator.generate(obj)
        expected = [
            ("start", "item"),
            ("attr", "id", "123"),
            ("attr", "lang", "en"),
            ("attr", QNames.XSI_TYPE, "{urn:books}BookForm"),
            ("start", "author"),
            ("data", "Test Author"),
            ("end", "author"),
            ("start", "title"),
            ("data", "Test Title"),
            ("end", "title"),
            ("start", "genre"),
            ("data", "Fiction"),
            ("end", "genre"),
            ("start", "price"),
            ("data", "9.99"),
            ("end", "price"),
            ("start", "pub_date"),
            ("data", "2020-01-01"),
            ("end", "pub_date"),
            ("start", "review"),
            ("data", "Test review"),
            ("end", "review"),
            ("end", "item"),
        ]
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

        obj = DerivedElement(qname="{urn:books}BookForm", value=book)
        result = self.generator.generate(obj)
        expected = [
            ("start", "{urn:books}BookForm"),
            ("attr", "id", "123"),
            ("attr", "lang", "en"),
            ("start", "author"),
            ("data", "Test Author"),
            ("end", "author"),
            ("start", "title"),
            ("data", "Test Title"),
            ("end", "title"),
            ("start", "genre"),
            ("data", "Fiction"),
            ("end", "genre"),
            ("start", "price"),
            ("data", "9.99"),
            ("end", "price"),
            ("start", "pub_date"),
            ("data", "2020-01-01"),
            ("end", "pub_date"),
            ("start", "review"),
            ("data", "Test review"),
            ("end", "review"),
            ("end", "{urn:books}BookForm"),
        ]
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_with_dataclass(self) -> None:
        book = BookForm(
            author="Test Author",
            title="Misterioso: A Crime Novel",
            genre="Fiction",
            price=19.5,
            pub_date=XmlDate(2020, 1, 1),
            review="Test review",
            id="123",
        )
        result = self.generator.generate(book)
        expected = [
            ("start", "BookForm"),
            ("attr", "id", "123"),
            ("attr", "lang", "en"),
            ("start", "author"),
            ("data", "Test Author"),
            ("end", "author"),
            ("start", "title"),
            ("data", "Misterioso: A Crime Novel"),
            ("end", "title"),
            ("start", "genre"),
            ("data", "Fiction"),
            ("end", "genre"),
            ("start", "price"),
            ("data", "19.5"),
            ("end", "price"),
            ("start", "pub_date"),
            ("data", "2020-01-01"),
            ("end", "pub_date"),
            ("start", "review"),
            ("data", "Test review"),
            ("end", "review"),
            ("end", "BookForm"),
        ]
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_dataclass_can_overwrite_params(self) -> None:
        book = BookForm(
            author="Test Author",
            title="Misterioso: A Crime Novel",
            genre="Fiction",
            price=19.5,
            pub_date=XmlDate(2020, 1, 1),
            review="Test review",
            id="123",
        )
        result = self.generator.convert_dataclass(
            book, "xsdata", "book", True, "foo:book"
        )
        expected = [
            ("start", "book"),
            ("attr", "id", "123"),
            ("attr", "lang", "en"),
            ("attr", QNames.XSI_TYPE, "foo:book"),
            ("attr", QNames.XSI_NIL, "true"),
            ("start", "author"),
            ("data", "Test Author"),
            ("end", "author"),
            ("start", "title"),
            ("data", "Misterioso: A Crime Novel"),
            ("end", "title"),
            ("start", "genre"),
            ("data", "Fiction"),
            ("end", "genre"),
            ("start", "price"),
            ("data", "19.5"),
            ("end", "price"),
            ("start", "pub_date"),
            ("data", "2020-01-01"),
            ("end", "pub_date"),
            ("start", "review"),
            ("data", "Test review"),
            ("end", "review"),
            ("end", "book"),
        ]
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_dataclass_with_empty_content_in_nillable_field(self) -> None:
        obj = AttrsType(index=1, attrs={})
        result = self.generator.convert_dataclass(obj, qname="a", nillable=True)
        expected = [
            ("start", "a"),
            ("attr", "index", "1"),
            ("attr", "fixed", "ignored"),
            ("end", "a"),
        ]
        self.assertEqual(expected, list(result))

    def test_convert_dataclass_with_no_dataclass(self) -> None:
        with self.assertRaises(XmlContextError) as cm:
            next(self.generator.convert_dataclass(1))
        self.assertEqual("Type '<class 'int'>' is not a dataclass.", str(cm.exception))

    def test_convert_mixed_content(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.WILDCARD, name="a", mixed=True)
        book = BookForm(**BOOK_DEFAULTS, id="123")
        ebook = DerivedElement("ebook", BookForm(**BOOK_DEFAULTS, id="123"))
        value = ["te", "xt", AnyElement(qname="br"), book, ebook, "ta", "il"]
        result = self.generator.convert_value(value, var, "xsdata")
        expected = [
            ("data", "text"),
            ("start", "br"),
            ("data", None),
            ("end", "br"),
            ("start", "{xsdata}BookForm"),
            ("attr", "id", "123"),
            ("attr", "lang", "en"),
            ("start", "author"),
            ("data", "Test Author"),
            ("end", "author"),
            ("start", "title"),
            ("data", "Test Title"),
            ("end", "title"),
            ("start", "genre"),
            ("data", "Fiction"),
            ("end", "genre"),
            ("start", "price"),
            ("data", "9.99"),
            ("end", "price"),
            ("start", "pub_date"),
            ("data", "2020-01-01"),
            ("end", "pub_date"),
            ("start", "review"),
            ("data", "Test review"),
            ("end", "review"),
            ("end", "{xsdata}BookForm"),
            ("start", "ebook"),
            ("attr", "id", "123"),
            ("attr", "lang", "en"),
            ("attr", QNames.XSI_TYPE, QName("{urn:books}BookForm")),
            ("start", "author"),
            ("data", "Test Author"),
            ("end", "author"),
            ("start", "title"),
            ("data", "Test Title"),
            ("end", "title"),
            ("start", "genre"),
            ("data", "Fiction"),
            ("end", "genre"),
            ("start", "price"),
            ("data", "9.99"),
            ("end", "price"),
            ("start", "pub_date"),
            ("data", "2020-01-01"),
            ("end", "pub_date"),
            ("start", "review"),
            ("data", "Test review"),
            ("end", "review"),
            ("end", "ebook"),
            ("data", "tail"),
        ]

        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_mixed_content_with_element_var(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.ELEMENT, name="a", mixed=True)
        value = ["b", "c", AnyElement(qname="d", children=["e", "f"])]
        result = self.generator.convert_value(value, var, "xsdata")
        expected = [
            ("start", "a"),
            ("data", "b"),
            ("end", "a"),
            ("start", "a"),
            ("data", "c"),
            ("end", "a"),
            ("start", "d"),
            ("data", None),
            ("start", "a"),
            ("data", "e"),
            ("end", "a"),
            ("start", "a"),
            ("data", "f"),
            ("end", "a"),
            ("end", "d"),
        ]

        self.assertEqual(expected, list(result))

    def test_convert_data(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.TEXT, name="a")
        expected = [("data", "123")]

        result = self.generator.convert_value("123", var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_tokens(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            local_name="a",
            tokens_factory=list,
            nillable=False,
        )

        result = self.generator.convert_value(None, var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertListEqual([], list(result))

        result = self.generator.convert_value([], var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertListEqual([], list(result))

        expected = [
            ("start", "a"),
            ("attr", "{http://www.w3.org/2001/XMLSchema-instance}nil", "true"),
            ("data", []),
            ("end", "a"),
        ]
        var.required = True
        result = self.generator.convert_value([], var, "xsdata")
        self.assertListEqual([expected[0], *expected[2:]], list(result))

        var.nillable = True
        result = self.generator.convert_value([], var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertListEqual(expected, list(result))

        expected = [("start", "a"), ("data", ["1", QName("{a}b"), "3"]), ("end", "a")]
        result = self.generator.convert_value([1, QName("{a}b"), 3], var, "xsdata")
        self.assertEqual(expected, list(result))

        expected = [
            ("start", "a"),
            ("data", ["1", "2", "3"]),
            ("end", "a"),
            ("start", "a"),
            ("data", ["4", "5", "6"]),
            ("end", "a"),
        ]

        result = self.generator.convert_value([[1, 2, 3], [4, 5, 6]], var, "xsdata")
        self.assertEqual(expected, list(result))

        expected = [
            ("start", "a"),
            ("attr", QNames.XSI_NIL, "true"),
            ("data", None),
            ("end", "a"),
            ("start", "a"),
            ("data", ["1"]),
            ("end", "a"),
        ]
        result = self.generator.convert_value([None, [1]], var, "xsdata")
        self.assertEqual(expected, list(result))

        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT, name="a", factory=list, tokens_factory=list
        )
        expected = [("start", "a"), ("data", []), ("end", "a")]
        result = self.generator.convert_value([], var, "xsdata")
        self.assertEqual(expected, list(result))
        self.assertEqual([], list(self.generator.convert_value(None, var, "xsdata")))

        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT, name="a", tokens=True, nillable=True
        )
        expected = [
            ("start", "a"),
            ("attr", QNames.XSI_NIL, "true"),
            ("data", []),
            ("end", "a"),
        ]

        result = self.generator.convert_value([], var, "xsdata")
        self.assertEqual(expected, list(result))

    def test_convert_any_type_with_primitive(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.WILDCARD, name="a")
        expected = [("data", "str")]

        result = self.generator.convert_value("str", var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_any_type_with_primitive_element(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.ELEMENT, name="a", types=(object,))
        expected = [
            ("start", "a"),
            ("data", "str"),
            ("end", "a"),
        ]

        result = self.generator.convert_value("str", var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_any_type_with_any_element(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.WILDCARD, name="a")
        value = AnyElement(
            qname="a",
            text="b",
            tail="c",
            attributes={"d": 1, "e": 2},
            children=[
                "f",
                AnyElement(text="g", children=[AnyElement(qname="h"), "i", "j"]),
                "k",
            ],
        )
        expected = [
            ("start", "a"),
            ("attr", "d", 1),
            ("attr", "e", 2),
            ("data", "bf"),
            ("data", "g"),
            ("start", "h"),
            ("data", None),
            ("end", "h"),
            ("data", "ij"),
            ("data", "k"),
            ("end", "a"),
            ("data", "c"),
        ]

        result = self.generator.convert_value(value, var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_any_type_with_derived_element_primitive(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.WILDCARD, name="a")
        value = DerivedElement(qname="a", value=1)
        expected = [
            ("start", "a"),
            ("attr", QNames.XSI_TYPE, QName(str(DataType.SHORT))),
            ("data", 1),
            ("end", "a"),
        ]

        result = self.generator.convert_value(value, var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_any_type_with_derived_element_dataclass(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.WILDCARD, name="a")
        value = DerivedElement(
            qname="a",
            value=BookForm(
                author="Test Author",
                title="def",
                genre="Fiction",
                price=9.99,
                pub_date=XmlDate(2020, 1, 1),
                review="Test review",
            ),
            type="{urn:books}BookForm",
        )
        expected = [
            ("start", "a"),
            ("attr", "lang", "en"),
            ("attr", QNames.XSI_TYPE, QName("{urn:books}BookForm")),
            ("start", "author"),
            ("data", "Test Author"),
            ("end", "author"),
            ("start", "title"),
            ("data", "def"),
            ("end", "title"),
            ("start", "genre"),
            ("data", "Fiction"),
            ("end", "genre"),
            ("start", "price"),
            ("data", "9.99"),
            ("end", "price"),
            ("start", "pub_date"),
            ("data", "2020-01-01"),
            ("end", "pub_date"),
            ("start", "review"),
            ("data", "Test review"),
            ("end", "review"),
            ("end", "a"),
        ]

        result = self.generator.convert_value(value, var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_xsi_type(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="a",
            types=(BookForm,),
        )
        value = BookForm(**BOOK_DEFAULTS, id="123")
        expected = [
            ("start", "a"),
            ("attr", "id", "123"),
            ("attr", "lang", "en"),
            ("start", "author"),
            ("data", "Test Author"),
            ("end", "author"),
            ("start", "title"),
            ("data", "Test Title"),
            ("end", "title"),
            ("start", "genre"),
            ("data", "Fiction"),
            ("end", "genre"),
            ("start", "price"),
            ("data", "9.99"),
            ("end", "price"),
            ("start", "pub_date"),
            ("data", "2020-01-01"),
            ("end", "pub_date"),
            ("start", "review"),
            ("data", "Test review"),
            ("end", "review"),
            ("end", "a"),
        ]

        result = self.generator.convert_value(value, var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_xsi_type_with_derived_class(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="a",
            types=(BookForm,),
        )
        eBookClass = make_dataclass("eBook", [], bases=(BookForm,))
        ebook = eBookClass(**BOOK_DEFAULTS, id="123")
        expected = [
            ("start", "a"),
            ("attr", "id", "123"),
            ("attr", "lang", "en"),
            ("attr", QNames.XSI_TYPE, QName("eBook")),
            ("start", "author"),
            ("data", "Test Author"),
            ("end", "author"),
            ("start", "title"),
            ("data", "Test Title"),
            ("end", "title"),
            ("start", "genre"),
            ("data", "Fiction"),
            ("end", "genre"),
            ("start", "price"),
            ("data", "9.99"),
            ("end", "price"),
            ("start", "pub_date"),
            ("data", "2020-01-01"),
            ("end", "pub_date"),
            ("start", "review"),
            ("data", "Test review"),
            ("end", "review"),
            ("end", "a"),
        ]

        result = self.generator.convert_value(ebook, var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_xsi_type_with_illegal_derived_class(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="a",
            types=(BookForm,),
        )
        value = TypeA(1)

        with self.assertRaises(SerializerError) as cm:
            list(self.generator.convert_value(value, var, "xsdata"))

        self.assertEqual("TypeA is not derived from BookForm", str(cm.exception))

    def test_convert_element(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.ELEMENT, name="a")
        expected = [
            ("start", "a"),
            ("data", "123"),
            ("end", "a"),
        ]

        result = self.generator.convert_value("123", var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_element_with_nillable_true(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.ELEMENT, name="a", nillable=True)
        expected = [
            ("start", "a"),
            ("attr", QNames.XSI_NIL, "true"),
            ("data", None),
            ("end", "a"),
        ]

        result = self.generator.convert_value(None, var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_element_with_any_type_var(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="a",
            types=(object,),
            any_type=True,
        )
        expected = [
            ("start", "a"),
            ("attr", QNames.XSI_TYPE, QName(str(DataType.SHORT))),
            ("data", "123"),
            ("end", "a"),
        ]

        result = self.generator.convert_value(123, var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_element_with_any_type_var_ignore_xs_string(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="a",
            types=(object,),
            any_type=True,
        )
        expected = [
            ("start", "a"),
            ("data", ""),
            ("end", "a"),
        ]
        result = self.generator.convert_value("", var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

        expected = [
            ("start", "a"),
            ("data", "123"),
            ("end", "a"),
        ]
        result = self.generator.convert_value("123", var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_choice_with_derived_primitive_value(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENTS,
            name="compound",
            elements={
                "a": XmlVarFactory.create(
                    xml_type=XmlType.ELEMENT, name="a", types=(int,)
                )
            },
        )
        value = DerivedElement(qname="a", value=1)
        expected = [
            ("start", "a"),
            ("data", "1"),
            ("end", "a"),
        ]

        result = self.generator.convert_value(value, var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_choice_with_derived_dataclass(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENTS,
            name="compound",
            elements={
                "a": XmlVarFactory.create(
                    xml_type=XmlType.ELEMENT, name="a", types=(SequentialType,)
                )
            },
        )
        value = DerivedElement(qname="a", value=SequentialType("foo"))
        expected = [
            ("start", "a"),
            ("attr", "a0", "foo"),
            ("start", "{xsdata}x6"),
            ("attr", "{http://www.w3.org/2001/XMLSchema-instance}nil", "true"),
            ("data", None),
            ("end", "{xsdata}x6"),
            ("end", "a"),
        ]

        result = self.generator.convert_value(value, var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_choice_with_generic_object(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENTS,
            name="compound",
            elements={
                "a": XmlVarFactory.create(
                    xml_type=XmlType.ELEMENT, name="a", types=(int,)
                )
            },
        )
        value = AnyElement(qname="a", text="1")
        expected = [
            ("start", "a"),
            ("data", "1"),
            ("end", "a"),
        ]

        result = self.generator.convert_value(value, var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_choice_with_raw_value(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENTS,
            name="compound",
            factory=list,
            elements={
                "a": XmlVarFactory.create(
                    xml_type=XmlType.ELEMENT, name="a", types=(int,)
                ),
                "b": XmlVarFactory.create(
                    xml_type=XmlType.ELEMENT,
                    name="b",
                    types=(int,),
                    tokens_factory=list,
                ),
            },
        )
        expected = [
            ("start", "a"),
            ("data", "1"),
            ("end", "a"),
            ("start", "b"),
            ("data", ["1", "2"]),
            ("end", "b"),
        ]

        result = self.generator.convert_value([1, [1, 2]], var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

        expected = [("start", "b"), ("data", []), ("end", "b")]
        result = self.generator.convert_value([[]], var, "xsdata")
        self.assertEqual(expected, list(result))

        var.elements["c"] = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT, name="c", types=(str,)
        )
        expected = [("start", "c"), ("data", "1"), ("end", "c")]
        result = self.generator.convert_value(["1"], var, "xsdata")
        self.assertEqual(expected, list(result))

        var.list_element = False
        expected = [("start", "b"), ("data", ["1", "2"]), ("end", "b")]
        result = self.generator.convert_value([1, 2], var, "xsdata")
        self.assertEqual(expected, list(result))

    def test_convert_choice_when_no_matching_choice_exists_but_value_is_model(
        self,
    ) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENTS,
            name="compound",
            elements={
                "a": XmlVarFactory.create(
                    xml_type=XmlType.WILDCARD, name="a", types=(object,)
                )
            },
        )

        eBookClass = make_dataclass("eBook", [], bases=(BookForm,))
        ebook = eBookClass(**BOOK_DEFAULTS)
        expected = [
            ("start", "eBook"),
            ("attr", "lang", "en"),
            ("start", "author"),
            ("data", "Test Author"),
            ("end", "author"),
            ("start", "title"),
            ("data", "Test Title"),
            ("end", "title"),
            ("start", "genre"),
            ("data", "Fiction"),
            ("end", "genre"),
            ("start", "price"),
            ("data", "9.99"),
            ("end", "price"),
            ("start", "pub_date"),
            ("data", "2020-01-01"),
            ("end", "pub_date"),
            ("start", "review"),
            ("data", "Test review"),
            ("end", "review"),
            ("end", "eBook"),
        ]

        result = self.generator.convert_value(ebook, var, None)
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_convert_choice_when_no_matching_choice_exists(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENTS,
            name="compound",
            elements={
                "a": XmlVarFactory.create(
                    xml_type=XmlType.ELEMENT, name="a", types=(float,)
                )
            },
        )

        with self.assertRaises(SerializerError) as cm:
            result = self.generator.convert_value(1, var, "xsdata")
            next(result)

        msg = "XmlElements undefined choice: `compound` for `<class 'int'>`"
        self.assertEqual(msg, str(cm.exception))

    def test_convert_value_with_list_value(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.ELEMENT, name="a", factory=list)
        value = [True, False]
        expected = [
            ("start", "a"),
            ("data", "true"),
            ("end", "a"),
            ("start", "a"),
            ("data", "false"),
            ("end", "a"),
        ]

        result = self.generator.convert_value(value, var, "xsdata")
        self.assertIsInstance(result, Generator)
        self.assertEqual(expected, list(result))

    def test_next_value(self) -> None:
        obj = SequentialType(x0=1, x1=[2, 3, 4, None], x2=[6, 7], x3=[9], x4=10)
        meta = self.generator.context.build(SequentialType)
        x0 = meta.text
        x1 = next(meta.find_children("x1"))
        x2 = next(meta.find_children("x2"))
        x3 = next(meta.find_children("x3"))
        x4 = next(meta.find_children("x4"))
        x6 = next(meta.find_children("x6"))

        actual = self.generator.next_value(obj, meta)
        expected = [
            (x0, 1),
            (x1, 2),
            (x2, 6),
            (x1, 3),
            (x2, 7),
            (x1, 4),
            (x3, 9),
            (x4, 10),
            (x6, None),
        ]

        self.assertIsInstance(actual, Generator)
        self.assertEqual(expected, list(actual))

    def test_next_value_with_nillable_tokens_lists(self) -> None:
        cls = make_dataclass(
            "NillableTokens",
            [
                (
                    "x",
                    list[list[int] | None],
                    field(
                        default_factory=list,
                        metadata={"type": "Element", "tokens": True, "nillable": True},
                    ),
                )
            ],
        )
        meta = self.generator.context.build(cls)
        var = next(meta.find_children("x"))

        self.assertEqual([], list(self.generator.next_value(cls([]), meta)))
        self.assertEqual(
            [(var, [[]])], list(self.generator.next_value(cls([[]]), meta))
        )

    def test_next_value_with_sequential_compound_field(self) -> None:
        cls = make_dataclass(
            "SequentialCompound",
            [
                (
                    "a",
                    list[str],
                    field(metadata={"type": "Element", "sequence": 1}),
                ),
                (
                    "choice",
                    list[list[str] | int | None],
                    field(
                        metadata={
                            "type": "Elements",
                            "sequence": 1,
                            "choices": (
                                {"name": "b", "type": int, "nillable": True},
                                {"name": "c", "type": list[str], "tokens": True},
                            ),
                        },
                    ),
                ),
            ],
        )
        meta = self.generator.context.build(cls)
        a = next(meta.find_children("a"))
        choice = meta.choices[0]
        obj = cls(["x", "y", "z"], [1, None, ["2", "3"]])

        self.assertEqual(
            [
                (a, "x"),
                (choice, [1]),
                (a, "y"),
                (choice, [None]),
                (a, "z"),
                (choice, [["2", "3"]]),
            ],
            list(self.generator.next_value(obj, meta)),
        )

    def test_encode_any_attribute(self) -> None:
        for value in ("{urn:x}a", "{urn:x-y}a", "{http://x.y/z#}a"):
            actual = self.generator.encode_any_attribute(value)
            self.assertIsInstance(actual, PrefixedName)

        for value in ("a", "{", "{a}b", "{urn:x}a/b", "{urn:x y}a", "{urn:x}", 1):
            self.assertIs(value, self.generator.encode_any_attribute(value))

    def test_next_attribute(self) -> None:
        obj = SequentialType(a0="foo", a1={"b": "c", "d": "e"})
        meta = self.generator.context.build(SequentialType)

        actual = self.generator.next_attribute(obj, meta, False, None, False)
        expected = [
            ("a0", "foo"),
            ("b", "c"),
            ("d", "e"),
        ]

        self.assertIsInstance(actual, Generator)
        self.assertEqual(expected, list(actual))

        actual = self.generator.next_attribute(obj, meta, True, "xs:bool", False)
        expected.extend(
            [
                (QNames.XSI_TYPE, "xs:bool"),
                (QNames.XSI_NIL, "true"),
            ]
        )
        self.assertEqual(expected, list(actual))

        meta.attributes["a0"].required = False
        meta.attributes["a0"].default = "foo"
        actual = self.generator.next_attribute(obj, meta, False, None, True)
        expected = [
            ("b", "c"),
            ("d", "e"),
        ]

        self.assertIsInstance(actual, Generator)
        self.assertEqual(expected, list(actual))

        obj.a0 = []
        actual = self.generator.next_attribute(obj, meta, False, None, False)
        self.assertEqual(expected, list(actual))

        meta.attributes["a0"].required = True
        actual = self.generator.next_attribute(obj, meta, False, None, False)
        expected.insert(0, ("a0", ""))
        self.assertEqual(expected, list(actual))

    def test_with_mixed_content(self) -> None:
        obj = Paragraph()
        obj.content.append(AnyElement(qname="b", text="Mr."))
        obj.content.append(Span("chris"))
        obj.content.append("!")

        result = self.generator.generate(obj)
        expected = [
            ("start", "p"),
            ("start", "b"),
            ("data", "Mr."),
            ("end", "b"),
            ("start", "span"),
            ("data", "chris"),
            ("end", "span"),
            ("data", "!"),
            ("end", "p"),
        ]
        self.assertEqual(expected, list(result))

        obj = Paragraph()
        obj.content.append("Hi ")
        obj.content.append(AnyElement(qname="b", text="Mr."))
        obj.content.append(Span("chris"))
        obj.content.append("!")
        result = self.generator.generate(obj)
        expected = [
            ("start", "p"),
            ("data", "Hi "),
            ("start", "b"),
            ("data", "Mr."),
            ("end", "b"),
            ("start", "span"),
            ("data", "chris"),
            ("end", "span"),
            ("data", "!"),
            ("end", "p"),
        ]
        self.assertEqual(expected, list(result))

    def test_encode_primitive_with_namedtuple(self) -> None:
        var = XmlVarFactory.create(types=(Telephone,))
        actual = XmlSerializer.encode_primitive(Telephone(30, 234, 56783), var)
        self.assertEqual("30-234-56783", actual)

    def test_encode_primitive_with_str_enum(self) -> None:
        color = StrEnum("Color", {"RED": "red"})
        var = XmlVarFactory.create(types=(color,))
        actual = XmlSerializer.encode_primitive(color.RED, var)

        self.assertIs(str, type(actual))
        self.assertEqual("red", actual)
