import io
import sys
from unittest.case import TestCase
from xml import etree

import pytest

from tests import fixtures_dir
from tests.fixtures.books import BookForm, Books
from tests.fixtures.books.fixtures import books
from tests.formats.dataclass.parsers.handlers.cases import EventHandlerCases
from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.parsers.handlers import XmlEventHandler
from xsdata.formats.dataclass.parsers.handlers.native import get_base_url
from xsdata.formats.dataclass.parsers.tree import TreeParser


class XmlEventHandlerTests(EventHandlerCases, TestCase):
    handler = XmlEventHandler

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

    def test_parse_adds_line_to_errors_of_streams(self) -> None:
        class Pipe(io.BytesIO):
            def seekable(self) -> bool:
                return False

        xml = b"<books>\n<foo/></books>"
        offset = io.BytesIO(b"\n\n" + xml)
        offset.seek(2)
        sources = {
            "offset": (offset, ["line 2"]),
            "text": (io.StringIO(xml.decode()), ["line 2"]),
            "pipe": (Pipe(xml), []),
        }
        for name, (source, notes) in sources.items():
            with self.subTest(name=name):
                with self.assertRaises(ParserError) as cm:
                    self.parser.parse(source, Books)

                self.assertEqual(notes, getattr(cm.exception, "__notes__", []))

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

    def test_get_base_url(self) -> None:
        self.assertIsNone(get_base_url(None, None))
        self.assertEqual("config/", get_base_url("config/", "/tmp/foo.xml"))
