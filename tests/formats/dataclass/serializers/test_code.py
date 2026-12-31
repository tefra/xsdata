import datetime
from decimal import Decimal
from enum import StrEnum
from unittest import TestCase
from zoneinfo import ZoneInfo

from tests import make
from tests.fixtures.python.books import books
from tests.fixtures.xsd.books import BookForm, Books
from xsdata.formats.dataclass.serializers import PycodeSerializer
from xsdata.models.datatype import XmlBase64Binary, XmlDate, XmlHexBinary
from xsdata.models.enums import Namespace


class PycodeSerializerTests(TestCase):
    def setUp(self) -> None:
        self.serializer = PycodeSerializer()

    def test_render(self) -> None:
        result = self.serializer.render(books, var_name="books")

        expected = (
            "from tests.fixtures.xsd.books.books import BookForm\n"
            "from tests.fixtures.xsd.books.books import Books\n"
            "from xsdata.models.datatype import XmlDate\n"
            "\n"
            "\n"
            "books = Books(\n"
            "    book=[\n"
            "        BookForm(\n"
            "            author='Hightower, Kim',\n"
            "            title='The First Book',\n"
            "            genre='Fiction',\n"
            "            price=44.95,\n"
            "            pub_date=XmlDate(2000, 10, 1),\n"
            "            review='An amazing story of nothing.',\n"
            "            id='bk001'\n"
            "        ),\n"
            "        BookForm(\n"
            "            author='Nagata, Suanne',\n"
            "            title='Becoming Somebody',\n"
            "            genre='Biography',\n"
            "            price=33.95,\n"
            "            pub_date=XmlDate(2001, 1, 10),\n"
            "            review='A masterpiece of the fine art of gossiping.',\n"
            "            id='bk002'\n"
            "        ),\n"
            "    ]\n"
            ")\n"
        )

        self.assertEqual(expected, result)

    def test_write_class_with_default_values(self) -> None:
        books = Books(
            book=[
                BookForm(
                    author="me",
                    title="My Book",
                    genre="Fiction",
                    price=9.99,
                    pub_date=XmlDate.from_string("2020-01-01"),
                    review="Great!",
                )
            ]
        )
        result = self.serializer.render(books, var_name="books")
        expected = (
            "from tests.fixtures.xsd.books.books import BookForm\n"
            "from tests.fixtures.xsd.books.books import Books\n"
            "from xsdata.models.datatype import XmlDate\n"
            "\n"
            "\n"
            "books = Books(\n"
            "    book=[\n"
            "        BookForm(\n"
            "            author='me',\n"
            "            title='My Book',\n"
            "            genre='Fiction',\n"
            "            price=9.99,\n"
            "            pub_date=XmlDate(2020, 1, 1),\n"
            "            review='Great!'\n"
            "        ),\n"
            "    ]\n"
            ")\n"
        )
        self.assertEqual(expected, result)

    def test_write_string_with_unicode_characters(self) -> None:
        books = Books(
            book=[
                BookForm(
                    author="Backslashes \\ One Two \x12 Three",
                    title="Test",
                    genre="Test",
                    price=1.0,
                    pub_date=XmlDate.from_string("2020-01-01"),
                    review="Test",
                )
            ]
        )
        result = self.serializer.render(books, var_name="books")
        expected = (
            "from tests.fixtures.xsd.books.books import BookForm\n"
            "from tests.fixtures.xsd.books.books import Books\n"
            "from xsdata.models.datatype import XmlDate\n"
            "\n"
            "\n"
            "books = Books(\n"
            "    book=[\n"
            "        BookForm(\n"
            "            author='Backslashes \\\\ One Two \\x12 Three',\n"
            "            title='Test',\n"
            "            genre='Test',\n"
            "            price=1.0,\n"
            "            pub_date=XmlDate(2020, 1, 1),\n"
            "            review='Test'\n"
            "        ),\n"
            "    ]\n"
            ")\n"
        )
        self.assertEqual(expected, result)

    def test_write_object_with_empty_array(self) -> None:
        iterator = self.serializer.repr_object([], 0, {})
        self.assertEqual("[]", "".join(iterator))

        iterator = self.serializer.repr_object((), 0, {})
        self.assertEqual("()", "".join(iterator))

        iterator = self.serializer.repr_object(set(), 0, {})
        self.assertEqual("set()", "".join(iterator))

    def test_write_object_with_array(self) -> None:
        cases = {
            "[\n    1,\n]": [1],
            "(\n    1,\n)": (1,),
            "{\n    1,\n}": {1},
            "frozenset({\n    1,\n})": frozenset((1,)),
        }
        for expected, value in cases.items():
            with self.subTest(expected):
                iterator = self.serializer.repr_object(value, 0, {})
                self.assertEqual(expected, "".join(iterator))

    def test_write_object_with_mapping(self) -> None:
        iterator = self.serializer.repr_object({}, 0, {})
        self.assertEqual("{}", "".join(iterator))

        iterator = self.serializer.repr_object({"foo": "bar"}, 0, {})
        self.assertEqual("{\n    'foo': 'bar',\n}", "".join(iterator))

    def test_write_object_with_enum(self) -> None:
        iterator = self.serializer.repr_object(Namespace.SOAP11, 0, {})
        self.assertEqual("Namespace.SOAP11", "".join(iterator))

    def test_write_object_with_str_enum(self) -> None:
        color = StrEnum("Color", {"RED": "red"})
        iterator = self.serializer.repr_object(color.RED, 0, {})
        self.assertEqual("Color.RED", "".join(iterator))

    def test_render_with_module_in_repr(self) -> None:
        utc = datetime.UTC
        obj = [
            datetime.date(2024, 1, 15),
            datetime.time(10, 30),
            datetime.datetime(2024, 1, 15, 10, 30, tzinfo=utc),
            ZoneInfo("Europe/Athens"),
            Decimal("1.5"),
            XmlHexBinary(b"\x13"),
            XmlBase64Binary(b"\x13"),
        ]
        result = self.serializer.render(obj)
        expected = (
            "from decimal import Decimal\n"
            "from xsdata.models.datatype import XmlBase64Binary\n"
            "from xsdata.models.datatype import XmlHexBinary\n"
            "import datetime\n"
            "import zoneinfo\n"
            "\n"
            "\n"
            "obj = [\n"
            "    datetime.date(2024, 1, 15),\n"
            "    datetime.time(10, 30),\n"
            "    datetime.datetime(2024, 1, 15, 10, 30, tzinfo=datetime.timezone.utc),\n"
            "    zoneinfo.ZoneInfo(key='Europe/Athens'),\n"
            "    Decimal('1.5'),\n"
            "    XmlHexBinary(b'\\x13'),\n"
            "    XmlBase64Binary(b'\\x13'),\n"
            "]\n"
        )
        self.assertEqual(expected, result)

        namespace: dict = {}
        exec(result, namespace)
        self.assertEqual(obj, namespace["obj"])

    def test_render_with_tzinfo_from_another_module(self) -> None:
        athens = ZoneInfo("Europe/Athens")
        obj = [
            datetime.datetime(2024, 1, 15, 10, 30, tzinfo=athens),
            datetime.time(10, 30, tzinfo=athens),
        ]
        result = self.serializer.render(obj)
        expected = (
            "import datetime\n"
            "import zoneinfo\n"
            "\n"
            "\n"
            "obj = [\n"
            "    datetime.datetime(2024, 1, 15, 10, 30, "
            "tzinfo=zoneinfo.ZoneInfo(key='Europe/Athens')),\n"
            "    datetime.time(10, 30, "
            "tzinfo=zoneinfo.ZoneInfo(key='Europe/Athens')),\n"
            "]\n"
        )
        self.assertEqual(expected, result)

        namespace: dict = {}
        exec(result, namespace)
        self.assertEqual(obj, namespace["obj"])

    def test_render_with_same_class_names(self) -> None:
        inner = make.model("Item", x=int)
        inner.__module__ = "b.c"
        outer = make.model("Item", item=inner, other=inner)
        outer.__module__ = "a"
        color = StrEnum("Item", {"RED": "red"}, module="d")

        result = self.serializer.render([outer(inner(1), inner(2)), color.RED])
        expected = (
            "from a import Item\n"
            "from b.c import Item as Item_2\n"
            "from d import Item as Item_3\n"
            "\n"
            "\n"
            "obj = [\n"
            "    Item(\n"
            "        item=Item_2(\n"
            "            x=1\n"
            "        ),\n"
            "        other=Item_2(\n"
            "            x=2\n"
            "        )\n"
            "    ),\n"
            "    Item_3.RED,\n"
            "]\n"
        )
        self.assertEqual(expected, result)

    def test_build_imports(self) -> None:
        actual = self.serializer.build_imports({("a.b", "C"): "C", ("d", "C"): "C_2"})
        self.assertEqual("from a.b import C\nfrom d import C as C_2\n", actual)

    def test_build_imports_raises_for_invalid_names(self) -> None:
        with self.assertRaises(ValueError):
            self.serializer.build_imports({("os\nprint('pwned')", "Model"): "Model"})

        with self.assertRaises(ValueError):
            self.serializer.build_imports({("os", "Model;print('pwned')"): "Model"})

    def test_code_name_with_nested_types(self) -> None:
        names = {("a", "Parent"): "Parent"}
        inner = make.model("Parent.Inner")
        self.assertEqual("Parent_2.Inner", self.serializer.code_name(inner, names))
        self.assertEqual("Parent_2", names[__name__, "Parent"])
