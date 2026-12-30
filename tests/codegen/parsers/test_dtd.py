import io
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from tests import fixtures_dir
from xsdata.codegen.parsers import DtdParser
from xsdata.exceptions import ParserError
from xsdata.models.dtd import (
    DtdAttributeDefault,
    DtdAttributeType,
    DtdContentOccur,
    DtdContentType,
    DtdElementType,
)
from xsdata.models.enums import Namespace


class DtdParserTests(TestCase):
    @classmethod
    def parse(cls, file_name: str):
        file_path = fixtures_dir.joinpath(file_name)
        return DtdParser.parse(file_path.read_bytes(), file_path.resolve().as_uri())

    @mock.patch("lxml.etree.DTD")
    def test_parse_requires_lxml(self, mock_lxml) -> None:
        mock_lxml.side_effect = ImportError()
        with self.assertRaises(ParserError) as cm:
            DtdParser.parse(b"", "/file/path/def.dtd")

        self.assertEqual("DtdParser requires lxml to run.", str(cm.exception))

    def test_parse_with_included_files(self) -> None:
        dtd = self.parse("dtd/included_files/schema.dtd")

        self.assertEqual(["b", "a", "root"], [el.name for el in dtd.elements])

    @mock.patch("xsdata.codegen.parsers.dtd.logger.warning")
    def test_parse_with_missing_included_file(self, mock_warning) -> None:
        path = Path(self.enterContext(TemporaryDirectory()), "a.dtd")
        path.write_text(
            '<!ENTITY % common SYSTEM "missing.mod">\n%common;\n<!ELEMENT root EMPTY>'
        )
        dtd = DtdParser.parse(path.read_bytes(), path.resolve().as_uri())

        self.assertEqual(["root"], [el.name for el in dtd.elements])
        mock_warning.assert_called_once()
        self.assertIn("missing.mod", mock_warning.call_args.args[0])

    def test_parse_remote_uses_source(self) -> None:
        dtd = DtdParser.parse(b"<!ELEMENT a EMPTY>", "http://localhost/a.dtd")

        self.assertEqual(["a"], [el.name for el in dtd.elements])

    @mock.patch("xsdata.codegen.opener.open")
    def test_parse_remote_with_included_files(self, mock_open) -> None:
        mock_open.return_value = io.BytesIO(b"<!ELEMENT a EMPTY>")
        source = b'<!ENTITY % a SYSTEM "sub/a.mod">%a;<!ELEMENT root (a)>'

        dtd = DtdParser.parse(source, "http://localhost/dtd/root.dtd")

        self.assertEqual(["a", "root"], [el.name for el in dtd.elements])
        mock_open.assert_called_once_with("http://localhost/dtd/sub/a.mod")

    def test_build_element(self) -> None:
        dtd = self.parse("dtd/blog/schema.dtd")
        self.assertEqual(8, len(dtd.elements))

        element = dtd.elements[1]
        self.assertEqual(4, len(element.attributes))
        self.assertIsNotNone(element.content)
        self.assertEqual(4, len(element.ns_map))

        element.attributes = []
        element.content = None
        element.ns_map = {}

        expected = {
            "attributes": [],
            "content": None,
            "name": "Post",
            "ns_map": {},
            "prefix": None,
            "type": DtdElementType.ELEMENT,
        }

        self.assertEqual(expected, asdict(dtd.elements[1]))

    def test_build_content(self) -> None:
        dtd = self.parse("dtd/blog/schema.dtd")
        post = next(el for el in dtd.elements if el.name == "Post")

        actual = asdict(post.content)
        expected = {
            "left": {
                "left": {
                    "left": None,
                    "name": "Origin",
                    "occur": DtdContentOccur.ONCE,
                    "right": None,
                    "type": DtdContentType.ELEMENT,
                },
                "name": None,
                "occur": DtdContentOccur.MULT,
                "right": {
                    "left": None,
                    "name": "Source",
                    "occur": DtdContentOccur.ONCE,
                    "right": None,
                    "type": DtdContentType.ELEMENT,
                },
                "type": DtdContentType.OR,
            },
            "name": None,
            "occur": DtdContentOccur.ONCE,
            "right": {
                "left": {
                    "left": None,
                    "name": "Title",
                    "occur": DtdContentOccur.ONCE,
                    "right": None,
                    "type": DtdContentType.ELEMENT,
                },
                "name": None,
                "occur": DtdContentOccur.ONCE,
                "right": {
                    "left": {
                        "left": None,
                        "name": "Body",
                        "occur": DtdContentOccur.ONCE,
                        "right": None,
                        "type": DtdContentType.ELEMENT,
                    },
                    "name": None,
                    "occur": DtdContentOccur.ONCE,
                    "right": {
                        "left": None,
                        "name": "Tags",
                        "occur": DtdContentOccur.ONCE,
                        "right": None,
                        "type": DtdContentType.ELEMENT,
                    },
                    "type": DtdContentType.SEQ,
                },
                "type": DtdContentType.SEQ,
            },
            "type": DtdContentType.SEQ,
        }
        self.assertEqual(expected, actual)

    def test_build_attribute(self) -> None:
        dtd = self.parse("dtd/blog/schema.dtd")
        post = next(el for el in dtd.elements if el.name == "Post")

        self.assertEqual(4, len(post.attributes))

        # The order doesn't match the definition...
        actual = {attr.name: asdict(attr) for attr in post.attributes}
        expected = {
            "author": {
                "default": DtdAttributeDefault.REQUIRED,
                "default_value": None,
                "name": "author",
                "prefix": None,
                "type": DtdAttributeType.CDATA,
                "values": [],
            },
            "created_at": {
                "default": DtdAttributeDefault.REQUIRED,
                "default_value": None,
                "name": "created_at",
                "prefix": None,
                "type": DtdAttributeType.CDATA,
                "values": [],
            },
            "lang": {
                "default": DtdAttributeDefault.NONE,
                "default_value": "en",
                "name": "lang",
                "prefix": "xml",
                "type": DtdAttributeType.NMTOKEN,
                "values": [],
            },
            "status": {
                "default": DtdAttributeDefault.NONE,
                "default_value": "draft",
                "name": "status",
                "prefix": None,
                "type": DtdAttributeType.ENUMERATION,
                "values": ["draft", "published"],
            },
        }
        self.assertEqual(expected, actual)

    def test_build_ns_map(self) -> None:
        dtd = self.parse("dtd/blog/schema.dtd")
        expected = {ns.prefix: ns.uri for ns in Namespace.common()}
        for element in dtd.elements:
            self.assertEqual(expected, element.ns_map)

    def test_with_prefix_namespace(self) -> None:
        source = (
            b"<!ELEMENT ns:root (ns:child1)>"
            b'<!ATTLIST ns:root xmlns:ns CDATA #FIXED "http://www.example.com/">'
            b"<!ELEMENT ns:child1 (#PCDATA)>"
        )
        dtd = DtdParser.parse(source, "http://localhost/a.dtd")

        self.assertEqual(2, len(dtd.elements))

        self.assertEqual("ns", dtd.elements[0].prefix)
        self.assertEqual("ns", dtd.elements[1].prefix)

        self.assertIn("ns", dtd.elements[0].ns_map)
        self.assertEqual("http://www.example.com/", dtd.elements[0].ns_map["ns"])
        self.assertEqual("{http://www.example.com/}child1", dtd.elements[1].qname)

    def test_with_default_namespace(self) -> None:
        source = (
            b"<!ELEMENT root (child1)>"
            b'<!ATTLIST root xmlns CDATA #FIXED "http://www.example.com/">'
            b"<!ELEMENT child1 (#PCDATA)>"
        )
        dtd = DtdParser.parse(source, "http://localhost/a.dtd")

        self.assertEqual(2, len(dtd.elements))

        self.assertIsNone(dtd.elements[0].prefix)
        self.assertIsNone(dtd.elements[1].prefix)

        self.assertIn(None, dtd.elements[0].ns_map)
        self.assertEqual("http://www.example.com/", dtd.elements[0].ns_map[None])
        self.assertEqual("{http://www.example.com/}child1", dtd.elements[1].qname)
