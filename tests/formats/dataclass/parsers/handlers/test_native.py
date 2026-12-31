import contextlib
import io
import os
import tempfile
from pathlib import Path
from typing import Any
from unittest.case import TestCase
from xml import etree

from tests import fixtures_dir
from tests.fixtures.python.books import books
from tests.fixtures.xsd.books import BookForm, Books
from tests.formats.dataclass.parsers.handlers.cases import EventHandlerCases
from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.parsers.handlers import XmlEventHandler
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

    def test_parse_rejects_unsupported_encodings(self) -> None:
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        included = Path(tmp).resolve().joinpath("a.xml")
        xi = "http://www.w3.org/2001/XInclude"
        main = f'<a><i:include xmlns:i="{xi}" href="{included.as_uri()}"/></a>'.encode()

        for encoding in ("GB2312", "unknown"):
            broken = f'<?xml version="1.0" encoding="{encoding}"?><books/>'.encode()
            included.write_bytes(broken)
            for xml, xinclude in ((broken, False), (broken, True), (main, True)):
                self.parser.config.process_xinclude = xinclude
                with (
                    self.subTest(xml=xml, xinclude=xinclude),
                    self.assertRaisesRegex(ParserError, "encoding"),
                ):
                    self.parser.from_bytes(xml, Books)

    def test_parse_with_element_or_tree(self) -> None:
        path = fixtures_dir.joinpath("xsd/books/books.xml")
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

    def test_parse_with_xinclude(self) -> None:
        path = fixtures_dir.joinpath("xsd/books/xinclude/books-xinclude.xml")
        ns_map = {"ns0": "urn:books"}

        self.parser.config.process_xinclude = True
        self.assertEqual(books, self.parser.parse(str(path), Books))
        self.assertEqual(ns_map, self.parser.ns_map)

    def test_parse_with_xinclude_from_memory(self) -> None:
        path = fixtures_dir.joinpath("xsd/books/xinclude/books-xinclude.xml")
        ns_map = {"ns0": "urn:books"}

        self.parser.config.process_xinclude = True
        self.parser.config.base_url = str(path)
        self.assertEqual(books, self.parser.from_string(path.read_text(), Books))
        self.assertEqual(ns_map, self.parser.ns_map)

    def test_parse_with_relative_xinclude(self) -> None:
        template = '<a xmlns:xi="http://www.w3.org/2001/XInclude">{}</a>'
        files = {
            "a#b/main.xml": '<xi:include href="../my%20dir/nested.xml"/>',
            "my dir/nested.xml": '<xi:include href="leaf.xml"/>',
            "my dir/leaf.xml": "right",
            "cwd/leaf.xml": "wrong",
        }
        parser = TreeParser(handler=XmlEventHandler)
        parser.config.process_xinclude = True

        def leaf(source: Any) -> str | None:
            return parser.parse(source).children[0].children[0].text

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for name, content in files.items():
                path = root.joinpath(name)
                path.parent.mkdir(exist_ok=True)
                path.write_text(template.format(content))

            main = root.joinpath("a#b/main.xml")
            relative = "../a#b/main.xml"
            with contextlib.chdir(root.joinpath("cwd")):
                for source in (str(main), main, relative, Path(relative)):
                    with self.subTest(source=source):
                        self.assertEqual("right", leaf(source))

                descriptor = os.open(main, os.O_RDONLY)
                for file in (main, relative, os.fsencode(main), descriptor):
                    with self.subTest(file=file), open(file, "rb") as fp:
                        self.assertEqual("right", leaf(fp))

                for base_url in (None, main.as_uri(), relative, "../a#b/"):
                    with self.subTest(base_url=base_url):
                        parser.config.base_url = base_url
                        self.assertEqual("right", leaf(io.BytesIO(main.read_bytes())))
