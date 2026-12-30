from unittest import TestCase

from tests.fixtures.xsd.books import BooksForm
from xsdata.utils.testing import load_class


class TestingTests(TestCase):
    def test_load(self) -> None:
        output = "Generating package: tests.fixtures.xsd.books.books"
        self.assertEqual(BooksForm, load_class(output, "BooksForm"))

    def test_load_class_raises_exception(self) -> None:
        output = "Generating package: generated.foo.bar"

        with self.assertRaises(ModuleNotFoundError):
            load_class(output, "foo")
