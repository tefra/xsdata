import tempfile
from pathlib import Path
from unittest.case import TestCase

from lxml import etree

from tests import fixtures_dir
from tests.fixtures.books import BookForm, Books
from tests.fixtures.books.fixtures import books, events, events_default_ns
from tests.fixtures.models import Paragraph
from xsdata.exceptions import ParserError, XmlHandlerError
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.parsers.bases import RecordParser
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.handlers import LxmlEventHandler


class LxmlEventHandlerTests(TestCase):
    def setUp(self) -> None:
        self.parser = RecordParser(handler=LxmlEventHandler)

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

    def test_parse_with_element_or_tree(self) -> None:
        path = fixtures_dir.joinpath("books/books.xml")
        tree = etree.parse(str(path))

        result = self.parser.parse(tree, Books)
        self.assertEqual(books, result)

        tree = etree.parse(str(path))
        result = self.parser.parse(tree.find(".//book"), BookForm)
        self.assertEqual(books.book[0], result)

    def test_parse_with_xinclude(self) -> None:
        path = fixtures_dir.joinpath("books/books-xinclude.xml")
        ns_map = {"brk": "urn:books", "xi": "http://www.w3.org/2001/XInclude"}

        self.parser.config.process_xinclude = True
        self.assertEqual(books, self.parser.from_path(path, Books))
        self.assertEqual(ns_map, self.parser.ns_map)

    def test_parse_with_xinclude_from_memory(self) -> None:
        path = fixtures_dir.joinpath("books/books-xinclude.xml")
        ns_map = {"brk": "urn:books", "xi": "http://www.w3.org/2001/XInclude"}

        self.parser.config.process_xinclude = True
        self.parser.config.base_url = path.as_uri()
        self.assertEqual(books, self.parser.from_bytes(path.read_bytes(), Books))
        self.assertEqual(ns_map, self.parser.ns_map)

    def test_parse_with_external_entities(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            secret = Path(tmp).joinpath("secret.txt")
            secret.write_text("leaked")
            xml = (
                f'<!DOCTYPE books [<!ENTITY xxe SYSTEM "{secret.as_uri()}">]>'
                '<brk:books xmlns:brk="urn:books"><book id="bk001">'
                "<author>Hightower, Kim</author><title>&xxe;</title>"
                "<genre>Fiction</genre><price>44.95</price>"
                "<pub_date>2000-10-01</pub_date><review>Nothing</review>"
                "</book></brk:books>"
            )

            result = self.parser.from_string(xml, Books)
            self.assertEqual("", result.book[0].title)

            self.parser.config.resolve_entities = True
            result = self.parser.from_string(xml, Books)
            self.assertEqual("leaked", result.book[0].title)

    def test_parse_context_with_unhandled_event(self) -> None:
        handler = LxmlEventHandler(clazz=Books, parser=self.parser)

        with self.assertRaises(XmlHandlerError) as cm:
            handler.process_context([("reverse", "")], {})

        self.assertEqual("Unhandled event: `reverse`.", str(cm.exception))

    def test_parse_context_without_events(self) -> None:
        handler = LxmlEventHandler(parser=self.parser, clazz=Books)

        self.assertIsNone(handler.process_context([], {}))

    def test_parse_with_xml_syntax_error(self) -> None:
        with self.assertRaises(ParserError):
            self.parser.from_string("<", Books)

    def test_parse_with_tail_split_between_chunks(self) -> None:
        # The parser reads up to 32 KB at a time, the chunk ends at "the wh"
        text = "a" * (32768 - len("<p><split/>the wh"))
        xml = f"<p>{text}<split/>the whole tail</p>"
        obj = XmlParser(handler=LxmlEventHandler).from_string(xml, Paragraph)

        self.assertEqual("the whole tail", obj.content[1].tail)

    def test_parse_with_comments_and_processing_instructions(self) -> None:
        xml = "<p>a<!-- b -->c<?d e?>f<br/>g<?h?>i<!-- j -->k</p>"
        parser = XmlParser(handler=LxmlEventHandler)
        xinclude = XmlParser(
            handler=LxmlEventHandler, config=ParserConfig(process_xinclude=True)
        )
        results = {
            "string": parser.from_string(xml, Paragraph),
            "tree": parser.parse(etree.ElementTree(etree.fromstring(xml)), Paragraph),
            "element": parser.parse(etree.fromstring(xml), Paragraph),
            "xinclude": xinclude.from_string(xml, Paragraph),
        }

        for source, result in results.items():
            with self.subTest(source=source):
                text, br = result.content
                self.assertEqual("acf", text)
                self.assertEqual("gik", br.tail)
