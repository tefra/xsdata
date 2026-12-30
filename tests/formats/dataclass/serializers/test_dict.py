from datetime import date
from enum import Enum, StrEnum
from unittest.case import TestCase

from tests import make
from tests.fixtures.python.datatypes import Telephone
from tests.fixtures.xsd.books import BookForm, Books
from xsdata.formats.dataclass.models.generics import AnyElement, DerivedElement
from xsdata.formats.dataclass.serializers import DictEncoder, DictFactory
from xsdata.models.datatype import XmlDate
from xsdata.models.xsd import Attribute
from xsdata.utils.testing import XmlVarFactory


class DictEncoderTests(TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.encoder = DictEncoder(dict_factory=DictFactory.FILTER_NONE)
        self.books = Books(
            book=[
                BookForm(
                    id="bk001",
                    author="Hightower, Kim",
                    title="The First Book",
                    genre="Fiction",
                    price=44.95,
                    pub_date=XmlDate.from_string("2000-10-01"),
                    review="An amazing story of nothing.",
                ),
                BookForm(
                    id="bk002",
                    author="Nagata, Suanne",
                    title="Becoming Somebody",
                    genre="Biography",
                    price=29.95,
                    pub_date=XmlDate.from_string("2001-05-15"),
                    review="A masterpiece of the fine art of gossiping.",
                ),
            ]
        )

        self.expected = {
            "book": [
                {
                    "author": "Hightower, Kim",
                    "genre": "Fiction",
                    "id": "bk001",
                    "lang": "en",
                    "price": 44.95,
                    "pub_date": "2000-10-01",
                    "review": "An amazing story of nothing.",
                    "title": "The First Book",
                },
                {
                    "author": "Nagata, Suanne",
                    "genre": "Biography",
                    "id": "bk002",
                    "lang": "en",
                    "price": 29.95,
                    "pub_date": "2001-05-15",
                    "review": "A masterpiece of the fine art of gossiping.",
                    "title": "Becoming Somebody",
                },
            ]
        }

    def test_encode(self) -> None:
        actual = self.encoder.encode(self.books)
        self.assertEqual(self.expected, actual)
        self.assertIsNone(self.encoder.encode(None))

    def test_encode_list_of_objects(self) -> None:
        actual = self.encoder.encode(self.books.book)
        self.assertEqual(self.expected["book"], actual)

    def test_encode_with_enum(self) -> None:
        obj = Attribute()
        actual = self.encoder.encode(obj)

        self.assertEqual("optional", actual["use"])

    def test_encode_with_str_enum(self) -> None:
        color = StrEnum("Color", {"RED": "red"})
        var = XmlVarFactory.create(types=(color,))
        actual = self.encoder.encode(color.RED, var)

        self.assertIs(str, type(actual))
        self.assertEqual("red", actual)

    def test_encode_with_str_subclass(self) -> None:
        code = type("Code", (str,), {})("a")
        var = XmlVarFactory.create(types=(str,))

        self.assertIs(code, self.encoder.encode(code, var))

    def test_convert_namedtuple(self) -> None:
        var = XmlVarFactory.create(types=(Telephone,))
        actual = self.encoder.encode(Telephone(30, 234, 56783), var)
        self.assertEqual("30-234-56783", actual)

    def test_convert_wrapper(self) -> None:
        Charlie = make.model(
            "Charlie", value=str, lang=make.attribute(object | None, default=None)
        )
        Wrapper = make.model(
            "Wrapper",
            alphas=make.element(str, wrapper="alphas", name="alpha"),
            bravos=make.element(
                list[int], default_factory=list, wrapper="bravos", name="bravo"
            ),
            charlies=make.element(
                list[Charlie], default_factory=list, wrapper="charlies", name="charlie"
            ),
        )
        obj = Wrapper(alphas="value")
        value = self.encoder.encode(obj)
        expected = {
            "alphas": {"alpha": "value"},
            "bravos": {"bravo": []},
            "charlies": {"charlie": []},
        }

        self.assertEqual(expected, value)

    def test_encode_compound_field_with_format(self) -> None:
        class Magic(Enum):
            PNG = b"\x89P"

        choices = [
            {"name": "raw", "type": bytes, "format": "base64"},
            {"name": "day", "type": date, "format": "%d/%m/%Y"},
            {"name": "magic", "type": Magic, "format": "base16"},
            {"name": "x", "type": int},
        ]
        compound = make.model(
            "Compound", choice=make.elements(list[object], choices=choices)
        )
        obj = compound(
            [b"a", date(2020, 1, 2), Magic.PNG, 1, DerivedElement("raw", b"a")]
        )

        expected = [
            "YQ==",
            "02/01/2020",
            "8950",
            1,
            {"qname": "raw", "value": "YQ=="},
        ]
        self.assertEqual({"choice": expected}, self.encoder.encode(obj))

    def test_next_value(self) -> None:
        book = self.books.book[0]

        actual = [name for name, value in self.encoder.next_value(book)]
        expected = [
            "author",
            "title",
            "genre",
            "price",
            "pub_date",
            "review",
            "id",
            "lang",
        ]
        self.assertEqual(expected, actual)

        self.encoder.config.ignore_default_attributes = True
        expected = expected[:-1]
        actual = [name for name, value in self.encoder.next_value(book)]
        self.assertEqual(expected, actual)

    def test_generics(self) -> None:
        self.obj = AnyElement(
            children=[
                AnyElement(qname="foo", text="bar"),
                DerivedElement(qname="bar", value="1"),
                DerivedElement(qname="bar", value=2),
            ]
        )
        result = self.encoder.encode(self.obj)
        expected = {
            "attributes": {},
            "children": [
                {"attributes": {}, "children": [], "qname": "foo", "text": "bar"},
                {"qname": "bar", "value": "1"},
                {"qname": "bar", "value": 2},
            ],
        }

        self.assertEqual(expected, result)
