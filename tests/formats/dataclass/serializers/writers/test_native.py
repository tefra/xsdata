from dataclasses import dataclass, field, make_dataclass
from unittest import TestCase

from tests import fixtures_dir
from tests.fixtures.books.fixtures import books
from xsdata.formats.dataclass.models.generics import AnyElement
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.serializers.config import SerializerConfig
from xsdata.formats.dataclass.serializers.writers import LxmlEventWriter, XmlEventWriter


class XmlEventWriterTests(TestCase):
    def setUp(self) -> None:
        config = SerializerConfig(indent="  ")
        self.serializer = XmlSerializer(config=config, writer=XmlEventWriter)

    def test_render(self) -> None:
        actual = self.serializer.render(books)
        expected = fixtures_dir.joinpath("books/books_auto_ns.xml").read_text()
        self.assertEqual(expected, actual)

    def test_render_with_provided_namespaces(self) -> None:
        actual = self.serializer.render(books, {"brk": "urn:books"})
        expected = fixtures_dir.joinpath("books/books.xml").read_text()
        self.assertEqual(expected, actual)

    def test_render_with_default_namespace_prefix(self) -> None:
        actual = self.serializer.render(books, {None: "urn:books"})
        expected = fixtures_dir.joinpath("books/books_default_ns.xml").read_text()
        self.assertEqual(expected, actual)

    def test_default_namespace_does_not_apply_to_attributes(self) -> None:
        @dataclass
        class Title:
            lang: str = field(metadata={"type": "Attribute", "namespace": "urn:lang"})

        @dataclass
        class Book:
            class Meta:
                namespace = "urn:books"

            code: str = field(metadata={"type": "Attribute"})
            book_code: str = field(
                metadata={"type": "Attribute", "namespace": "urn:books", "name": "code"}
            )
            title: Title = field(metadata={"type": "Element", "namespace": "urn:title"})

        book = Book(code="local", book_code="qualified", title=Title(lang="en"))
        for prefix in ("ns0", "ns2", "ns3"):
            with self.subTest(prefix=prefix):
                actual = self.serializer.render(
                    book, {None: "urn:books", prefix: "urn:lang"}
                )
                self.assertEqual(book, XmlParser().from_string(actual, Book))

    def test_render_mixed_content(self) -> None:
        @dataclass
        class Bold:
            class Meta:
                name = "b"

            value: str = field(metadata={"type": "Text"})

        @dataclass
        class Paragraph:
            class Meta:
                name = "p"

            content: list[object] = field(metadata={"type": "Wildcard", "mixed": True})

        self.serializer.config.xml_declaration = False
        obj = Paragraph(content=["Hello ", Bold("bold"), " world", Bold("x")])
        actual = self.serializer.render(obj)
        expected = "<p>Hello <b>bold</b> world<b>x</b>\n</p>\n"
        self.assertEqual(expected, actual)

    def test_render_text_in_order(self) -> None:
        @dataclass
        class Paragraph:
            class Meta:
                name = "p"

            content: list[object] = field(metadata={"type": "Wildcard", "mixed": True})

        self.serializer.config.indent = None
        self.serializer.config.xml_declaration = False
        child = AnyElement(qname="e", children=["u", AnyElement(qname="f"), "v"])
        obj = Paragraph(content=["a", "b", child])
        actual = self.serializer.render(obj)
        self.assertEqual("<p>ab<e>u<f/>v</e></p>", actual)

    def test_carriage_returns_are_preserved(self) -> None:
        @dataclass
        class Paragraph:
            class Meta:
                name = "p"

            content: list[object] = field(metadata={"type": "Wildcard", "mixed": True})

        self.serializer.config.xml_declaration = False
        child = AnyElement(qname="any-child", text="\r<", tail="c\r\n")
        obj = Paragraph(content=["a\r\nb\r", child])
        actual = self.serializer.render(obj)
        self.assertEqual(
            "<p>a&#13;\nb&#13;<any-child>&#13;&lt;</any-child>c&#13;\n</p>\n", actual
        )
        self.assertEqual(obj, XmlParser().from_string(actual, Paragraph))

        self.serializer.writer = LxmlEventWriter
        self.assertEqual(actual, self.serializer.render(obj))

    def test_encoding(self) -> None:
        self.serializer.config.encoding = "ISO-8859-1"
        x = make_dataclass("x", [("value", str)])
        obj = x("á, é, í, ó")
        actual = self.serializer.render(obj)
        expected = '<?xml version="1.0" encoding="ISO-8859-1"?>\n<x>á, é, í, ó</x>\n'
        self.assertEqual(expected, actual)

    def test_declaration_disabled(self) -> None:
        self.serializer.config.xml_declaration = False
        actual = self.serializer.render(books, {None: "urn:books"})
        expected = fixtures_dir.joinpath("books/books_default_ns.xml").read_text()
        _xml_declaration, expected = expected.split("\n", 1)

        self.assertEqual(expected, actual)

    def test_no_indent(self) -> None:
        self.serializer.config.indent = None
        actual = self.serializer.render(books)
        expected = fixtures_dir.joinpath("books/books_auto_ns.xml").read_text()

        _, actual = actual.split("\n", 1)
        _, expected = expected.split("\n", 1)
        self.assertEqual(expected.replace("  ", "").replace("\n", ""), actual)
