import sys
from dataclasses import dataclass, field
from unittest.case import TestCase
from xml import etree
from xml.etree.ElementTree import QName

import pytest

from tests import fixtures_dir
from tests.fixtures.books import BookForm, Books
from tests.fixtures.books.fixtures import books, events, events_default_ns
from tests.fixtures.models import Paragraph
from xsdata.exceptions import ParserError, XmlHandlerError
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.parsers.bases import RecordParser
from xsdata.formats.dataclass.parsers.handlers import XmlEventHandler
from xsdata.formats.dataclass.parsers.handlers.native import get_base_url
from xsdata.formats.dataclass.parsers.tree import TreeParser


class XmlEventHandlerTests(TestCase):
    def setUp(self) -> None:
        self.parser = RecordParser(handler=XmlEventHandler)

    def test_parse(self) -> None:
        path = fixtures_dir.joinpath("books/books.xml")
        self.assertEqual(books, self.parser.from_path(path, Books))
        self.assertEqual({"brk": "urn:books"}, self.parser.ns_map)
        self.assertEqual(events, self.parser.events)

    def test_parse_with_default_ns(self) -> None:
        path = fixtures_dir.joinpath("books/books_default_ns.xml")
        self.assertEqual(books, self.parser.from_path(path, Books))
        self.assertEqual({None: "urn:books"}, self.parser.ns_map)
        self.assertEqual(events_default_ns, self.parser.events)

    def test_parse_with_ns_on_wrapper(self) -> None:
        @dataclass
        class Root:
            item: list[QName] = field(
                default_factory=list, metadata={"type": "Element", "wrapper": "items"}
            )

        xml = (
            '<Root xmlns:p="old">'
            '<items xmlns:p="new"><item>p:a</item></items>'
            "<items><item>p:a</item></items>"
            "</Root>"
        )
        actual = XmlParser(handler=XmlEventHandler).from_string(xml, Root)
        self.assertEqual([QName("new", "a"), QName("old", "a")], actual.item)

    def test_parse_with_ns_inside_union(self) -> None:
        @dataclass
        class Inner:
            name: QName | None = field(default=None, metadata={"type": "Element"})

        @dataclass
        class First:
            inner: Inner | None = field(default=None, metadata={"type": "Element"})

        @dataclass
        class Root:
            item: First | int | None = field(default=None, metadata={"type": "Element"})

        xml = (
            '<Root xmlns:p="old">'
            '<item><inner xmlns:p="new"><name>p:a</name></inner></item>'
            "</Root>"
        )
        actual = XmlParser(handler=XmlEventHandler).from_string(xml, Root)
        self.assertEqual(First(Inner(QName("new", "a"))), actual.item)

    def test_parse_context_with_unhandled_event(self) -> None:
        context = [("reverse", None)]
        handler = XmlEventHandler(parser=self.parser, clazz=Books)

        with self.assertRaises(XmlHandlerError) as cm:
            handler.process_context(context, {})

        self.assertEqual("Unhandled event: `reverse`.", str(cm.exception))

    def test_parse_context_without_events(self) -> None:
        handler = XmlEventHandler(parser=self.parser, clazz=Books)

        self.assertIsNone(handler.process_context([], {}))

    def test_parse_with_xml_syntax_error(self) -> None:
        with self.assertRaises(ParserError):
            self.parser.from_string("<", Books)

    def test_parse_rejects_elements_deeper_than_256(self) -> None:
        parser = TreeParser(handler=XmlEventHandler)
        xml = "<node>" * 256 + "</node>" * 256
        parser.from_string(xml)

        xml = "<node>" * 257 + "</node>" * 257
        with self.assertRaises(ParserError) as cm:
            parser.from_string(xml)

        self.assertEqual("Maximum element depth of 256 exceeded", str(cm.exception))

    def test_parse_with_element_or_tree(self) -> None:
        path = fixtures_dir.joinpath("books/books.xml")
        tree = etree.ElementTree.parse(str(path))

        result = self.parser.parse(tree, Books)
        self.assertEqual(books, result)

        tree = etree.ElementTree.parse(str(path))
        result = self.parser.parse(tree.find(".//book"), BookForm)
        self.assertEqual(books.book[0], result)

    @pytest.mark.skipif(sys.platform == "win32", reason="urljoin + path sep")
    def test_parse_with_xinclude(self) -> None:
        path = fixtures_dir.joinpath("books/books-xinclude.xml")
        ns_map = {"ns0": "urn:books"}

        self.parser.config.process_xinclude = True
        self.assertEqual(books, self.parser.parse(str(path), Books))
        self.assertEqual(ns_map, self.parser.ns_map)

    @pytest.mark.skipif(sys.platform == "win32", reason="urljoin + path sep")
    def test_parse_with_xinclude_from_memory(self) -> None:
        path = fixtures_dir.joinpath("books/books-xinclude.xml")
        ns_map = {"ns0": "urn:books"}

        self.parser.config.process_xinclude = True
        self.parser.config.base_url = str(path)
        self.assertEqual(books, self.parser.from_string(path.read_text(), Books))
        self.assertEqual(ns_map, self.parser.ns_map)

    def test_parse_with_tail_split_between_chunks(self) -> None:
        # The parser reads up to 32 KB at a time, the chunk ends at "the wh"
        text = "a" * (32768 - len("<p><split/>the wh"))
        xml = f"<p>{text}<split/>the whole tail</p>"
        obj = XmlParser(handler=XmlEventHandler).from_string(xml, Paragraph)

        self.assertEqual("the whole tail", obj.content[1].tail)

    def test_get_base_url(self) -> None:
        self.assertIsNone(get_base_url(None, None))
        self.assertIsNone(get_base_url(None, None))
        self.assertEqual("config/", get_base_url("config/", "/tmp/foo.xml"))
