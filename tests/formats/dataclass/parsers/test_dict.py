import json
from dataclasses import asdict, dataclass, field, make_dataclass
from decimal import Decimal
from enum import Enum, StrEnum
from xml.etree.ElementTree import QName

from tests import fixtures_dir
from tests.fixtures.books import BookForm, Books
from tests.fixtures.models import (
    AttrsType,
    BaseC,
    BaseType,
    Charlie,
    ChoiceType,
    ExtendedType,
    FixedType,
    OptionalChoiceType,
    TypeA,
    TypeB,
    TypeC,
    TypeD,
    UnionType,
    Wrapper,
)
from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.elements import XmlType
from xsdata.formats.dataclass.models.generics import AnyElement, DerivedElement
from xsdata.formats.dataclass.parsers import DictDecoder
from xsdata.models.datatype import XmlDate
from xsdata.utils.testing import FactoryTestCase, XmlVarFactory


class DictDecoderTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()

        self.decoder = DictDecoder()

    def test_decode(self) -> None:
        path = fixtures_dir.joinpath("books/books.json")
        source = json.loads(path.read_text())
        books = self.decoder.decode(source, Books)

        self.assertIsInstance(books, Books)

        self.assertEqual(
            BookForm(
                author="Hightower, Kim",
                title="The First Book",
                genre="Fiction",
                price=44.95,
                pub_date=XmlDate.from_string("2000-10-01"),
                review="An amazing story of nothing.",
                id="bk001",
            ),
            books.book[0],
        )

        self.assertEqual(
            BookForm(
                author="Nagata, Suanne",
                title="Becoming Somebody",
                genre="Biography",
                price=None,
                pub_date=None,
                review="A masterpiece of the fine art of gossiping.",
                id="bk002",
            ),
            books.book[1],
        )

    def test_decode_list_of_objects(self) -> None:
        path = fixtures_dir.joinpath("books/books.json")
        data = json.loads(path.read_text())
        book_list = data["book"]

        books = self.decoder.decode(book_list, list[BookForm])
        self.assertIsInstance(books, list)
        self.assertEqual(2, len(books))
        self.assertIsInstance(books[0], BookForm)
        self.assertIsInstance(books[1], BookForm)

    def test_decode_with_unknown_class(self) -> None:
        path = fixtures_dir.joinpath("books/books.json")
        source = json.loads(path.read_text())
        books = self.decoder.decode(source)
        self.assertIsInstance(books, Books)
        self.assertEqual(2, len(books.book))

        book_list = self.decoder.decode(source["book"])
        self.assertIsInstance(book_list, list)
        self.assertEqual(2, len(book_list))
        self.assertIsInstance(book_list[0], BookForm)
        self.assertIsInstance(book_list[1], BookForm)

    def test_decode_with_fail_on_converter_warnings(self) -> None:
        json_str = {"x": "foo"}
        self.decoder.config.fail_on_converter_warnings = True
        with self.assertRaises(ParserError) as cm:
            self.decoder.decode(json_str, TypeA)

        self.assertEqual(
            "Failed to convert value for `TypeA.x`\n  `foo` is not a valid `int`",
            str(cm.exception),
        )

    def test_decode_wrapper(self) -> None:
        data = {
            "alphas": {"alpha": "value"},
            "bravos": {"bravo": [1, 2]},
            "charlies": {
                "charlie": [
                    {"value": "first", "lang": "en"},
                    {"value": "second", "lang": "en"},
                ]
            },
        }

        actual = self.decoder.decode(data, Wrapper)
        expected = Wrapper(
            alphas="value",
            bravos=[1, 2],
            charlies=[
                Charlie(value="first", lang="en"),
                Charlie(value="second", lang="en"),
            ],
        )
        self.assertEqual(expected, actual)

    def test_decode_wrapper_ignores_local_name(self) -> None:
        @dataclass
        class Shape:
            points: list[int] = field(
                default_factory=list,
                metadata={"type": "Element", "name": "point", "wrapper": "points"},
            )

        self.assertEqual(
            Shape(points=[1, 2]),
            self.decoder.decode({"points": {"point": [1, 2]}}, Shape),
        )

        with self.assertRaises(ParserError) as cm:
            self.decoder.decode({"point": [1, 2]}, Shape)

        self.assertEqual(
            f"Unknown property {Shape.__qualname__}.point", str(cm.exception)
        )

        self.decoder.config.fail_on_unknown_properties = False
        self.assertEqual(Shape(), self.decoder.decode({"point": [1, 2]}, Shape))
        self.decoder.config.fail_on_unknown_properties = True

        @dataclass
        class ScalarWrap:
            point: int | None = field(
                default=None,
                metadata={"type": "Element", "name": "point", "wrapper": "points"},
            )

        self.assertEqual(
            ScalarWrap(point=5),
            self.decoder.decode({"points": {"point": 5}}, ScalarWrap),
        )

        for value in ({"point": 5}, 5, None):
            with self.assertRaises(ParserError) as cm:
                self.decoder.decode({"point": value}, ScalarWrap)

            self.assertEqual(
                f"Unknown property {ScalarWrap.__qualname__}.point", str(cm.exception)
            )

    def test_verify_type(self) -> None:
        invalid_cases = [
            (
                {"not": 1, "found": 1},
                None,
                "Unable to locate model with properties(['not', 'found'])",
            ),
            ({}, None, "Document is empty, can not detect type"),
            ([], BookForm, "Document is array, expected object"),
            ({}, list[BookForm], "Document is object, expected array"),
            (
                {},
                None | ChoiceType,
                f"Invalid clazz argument: {None | ChoiceType}",
            ),
            ([], list[int], f"Invalid clazz argument: {list[int]}"),
        ]

        for source, clazz, exc_msg in invalid_cases:
            with self.assertRaises(ParserError) as cm:
                self.decoder.decode(source, clazz=clazz)

            self.assertEqual(exc_msg, str(cm.exception))

    def test_bind_dataclass_with_unknown_property(self) -> None:
        data = {"unknown": True}
        with self.assertRaises(ParserError) as cm:
            self.decoder.bind_dataclass(data, Books)

        self.assertEqual("Unknown property Books.unknown", str(cm.exception))

        self.decoder.config.fail_on_unknown_properties = False
        self.assertEqual(Books(), self.decoder.bind_dataclass(data, Books))

    def test_bind_dataclass_with_object_in_simple_field(self) -> None:
        with self.assertRaises(ParserError) as cm:
            self.decoder.bind_dataclass({"x": {"a": 1}}, TypeA)

        self.assertEqual(
            "Failed to bind object with properties(['a']) to TypeA.x field",
            str(cm.exception),
        )

    def test_bind_dataclass_with_required_fields(self) -> None:
        obj = self.decoder.bind_dataclass({"x": 1, "y": "a", "z": None}, TypeD)

        self.assertEqual(1, obj.x)
        self.assertEqual("a", obj.y)
        self.assertIsNone(obj.z)

        with self.assertRaises(ParserError):
            self.decoder.bind_dataclass({"x": 1, "y": "a"}, TypeD)

    def test_bind_dataclass_with_fixed_field(self) -> None:
        obj = self.decoder.bind_dataclass({"value": "abc"}, FixedType)
        self.assertEqual("abc", obj.value)

        with self.assertRaises(ParserError):
            self.decoder.bind_dataclass({"value": "abcd"}, FixedType)

    def test_bind_dataclass_with_missing_text(self) -> None:
        text = {"type": "Text"}
        fixture = make_dataclass("Fixture", [("value", str, field(metadata=text))])
        data = {}

        obj = self.decoder.bind_dataclass(data, fixture)
        self.assertEqual(fixture(value=""), obj)
        self.assertEqual({}, data)

        fixture = make_dataclass("Fixture", [("value", int, field(metadata=text))])
        with self.assertRaises(ParserError):
            self.decoder.bind_dataclass({}, fixture)

    def test_bind_derived_dataclass(self) -> None:
        data = {
            "qname": "{urn:books}BookForm",
            "type": None,
            "value": {
                "author": "Nagata, Suanne",
                "title": "Becoming Somebody",
                "genre": "Biography",
                "price": 19.99,
                "pub_date": "2020-01-01",
                "review": "A masterpiece.",
            },
        }

        actual = self.decoder.bind_dataclass(data, BookForm)
        expected = DerivedElement(
            qname="{urn:books}BookForm",
            value=BookForm(
                author="Nagata, Suanne",
                title="Becoming Somebody",
                genre="Biography",
                price=19.99,
                pub_date=XmlDate(2020, 1, 1),
                review="A masterpiece.",
            ),
            type=None,
        )
        self.assertEqual(expected, actual)

    def test_bind_derived_dataclass_with_xsi_type(self) -> None:
        data = {
            "qname": "foobar",
            "type": "{urn:books}BookForm",
            "value": {
                "author": "Nagata, Suanne",
                "title": "Becoming Somebody",
                "genre": "Biography",
                "price": 19.99,
                "pub_date": "2020-01-01",
                "review": "A masterpiece.",
            },
        }

        actual = self.decoder.bind_dataclass(data, DerivedElement)
        expected = DerivedElement(
            qname="foobar",
            value=BookForm(
                author="Nagata, Suanne",
                title="Becoming Somebody",
                genre="Biography",
                price=19.99,
                pub_date=XmlDate(2020, 1, 1),
                review="A masterpiece.",
            ),
            type="{urn:books}BookForm",
        )
        self.assertEqual(expected, actual)

        with self.assertRaises(ParserError) as cm:
            data["type"] = "notExists"
            self.decoder.bind_dataclass(data, DerivedElement)

        self.assertEqual(
            "Unable to locate derived model with properties(['author', 'title', 'genre', 'price', 'pub_date', 'review'])",
            str(cm.exception),
        )

        with self.assertRaises(ParserError) as cm:
            data["type"] = None
            self.decoder.bind_dataclass(data, DerivedElement)

    def test_bind_dataclass_union(self) -> None:
        data = {"element": {"x": 1, "y": "foo", "z": "1.0"}}
        actual = self.decoder.bind_dataclass(data, UnionType)

        self.assertIsInstance(actual.element, TypeC)

        self.decoder.config.fail_on_converter_warnings = True
        actual = self.decoder.bind_dataclass(data, UnionType)
        self.assertIsInstance(actual.element, TypeC)

        with self.assertRaises(ParserError) as cm:
            self.decoder.bind_dataclass({"element": {"a": 1}}, UnionType)

        self.assertEqual(
            "Failed to bind object with properties(['a']) "
            "to any of the ['TypeA', 'TypeB', 'TypeC', 'TypeD']",
            str(cm.exception),
        )

    def test_bind_dataclass_subclasses(self) -> None:
        data = {"element": {"x": "1", "y": "foo", "z": "1.0"}}
        actual = self.decoder.bind_dataclass(data, BaseType)

        self.assertIsInstance(actual.element, BaseC)

    def test_bind_dataclass_subclasses_with_tied_scores(self) -> None:
        @dataclass
        class Shape:
            name: str = field(metadata={"type": "Element"})

        @dataclass
        class Circle(Shape):
            size: int = field(metadata={"type": "Element"})

        @dataclass
        class Disc(Circle):
            pass

        @dataclass
        class Square(Shape):
            size: int = field(metadata={"type": "Element"})

        @dataclass
        class Drawing:
            shape: Shape = field(metadata={"type": "Element"})

        data = {"shape": {"name": "a"}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertIs(Shape, type(actual.shape))

        data = {"shape": {"name": "a", "size": 1}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertIs(Square, type(actual.shape))

    def test_bind_dataclass_subclasses_with_same_name(self) -> None:
        @dataclass
        class Shape:
            name: str = field(metadata={"type": "Element"})

        variants = [
            make_dataclass(
                "Variant",
                [(name, int, field(metadata={"type": "Element"}))],
                bases=(Shape,),
            )
            for name in ("size", "radius")
        ]

        @dataclass
        class Drawing:
            shape: Shape = field(metadata={"type": "Element"})

        data = {"shape": {"name": "a", "size": 1}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertIs(variants[0], type(actual.shape))

        data = {"shape": {"name": "a", "radius": 1}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertIs(variants[1], type(actual.shape))

    def test_bind_dataclass_subclasses_with_slots(self) -> None:
        @dataclass(slots=True)
        class Shape:
            name: str = field(metadata={"type": "Element"})

        @dataclass(slots=True)
        class Circle(Shape):
            size: int = field(metadata={"type": "Element"})

        @dataclass(slots=True)
        class Drawing:
            shape: Shape = field(metadata={"type": "Element"})

        data = {"shape": {"name": "a", "size": 1}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertIs(Circle, type(actual.shape))

    def test_bind_dataclass_elements_with_tied_scores(self) -> None:
        types = [
            make_dataclass(name, [("x", int, field(metadata={"type": "Element"}))])
            for name in ("First", "Second", "Third", "Fourth")
        ]
        choices = [{"name": tp.__name__, "type": tp} for tp in types]
        compound = make_dataclass(
            "Compound",
            [
                (
                    "choice",
                    object,
                    field(metadata={"type": "Elements", "choices": choices}),
                )
            ],
        )

        actual = self.decoder.bind_dataclass({"choice": {"x": 1}}, compound)
        self.assertIs(types[0], type(actual.choice))

    def test_bind_dataclass_ignores_defaults_in_scores(self) -> None:
        @dataclass
        class Shape:
            name: str = field(metadata={"type": "Element"})

        @dataclass
        class Polygon(Shape):
            points: list[int] = field(
                default_factory=list, metadata={"type": "Element"}
            )
            kind: str = field(default="polygon", metadata={"type": "Attribute"})

        @dataclass
        class Drawing:
            shape: Shape = field(metadata={"type": "Element"})
            union: Polygon | Shape | None = field(
                default=None, metadata={"type": "Element"}
            )

        data = {"shape": {"name": "a"}, "union": {"name": "a"}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertEqual(Drawing(shape=Shape("a"), union=Shape("a")), actual)

        data = {"shape": {"name": "a", "points": []}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertEqual(Drawing(shape=Polygon("a")), actual)

    def test_bind_dataclass_subclasses_with_the_same_fields(self) -> None:
        @dataclass
        class Shape:
            size: int = field(metadata={"type": "Element"})

        @dataclass
        class Circle(Shape): ...

        @dataclass
        class Label(Shape):
            size: int | str = field(metadata={"type": "Element"})

        @dataclass
        class Title(Label): ...

        @dataclass
        class Caption(Shape):
            size: int | str = field(metadata={"type": "Element"})

        @dataclass
        class Drawing:
            shape: Shape = field(metadata={"type": "Element"})

        classes = []

        class RecordingDecoder(DictDecoder):
            def bind_dataclass(self, data: dict, clazz: type) -> object:
                classes.append(clazz)
                return super().bind_dataclass(data, clazz)

        decoder = RecordingDecoder()
        actual = decoder.decode({"shape": {"size": 1}}, Drawing)
        self.assertIs(Shape, type(actual.shape))
        self.assertEqual([Drawing, Shape], classes)

        classes.clear()

        actual = decoder.decode({"shape": {"size": "a"}}, Drawing)
        self.assertIs(Caption, type(actual.shape))
        self.assertEqual([Drawing, Shape, Caption, Label, Circle], classes)

    def test_best_score(self) -> None:
        class Size(StrEnum):
            BIG = "big"

        element = {"type": "Element"}
        clazz = make_dataclass(
            "Sample",
            [
                ("text", str, field(metadata=element)),
                ("tokens", list[str], field(metadata={**element, "tokens": True})),
                ("size", Size, field(default=Size.BIG, metadata=element)),
                ("number", int, field(default=1, metadata=element)),
                ("name", str | None, field(default=None, metadata=element)),
            ],
        )
        meta = self.decoder.context.build(clazz)

        self.assertEqual(0, self.decoder.best_score(meta, {}))
        for key, value, expected in (
            ("text", "a", 1),
            ("text", 1, 1.5),
            ("size", "big", 1),
            ("size", None, 1),
            ("number", "1", 1.5),
            ("number", None, 1.5),
            ("name", None, 0),
            ("tokens", "a b", 1.5),
        ):
            with self.subTest(key=key, value=value):
                self.assertEqual(expected, self.decoder.best_score(meta, {key: value}))

    def test_bind_dataclass_subclasses_remembers_the_nested_classes(self) -> None:
        @dataclass
        class Node:
            child: "Node | None" = field(default=None, metadata={"type": "Element"})
            other: "Node | None" = field(default=None, metadata={"type": "Element"})

        @dataclass
        class First(Node): ...

        @dataclass
        class Second(Node): ...

        class CountingDecoder(DictDecoder):
            calls = 0

            def bind_dataclass(self, data: dict, clazz: type) -> object:
                CountingDecoder.calls += 1
                return super().bind_dataclass(data, clazz)

        context = XmlContext()
        for clazz in (Node, First, Second):
            context.build(clazz, globalns={"Node": Node})

        data: dict = {}
        for _ in range(8):
            data = {"child": data}

        decoder = CountingDecoder(context=context)
        self.assertIsInstance(decoder.decode(data, Node), Node)
        self.assertLess(CountingDecoder.calls, 200)
        self.assertIsNone(decoder.winners)

        shared: dict = {"child": {}}
        actual = decoder.decode({"child": {"child": shared, "other": shared}}, Node)
        self.assertEqual(actual.child.child, actual.child.other)
        self.assertIsNot(actual.child.child, actual.child.other)

    def test_bind_dataclass_subclasses_with_temporary_data(self) -> None:
        @dataclass
        class Shape:
            x: int | None = field(default=None, metadata={"type": "Element"})

        @dataclass
        class Circle(Shape):
            radius: int | None = field(default=None, metadata={"type": "Element"})

        @dataclass
        class Square(Shape):
            side: int | None = field(default=None, metadata={"type": "Element"})

        @dataclass
        class Drawing:
            shapes: list[Shape] = field(
                default_factory=list, metadata={"type": "Element"}
            )

        @dataclass
        class NamedDrawing(Drawing): ...

        @dataclass
        class Album:
            drawing: Drawing | None = field(default=None, metadata={"type": "Element"})

        class LowerCaseDecoder(DictDecoder):
            def bind_complex_type(self, meta, var, data) -> object:
                data = {key.lower(): value for key, value in data.items()}
                return super().bind_complex_type(meta, var, data)

        shapes = [{"X": 1, "RADIUS": 2}, {"X": 1, "SIDE": 2}] * 10
        actual = LowerCaseDecoder().decode({"drawing": {"shapes": shapes}}, Album)
        expected = [Circle(x=1, radius=2), Square(x=1, side=2)] * 10
        self.assertEqual(expected, actual.drawing.shapes)

    def test_bind_dataclass_subclasses_with_wrapper(self) -> None:
        @dataclass
        class Shape:
            point: list[int] = field(
                default_factory=list,
                metadata={"type": "Element", "wrapper": "points"},
            )

        @dataclass
        class Circle(Shape):
            size: int | None = field(default=None, metadata={"type": "Element"})

        @dataclass
        class Drawing:
            shape: Shape = field(metadata={"type": "Element"})

        data = {"shape": {"points": {"point": [1, 2]}}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertEqual(Drawing(shape=Shape([1, 2])), actual)

        data = {"shape": {"points": {"point": [1]}, "size": 2}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertEqual(Drawing(shape=Circle([1], 2)), actual)

    def test_bind_dataclass_elements_with_subclass(self) -> None:
        @dataclass
        class Shape:
            name: str = field(metadata={"type": "Element"})

        @dataclass
        class Circle(Shape):
            size: int = field(metadata={"type": "Element"})

        choices = [{"name": "x", "type": int}, {"name": "shape", "type": Shape}]
        compound = make_dataclass(
            "Compound",
            [
                (
                    "choice",
                    list[object],
                    field(metadata={"type": "Elements", "choices": choices}),
                )
            ],
        )

        data = {"choice": [{"name": "a", "size": 1}, {"name": "b"}, 2]}
        actual = self.decoder.bind_dataclass(data, compound)
        self.assertEqual([Circle("a", 1), Shape("b"), 2], actual.choice)

    def test_bind_dataclass_prefers_declared_types_over_subclasses(self) -> None:
        @dataclass
        class Account:
            name: str = field(metadata={"type": "Element"})

        @dataclass
        class NumberedAccount(Account):
            number: int = field(metadata={"type": "Element"})

        @dataclass
        class Card:
            name: str = field(metadata={"type": "Element"})
            number: str = field(metadata={"type": "Element"})

        choices = [{"name": "account", "type": Account}, {"name": "card", "type": Card}]
        payment = make_dataclass(
            "Payment",
            [
                (
                    "choice",
                    object,
                    field(metadata={"type": "Elements", "choices": choices}),
                ),
            ],
        )

        @dataclass
        class Union:
            value: Account | Card = field(metadata={"type": "Element"})

        @dataclass
        class Wildcard:
            account: Account | None = field(default=None, metadata={"type": "Element"})
            card: Card | None = field(default=None, metadata={"type": "Element"})
            value: object = field(default=None, metadata={"type": "Wildcard"})

        card = {"name": "Ann", "number": "0042"}
        expected = Card("Ann", "0042")
        actual = self.decoder.bind_dataclass({"choice": card}, payment)
        self.assertEqual(expected, actual.choice)

        for clazz in (Union, Wildcard):
            with self.subTest(clazz=clazz.__name__):
                actual = self.decoder.bind_dataclass({"value": card}, clazz)
                self.assertEqual(expected, actual.value)

    def test_bind_dataclass_elements_error_lists_the_declared_types(self) -> None:
        @dataclass
        class Shape:
            name: str = field(metadata={"type": "Element"})

        @dataclass
        class Circle(Shape):
            size: int = field(metadata={"type": "Element"})

        choices = [{"name": "x", "type": int}, {"name": "shape", "type": Shape}]
        compound = make_dataclass(
            "Compound",
            [
                (
                    "choice",
                    object,
                    field(metadata={"type": "Elements", "choices": choices}),
                ),
            ],
        )

        with self.assertRaises(ParserError) as cm:
            self.decoder.bind_dataclass({"choice": {"nope": 1}}, compound)

        self.assertIn("Shape", str(cm.exception))
        self.assertNotIn("Circle", str(cm.exception))

    def test_bind_attributes(self) -> None:
        data = {"attrs": {"a": 1, "b": 2}, "index": 1}

        actual = self.decoder.bind_dataclass(data, AttrsType)
        self.assertEqual(data["attrs"], actual.attrs)
        self.assertIsNot(data["attrs"], actual.attrs)

    def test_bind_simple_type_with_wildcard_var(self) -> None:
        data = {"any": 1, "wildcard": 2}
        actual = self.decoder.bind_dataclass(data, ExtendedType)
        self.assertEqual(1, actual.any)
        self.assertEqual(2, actual.wildcard)

    def test_bind_simple_type_with_elements_var(self) -> None:
        data = {"choice": ["1.0", 1, ["1.2"], "{a}b"]}

        actual = self.decoder.bind_dataclass(data, ChoiceType)

        self.assertEqual(1.0, actual.choice[0])
        self.assertEqual(1, actual.choice[1])
        self.assertEqual([Decimal("1.2")], actual.choice[2])
        self.assertEqual(QName("{a}b"), actual.choice[3])
        self.assertIsInstance(actual.choice[3], QName)

        data = {"choice": ["!NotAQname"]}
        with self.assertRaises(ParserError) as cm:
            self.decoder.bind_dataclass(data, ChoiceType)

        self.assertEqual(
            "Failed to bind '!NotAQname' to ChoiceType.choice field",
            str(cm.exception),
        )

    def test_bind_simple_type_with_optional_elements_var(self) -> None:
        data = {"a_or_b": None}
        actual = self.decoder.bind_dataclass(data, OptionalChoiceType)
        self.assertIsNone(actual.a_or_b)

    def test_bind_any_element(self) -> None:
        data = {
            "wildcard": {
                "qname": "a",
                "text": 1,
                "tail": None,
                "children": [],
                "attributes": {},
            }
        }
        self.assertEqual(
            ExtendedType(wildcard=AnyElement(qname="a", text="1")),
            self.decoder.bind_dataclass(data, ExtendedType),
        )

    def test_bind_choice_dataclass(self) -> None:
        data = {"choice": [{"x": 1}, {"x": 1, "y": "a"}]}
        expected = ChoiceType(choice=[TypeA(x=1), TypeB(x=1, y="a")])
        self.assertEqual(expected, self.decoder.bind_dataclass(data, ChoiceType))

    def test_bind_derived_value_with_choice_var(self) -> None:
        data = {
            "choice": [
                {
                    "qname": "b",
                    "type": None,
                    "value": {
                        "x": "1",
                        "y": "a",
                    },
                }
            ]
        }
        expected = ChoiceType(
            choice=[
                DerivedElement(
                    qname="b",
                    value=TypeB(x=1, y="a"),
                )
            ]
        )
        self.assertEqual(expected, self.decoder.bind_dataclass(data, ChoiceType))

        with self.assertRaises(ParserError) as cm:
            data["choice"][0]["qname"] = "nope"
            self.decoder.bind_dataclass(data, ChoiceType)

        self.assertEqual(
            "Unable to locate compound element ChoiceType.choice[nope]",
            str(cm.exception),
        )

    def test_bind_derived_value_with_simple_type(self) -> None:
        data = {"choice": [{"qname": "float", "value": 1, "type": None}]}

        actual = self.decoder.bind_dataclass(data, ChoiceType)
        expected = ChoiceType(choice=[DerivedElement(qname="float", value=1)])
        self.assertEqual(expected, actual)

    def test_bind_wildcard_dataclass(self) -> None:
        data = {"a": None, "wildcard": {"x": 1}}
        expected = ExtendedType(wildcard=TypeA(x=1))
        self.assertEqual(expected, self.decoder.bind_dataclass(data, ExtendedType))

    def test_bind_wildcard_with_derived_dataclass(self) -> None:
        data = {
            "wildcard": {
                "qname": "b",
                "type": "{xsdata}TypeB",
                "value": {
                    "x": "1",
                    "y": "a",
                },
            }
        }
        expected = ExtendedType(
            wildcard=DerivedElement(
                qname="b", value=TypeB(x=1, y="a"), type="{xsdata}TypeB"
            )
        )
        self.assertEqual(expected, self.decoder.bind_dataclass(data, ExtendedType))

    def test_bind_any_type_with_derived_dataclass(self) -> None:
        data = {
            "any": {
                "qname": "any",
                "type": None,
                "value": {"x": "1"},
            }
        }
        expected = ExtendedType(any=DerivedElement(qname="any", value=TypeA(x=1)))
        self.assertEqual(expected, self.decoder.bind_dataclass(data, ExtendedType))

        with self.assertRaises(ParserError) as cm:
            data["any"]["type"] = "notexists"
            self.decoder.bind_dataclass(data, ExtendedType)

        self.assertEqual("Unable to locate xsi:type `notexists`", str(cm.exception))

    def test_bind_text_with_unions(self) -> None:
        @dataclass
        class Fixture:
            x: list[int | float | str | bool] = field(metadata={"tokens": True})

        values = ["foo", 12.2, "12.2", 12, "12", True, "false"]

        result = self.decoder.decode({"x": values}, Fixture)
        expected = ["foo", 12.2, 12.2, 12, 12, True, False]
        self.assertEqual({"x": expected}, asdict(result))

    def test_bind_text_with_enum_of_lists(self) -> None:
        class Size(Enum):
            SMALL = (1, 2)
            LARGE = (3, 4)

        @dataclass
        class Fixture:
            one: Size | None = field(default=None)
            many: list[Size] = field(default_factory=list)

        data = {"one": [1, 2], "many": [[3, 4], [1, 2]]}
        actual = self.decoder.decode(data, Fixture)
        self.assertEqual(Fixture(Size.SMALL, [Size.LARGE, Size.SMALL]), actual)

    def test_find_var(self) -> None:
        meta = self.decoder.context.build(TypeB)
        xml_vars = meta.get_all_vars()

        self.assertEqual(xml_vars[0], self.decoder.find_var(xml_vars, "x", 1))
        self.assertIsNone(self.decoder.find_var(xml_vars, "x", [1, 2]))

        meta = self.decoder.context.build(ExtendedType)
        xml_vars = meta.get_all_vars()
        self.assertIsNone(self.decoder.find_var(xml_vars, "a", [1, 2]))
        self.assertEqual(xml_vars[0], self.decoder.find_var(xml_vars, "a", {"x": 1}))

        meta = self.decoder.context.build(Wrapper)
        xml_vars = meta.get_all_vars()
        self.assertIsNone(self.decoder.find_var(xml_vars, "charlies", {}))
        self.assertIsNone(self.decoder.find_var(xml_vars, "bravos", {"bravo": 1}))
        self.assertEqual(
            xml_vars[0], self.decoder.find_var(xml_vars, "alphas", {"alpha": "foo"})
        )

        var = XmlVarFactory.create("x", tokens_factory=list, nillable=True)
        self.assertEqual(var, self.decoder.find_var([var], "x", None))

        var.list_element = True
        self.assertIsNone(self.decoder.find_var([var], "x", None))

        tokens = XmlVarFactory.create("b", tokens_factory=list)
        var = XmlVarFactory.create(
            "x", xml_type=XmlType.ELEMENTS, elements={"b": tokens}
        )
        self.assertEqual(var, self.decoder.find_var([var], "x", ["1", "2"]))
