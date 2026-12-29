import io
import tempfile
from dataclasses import dataclass, field
from xml.etree.ElementTree import QName

from tests import fixtures_dir
from tests.fixtures.books import Books
from tests.fixtures.books.fixtures import books, events, events_default_ns
from tests.fixtures.models import Paragraph
from tests.formats.dataclass.parsers.record import RecordParser
from xsdata.exceptions import ParserError, XmlHandlerError
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.mixins import XmlHandler


class EventHandlerCases:
    handler: type[XmlHandler]

    def setUp(self) -> None:
        self.parser = RecordParser(handler=self.handler)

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

    def test_parse_adds_line_to_errors(self) -> None:
        @dataclass
        class Item:
            id: int = field(metadata={"type": "Attribute"})
            name: str | None = field(default=None, metadata={"type": "Element"})

        @dataclass
        class Root:
            item: list[Item] = field(default_factory=list, metadata={"type": "Element"})

        item = '<item id="1">\n<name>a</name>\n</item>\n'
        cases = {
            "unknown root": ("<root/>", 1),
            "unknown element": (f"<Root>\n{item}<foo/>\n{item}</Root>", 5),
            "unknown nested element": (
                f'<Root>\n{item}<item id="1">\n<foo/></item></Root>',
                6,
            ),
            "missing attribute": (
                f"<Root>\n{item}<item>\n<name>a</name>\n</item>\n{item}</Root>",
                5,
            ),
            "missing attribute, last element": ("<Root>\n\n<item>\n</item></Root>", 3),
            "wrong value": (f'<Root>\n{item}<item id="a">\n</item></Root>', 5),
            "broken document after the error": ("<Root>\n<foo/>\n</Bar>", 2),
            "big document": (f"<Root>\n{item * 30000}<foo>a</foo>\n</Root>", 90002),
        }
        config = ParserConfig(
            fail_on_converter_warnings=True, fail_on_unexpected_root=True
        )
        parser = XmlParser(handler=self.handler, config=config)
        for name, (xml, line) in cases.items():
            with self.subTest(name=name):
                with self.assertRaises((ParserError, TypeError)) as cm:
                    parser.from_string(xml, Root)

                self.assertEqual([f"line {line}"], cm.exception.__notes__)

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
        actual = XmlParser(handler=self.handler).from_string(xml, Root)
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
        actual = XmlParser(handler=self.handler).from_string(xml, Root)
        self.assertEqual(First(Inner(QName("new", "a"))), actual.item)

    def test_parse_context_with_unhandled_event(self) -> None:
        context = [("reverse", None)]
        handler = self.handler(parser=self.parser, clazz=Books)

        with self.assertRaises(XmlHandlerError) as cm:
            handler.process_context(context, {})

        self.assertEqual("Unhandled event: `reverse`.", str(cm.exception))

    def test_parse_context_without_events(self) -> None:
        handler = self.handler(parser=self.parser, clazz=Books)

        self.assertIsNone(handler.process_context([], {}))

    def test_parse_with_xml_syntax_error(self) -> None:
        with self.assertRaises(ParserError):
            self.parser.from_string("<", Books)

    def test_parse_with_tail_split_between_chunks(self) -> None:
        # The parser reads up to 32 KB at a time, the chunk ends at "the wh"
        text = "a" * (32768 - len("<p><split/>the wh"))
        xml = f"<p>{text}<split/>the whole tail</p>"
        obj = XmlParser(handler=self.handler).from_string(xml, Paragraph)

        self.assertEqual("the whole tail", obj.content[1].tail)

    def test_parse_text_ignores_declared_encoding(self) -> None:
        declarations = (
            '<?xml version="1.0" encoding="ISO-8859-1"?>',
            '<?xml version="1.0" encoding="UTF-16"?>',
            "<?xml version='1.0'\n encoding = 'latin1' standalone='yes'?>",
            '\ufeff<?xml version="1.0" encoding="UTF-16"?>',
            "",
        )
        text = 'é€ encoding="latin1"'
        for process_xinclude in (False, True):
            config = ParserConfig(process_xinclude=process_xinclude)
            parser = XmlParser(handler=self.handler, config=config)
            for declaration in declarations:
                with self.subTest(declaration=declaration, xinclude=process_xinclude):
                    xml = f"{declaration}<p>{text}</p>"
                    obj = parser.from_string(xml, Paragraph)
                    self.assertEqual([text], obj.content)

                    obj = parser.parse(io.StringIO(xml), Paragraph)
                    self.assertEqual([text], obj.content)

    def test_parse_with_text_file_wrapper(self) -> None:
        with tempfile.NamedTemporaryFile("w+", encoding="utf-16") as fp:
            fp.write("<p>é€</p>")
            fp.seek(0)
            obj = XmlParser(handler=self.handler).parse(fp, Paragraph)

        self.assertEqual(["é€"], obj.content)
