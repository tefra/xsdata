import io
import tempfile
from pathlib import Path
from unittest.case import TestCase

from lxml import etree

from tests import fixtures_dir
from tests.fixtures.python.books import books
from tests.fixtures.xsd.books import BookForm, Books
from tests.formats.dataclass.parsers.handlers.cases import EventHandlerCases
from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.handlers import LxmlEventHandler


def write_xinclude(folder: str, content: str, text: str = "") -> Path:
    path = Path(folder).joinpath("main.xml")
    path.with_name("br.xml").write_text(content)
    path.write_text(
        '<p xmlns:xi="http://www.w3.org/2001/XInclude">'
        f'{text}<xi:include href="br.xml"/></p>'
    )
    return path


class LxmlEventHandlerTests(EventHandlerCases, TestCase):
    handler = LxmlEventHandler

    def test_parse_with_element_or_tree(self) -> None:
        path = fixtures_dir.joinpath("xsd/books/books.xml")
        tree = etree.parse(str(path))

        result = self.parser.parse(tree, Books)
        self.assertEqual(books, result)

        tree = etree.parse(str(path))
        result = self.parser.parse(tree.find(".//book"), BookForm)
        self.assertEqual(books.book[0], result)

    def test_parse_adds_no_line_to_errors_without_one(self) -> None:
        sources = {
            "built tree": etree.fromstring("<books/>"),
            "line over the limit": etree.fromstring(
                "<books" + "\n" * 70000 + "><foo/></books>"
            ),
        }
        sources["built tree"].append(etree.Element("foo"))
        for name, source in sources.items():
            with self.subTest(name=name):
                with self.assertRaises(ParserError) as cm:
                    self.parser.parse(source, Books)

                self.assertFalse(hasattr(cm.exception, "__notes__"))

    def test_parse_with_xinclude(self) -> None:
        path = fixtures_dir.joinpath("xsd/books/xinclude/books-xinclude.xml")
        ns_map = {"brk": "urn:books", "xi": "http://www.w3.org/2001/XInclude"}

        self.parser.config.process_xinclude = True
        self.assertEqual(books, self.parser.from_path(path, Books))
        self.assertEqual(ns_map, self.parser.ns_map)

        with path.open(encoding="utf-8") as fp:
            self.assertEqual(books, self.parser.parse(fp, Books))

    def test_parse_with_xinclude_from_memory(self) -> None:
        path = fixtures_dir.joinpath("xsd/books/xinclude/books-xinclude.xml")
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

            with self.assertRaisesRegex(ParserError, "Entity 'xxe' not defined"):
                self.parser.from_string(xml, Books)

            self.parser.config.resolve_entities = True
            result = self.parser.from_string(xml, Books)
            self.assertEqual("leaked", result.book[0].title)

    def test_parse_with_external_entities_in_xinclude(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp).joinpath("secret.txt").write_text("leaked")
            path = write_xinclude(
                tmp, '<!DOCTYPE br [<!ENTITY xxe SYSTEM "secret.txt">]><br>&xxe;</br>'
            )
            self.parser.config.process_xinclude = True
            with self.assertRaises(ParserError):
                self.parser.from_path(path, self.Paragraph)

            self.parser.config.resolve_entities = True
            result = self.parser.from_path(path, self.Paragraph)
            self.assertEqual("leaked", result.content[0].text)

    def test_parse_with_external_parameter_entities(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dtd = Path(tmp).joinpath("secret.dtd")
            dtd.write_text('<!ENTITY xxe "leaked">')
            xml = f'<!DOCTYPE p [<!ENTITY % a SYSTEM "{dtd.as_uri()}">%a;]><p>&xxe;</p>'
            with self.assertRaises(ParserError):
                self.parser.from_string(xml, self.Paragraph)

    def test_parse_with_comments_and_processing_instructions(self) -> None:
        xml = "<p>a<!-- b -->c<?d e?>f<br/>g<?h?>i<!-- j -->k</p>"
        parser = XmlParser(handler=LxmlEventHandler)
        xinclude = XmlParser(
            handler=LxmlEventHandler, config=ParserConfig(process_xinclude=True)
        )
        results = {
            "string": parser.from_string(xml, self.Paragraph),
            "tree": parser.parse(
                etree.ElementTree(etree.fromstring(xml)), self.Paragraph
            ),
            "element": parser.parse(etree.fromstring(xml), self.Paragraph),
            "xinclude": xinclude.from_string(xml, self.Paragraph),
        }

        for source, result in results.items():
            with self.subTest(source=source):
                text, br = result.content
                self.assertEqual("acf", text)
                self.assertEqual("gik", br.tail)

    def test_parse_with_huge_tree(self) -> None:
        size = 10_000_001
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xinclude(tmp, f"<br>{'b' * size}</br>", "a" * size)
            with self.assertRaises(ParserError):
                self.parser.from_path(path, self.Paragraph)

            self.parser.config.huge_tree = True
            self.parser.config.process_xinclude = True
            for recover in (False, True):
                with self.subTest(recover=recover):
                    self.parser.config.recover = recover
                    text, br = self.parser.from_path(path, self.Paragraph).content
                    self.assertEqual((size, size), (len(text), len(br.text)))

            self.parser.config.process_xinclude = False
            result = self.parser.from_string(f"<p>{'a' * size}</p>", self.Paragraph)
            self.assertEqual(size, len(result.content[0]))

    def test_parse_with_recover(self) -> None:
        self.parser.config.recover = True
        xml = "<p>a & b"
        expected = self.Paragraph(content=["a  b"])

        self.assertEqual(expected, self.parser.from_string(xml, self.Paragraph))
        self.assertEqual(
            [expected],
            list(self.parser.iterparse(io.StringIO(xml), self.Paragraph, "p")),
        )

        self.parser.config.process_xinclude = True
        self.assertEqual(expected, self.parser.from_string(xml, self.Paragraph))

    def test_parse_with_recover_and_xinclude(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xinclude(tmp, "<br>a & b</br>")
            self.parser.config.process_xinclude = True
            with self.assertRaisesRegex(ParserError, "br.xml, line 1"):
                self.parser.from_path(path, self.Paragraph)

            self.parser.config.recover = True
            result = self.parser.from_path(path, self.Paragraph)
            self.assertEqual("a  b", result.content[0].text)
