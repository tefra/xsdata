from unittest import TestCase

import lxml

from tests import fixtures_dir
from tests.fixtures.python.books import books
from tests.formats.dataclass.serializers.writers.cases import EventWriterCases
from xsdata.formats.dataclass.serializers import TreeSerializer
from xsdata.formats.dataclass.serializers.writers import LxmlEventWriter


class LxmlEventWriterTests(EventWriterCases, TestCase):
    writer = LxmlEventWriter


class LxmlTreeBuilderTests(TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.serializer = TreeSerializer()
        self.serializer.config.indent = "  "

    def test_render(self) -> None:
        tree = self.serializer.render(books)

        actual = lxml.etree.tostring(tree).decode()

        expected = fixtures_dir.joinpath("xsd/books/books_auto_ns.xml").read_text()
        expected = "\n".join(expected.splitlines()[1:])
        self.assertEqual(expected, actual)

    def test_render_with_no_indent(self) -> None:
        self.serializer.config.indent = ""
        tree = self.serializer.render(books)

        lxml.etree.indent(tree, "  ")
        actual = lxml.etree.tostring(tree).decode()

        expected = fixtures_dir.joinpath("xsd/books/books_auto_ns.xml").read_text()
        expected = "\n".join(expected.splitlines()[1:])
        self.assertEqual(expected, actual)
