import json
from dataclasses import asdict
from decimal import Decimal
from enum import Enum, StrEnum
from unittest import mock
from xml.etree.ElementTree import QName

from tests import fixtures_dir, make
from tests.fixtures.xsd.books import BookForm, Books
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
        path = fixtures_dir.joinpath("xsd/books/books.json")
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
        path = fixtures_dir.joinpath("xsd/books/books.json")
        data = json.loads(path.read_text())
        book_list = data["book"]

        books = self.decoder.decode(book_list, list[BookForm])
        self.assertIsInstance(books, list)
        self.assertEqual(2, len(books))
        self.assertIsInstance(books[0], BookForm)
        self.assertIsInstance(books[1], BookForm)

    def test_decode_with_unknown_class(self) -> None:
        path = fixtures_dir.joinpath("xsd/books/books.json")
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
        TypeA = make.model("TypeA", x=int)
        json_str = {"x": "foo"}
        self.decoder.config.fail_on_converter_warnings = True
        with self.assertRaises(ParserError) as cm:
            self.decoder.decode(json_str, TypeA)

        self.assertEqual(
            "Failed to convert value for `TypeA.x`\n  `foo` is not a valid `int`",
            str(cm.exception),
        )

    def test_decode_wrapper(self) -> None:
        Charlie = make.model(
            "Charlie", value=str, lang=make.attribute(object | None, default=None)
        )
        Wrapper = make.model(
            "Wrapper",
            options={"kw_only": True},
            alphas=make.element(str, wrapper="alphas", name="alpha"),
            bravos=make.element(
                list[int], default_factory=list, wrapper="bravos", name="bravo"
            ),
            charlies=make.element(
                list[Charlie], default_factory=list, wrapper="charlies", name="charlie"
            ),
            bravo=make.element(list[int]),
            delta=make.element(list[int], wrapper="delta"),
        )
        data = {
            "alphas": {"alpha": "value"},
            "bravos": {"bravo": [1, 2]},
            "charlies": {
                "charlie": [
                    {"value": "first", "lang": "en"},
                    {"value": "second", "lang": "en"},
                ]
            },
            "bravo": [3],
            "delta": {"delta": [4]},
        }

        actual = self.decoder.decode(data, Wrapper)
        expected = Wrapper(
            alphas="value",
            bravos=[1, 2],
            charlies=[
                Charlie(value="first", lang="en"),
                Charlie(value="second", lang="en"),
            ],
            bravo=[3],
            delta=[4],
        )
        self.assertEqual(expected, actual)

    def test_verify_type(self) -> None:
        TypeA = make.model("TypeA", x=int)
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
                None | TypeA,
                f"Invalid clazz argument: {None | TypeA}",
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
        TypeA = make.model("TypeA", x=int)
        with self.assertRaises(ParserError) as cm:
            self.decoder.bind_dataclass({"x": {"a": 1}}, TypeA)

        self.assertEqual(
            "Failed to bind object with properties(['a']) to TypeA.x field",
            str(cm.exception),
        )

    def test_bind_dataclass_with_required_fields(self) -> None:
        TypeD = make.model("TypeD", x=int, y=str, z=bool | None)
        obj = self.decoder.bind_dataclass({"x": 1, "y": "a", "z": None}, TypeD)

        self.assertEqual(1, obj.x)
        self.assertEqual("a", obj.y)
        self.assertIsNone(obj.z)

        with self.assertRaises(ParserError):
            self.decoder.bind_dataclass({"x": 1, "y": "a"}, TypeD)

    def test_bind_dataclass_with_fixed_field(self) -> None:
        FixedType = make.model(
            "FixedType", value=make.var(str, init=False, default="abc")
        )
        obj = self.decoder.bind_dataclass({"value": "abc"}, FixedType)
        self.assertEqual("abc", obj.value)

        with self.assertRaises(ParserError):
            self.decoder.bind_dataclass({"value": "abcd"}, FixedType)

    def test_bind_dataclass_with_missing_text(self) -> None:
        fixture = make.model("Fixture", value=make.text(str))
        data = {}

        obj = self.decoder.bind_dataclass(data, fixture)
        self.assertEqual(fixture(value=""), obj)
        self.assertEqual({}, data)

        fixture = make.model("Fixture", value=make.text(int))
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
        TypeA = make.model("TypeA", x=int)
        TypeB = make.model("TypeB", x=int, y=str)
        TypeC = make.model("TypeC", x=int, y=str, z=float)
        TypeD = make.model("TypeD", x=int, y=str, z=bool | None)
        UnionType = make.model("UnionType", element=TypeA | TypeB | TypeC | TypeD)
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
        BaseA = make.model("BaseA", x=str)
        BaseB = make.model("BaseB", BaseA, y=str)
        BaseC = make.model("BaseC", BaseB, z=str)
        BaseType = make.model("BaseType", element=BaseA)
        data = {"element": {"x": "1", "y": "foo", "z": "1.0"}}
        actual = self.decoder.bind_dataclass(data, BaseType)

        self.assertIsInstance(actual.element, BaseC)

    def test_bind_dataclass_subclasses_with_tied_scores(self) -> None:
        Shape = make.model("Shape", name=make.element(str))

        Circle = make.model("Circle", Shape, size=make.element(int))

        _Disc = make.model("Disc", Circle)

        Square = make.model("Square", Shape, size=make.element(int))

        Drawing = make.model("Drawing", shape=make.element(Shape))

        data = {"shape": {"name": "a"}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertIs(Shape, type(actual.shape))

        data = {"shape": {"name": "a", "size": 1}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertIs(Square, type(actual.shape))

    def test_bind_dataclass_subclasses_with_same_name(self) -> None:
        Shape = make.model("Shape", name=make.element(str))

        variants = [
            make.model("Variant", Shape, **{name: make.element(int)})
            for name in ("size", "radius")
        ]

        Drawing = make.model("Drawing", shape=make.element(Shape))

        data = {"shape": {"name": "a", "size": 1}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertIs(variants[0], type(actual.shape))

        data = {"shape": {"name": "a", "radius": 1}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertIs(variants[1], type(actual.shape))

    def test_bind_dataclass_subclasses_with_slots(self) -> None:
        Shape = make.model("Shape", options={"slots": True}, name=make.element(str))

        Circle = make.model(
            "Circle", Shape, options={"slots": True}, size=make.element(int)
        )

        Drawing = make.model(
            "Drawing", options={"slots": True}, shape=make.element(Shape)
        )

        data = {"shape": {"name": "a", "size": 1}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertIs(Circle, type(actual.shape))

    def test_bind_dataclass_elements_with_tied_scores(self) -> None:
        types = [
            make.model(name, x=make.element(int))
            for name in ("First", "Second", "Third", "Fourth")
        ]
        choices = [{"name": tp.__name__, "type": tp} for tp in types]
        compound = make.model("Compound", choice=make.elements(object, choices=choices))

        actual = self.decoder.bind_dataclass({"choice": {"x": 1}}, compound)
        self.assertIs(types[0], type(actual.choice))

    def test_bind_dataclass_ignores_defaults_in_scores(self) -> None:
        Shape = make.model("Shape", name=make.element(str))

        Polygon = make.model(
            "Polygon",
            Shape,
            points=make.element(list[int], default_factory=list),
            kind=make.attribute(str, default="polygon"),
        )

        Drawing = make.model(
            "Drawing",
            shape=make.element(Shape),
            union=make.element(Polygon | Shape | None, default=None),
        )

        data = {"shape": {"name": "a"}, "union": {"name": "a"}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertEqual(Drawing(shape=Shape("a"), union=Shape("a")), actual)

        data = {"shape": {"name": "a", "points": []}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertEqual(Drawing(shape=Polygon("a")), actual)

    def test_bind_dataclass_subclasses_with_the_same_fields(self) -> None:
        Shape = make.model("Shape", size=make.element(int))

        Circle = make.model("Circle", Shape)

        Label = make.model("Label", Shape, size=make.element(int | str))

        _Title = make.model("Title", Label)

        Caption = make.model("Caption", Shape, size=make.element(int | str))

        Drawing = make.model("Drawing", shape=make.element(Shape))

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

        choice = {"name": "a", "type": int, "nillable": True}
        clazz = make.model(
            "Sample",
            text=make.element(str, default=""),
            tokens=make.element(list[str], default_factory=list, tokens=True),
            items=make.element(list[str], default_factory=list),
            size=make.element(Size, default=Size.BIG),
            number=make.element(int, default=1),
            name=make.element(str | None, default=None),
            choice=make.elements(int | None, default=None, choices=(choice,)),
            five=make.elements(
                int | None, default=None, choices=({**choice, "default": 5},)
            ),
        )
        meta = self.decoder.context.build(clazz)
        class_type = self.decoder.context.class_type

        self.assertEqual(0, self.decoder.best_score(meta, {}))
        for key, value, expected in (
            ("text", "a", 1),
            ("size", "big", 1),
            ("size", None, 1),
            ("number", "1", 1.5),
            ("number", None, 1.5),
            ("name", None, 0),
            ("tokens", ["a", "b"], 1.5),
            ("tokens", [], 0),
            ("items", ["a"], 1.5),
            ("items", [], 0),
            ("choice", None, 0),
            ("five", None, 1.5),
        ):
            with self.subTest(key=key, value=value):
                data = {key: value}
                obj = self.decoder.bind_dataclass(data, clazz)
                self.assertEqual(expected, class_type.score_object(obj, {key}))
                self.assertEqual(expected, self.decoder.best_score(meta, data))

    def test_bind_dataclass_subclasses_remembers_the_nested_classes(self) -> None:
        Node = make.model(
            "Node",
            child=make.element("Node | None", default=None),
            other=make.element("Node | None", default=None),
        )

        First = make.model("First", Node)

        Second = make.model("Second", Node)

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

    def test_decode_remembers_the_subclasses_per_document(self) -> None:
        Shape = make.model("Shape", size=make.element(int | None, default=None))

        Circle = make.model(
            "Circle", Shape, radius=make.element(int | None, default=None)
        )

        Drawing = make.model("Drawing", shapes=make.element(list[Shape]))

        data = {"shapes": [{"size": 1, "radius": 2}, {"size": 3, "radius": 4}]}
        with (
            mock.patch.object(
                XmlContext, "get_subclasses", side_effect=XmlContext.get_subclasses
            ) as get_subclasses,
            mock.patch.object(
                DictDecoder, "best_score", side_effect=DictDecoder.best_score
            ) as best_score,
        ):
            actual = self.decoder.decode(data, Drawing)

        self.assertEqual([Circle(1, 2), Circle(3, 4)], actual.shapes)
        self.assertEqual(1, get_subclasses.mock_calls.count(mock.call(Shape)))
        self.assertEqual(1, best_score.call_count)

        Square = make.model(
            "Square", Shape, side=make.element(int | None, default=None)
        )
        actual = self.decoder.decode({"shapes": [{"side": 1}]}, Drawing)
        self.assertEqual([Square(side=1)], actual.shapes)
        self.assertEqual(1, len(self.decoder.candidates))

    def test_decode_compares_candidates_per_type_of_values(self) -> None:
        items = make.element(list[str], default_factory=list)
        Label = make.model(
            "Label",
            value=make.element(str | None, default=None),
            items=items,
            extra=make.element(str | None, default=None),
        )

        Number = make.model(
            "Number", value=make.element(int | None, default=None), items=items
        )

        Report = make.model("Report", values=make.element(list[Label | Number]))

        # Number can only win the second one of each pair with a new best score
        data = [{"value": None}, {"value": 2}, {"items": []}, {"items": ["a"]}]
        actual = self.decoder.decode({"values": data}, Report)
        expected = [Number(), Number(2), Number(), Number(items=["a"])]
        self.assertEqual(expected, actual.values)

    def test_bind_dataclass_subclasses_with_temporary_data(self) -> None:
        Shape = make.model("Shape", x=make.element(int | None, default=None))

        Circle = make.model(
            "Circle", Shape, radius=make.element(int | None, default=None)
        )

        Square = make.model(
            "Square", Shape, side=make.element(int | None, default=None)
        )

        Drawing = make.model(
            "Drawing", shapes=make.element(list[Shape], default_factory=list)
        )

        _NamedDrawing = make.model("NamedDrawing", Drawing)

        Album = make.model("Album", drawing=make.element(Drawing | None, default=None))

        class LowerCaseDecoder(DictDecoder):
            def bind_complex_type(self, meta, var, data) -> object:
                data = {key.lower(): value for key, value in data.items()}
                return super().bind_complex_type(meta, var, data)

        shapes = [{"X": 1, "RADIUS": 2}, {"X": 1, "SIDE": 2}] * 10
        actual = LowerCaseDecoder().decode({"drawing": {"shapes": shapes}}, Album)
        expected = [Circle(x=1, radius=2), Square(x=1, side=2)] * 10
        self.assertEqual(expected, actual.drawing.shapes)

    def test_bind_dataclass_subclasses_with_wrapper(self) -> None:
        Shape = make.model(
            "Shape",
            point=make.element(list[int], default_factory=list, wrapper="points"),
        )

        Circle = make.model(
            "Circle", Shape, size=make.element(int | None, default=None)
        )

        Drawing = make.model("Drawing", shape=make.element(Shape))

        data = {"shape": {"points": {"point": [1, 2]}}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertEqual(Drawing(shape=Shape([1, 2])), actual)

        data = {"shape": {"points": {"point": [1]}, "size": 2}}
        actual = self.decoder.bind_dataclass(data, Drawing)
        self.assertEqual(Drawing(shape=Circle([1], 2)), actual)

    def test_bind_dataclass_elements_with_subclass(self) -> None:
        Shape = make.model("Shape", name=make.element(str))

        Circle = make.model("Circle", Shape, size=make.element(int))

        choices = [{"name": "x", "type": int}, {"name": "shape", "type": Shape}]
        compound = make.model(
            "Compound", choice=make.elements(list[object], choices=choices)
        )

        data = {"choice": [{"name": "a", "size": 1}, {"name": "b"}, 2]}
        actual = self.decoder.bind_dataclass(data, compound)
        self.assertEqual([Circle("a", 1), Shape("b"), 2], actual.choice)

    def test_bind_dataclass_prefers_declared_types_over_subclasses(self) -> None:
        Account = make.model("Account", name=make.element(str))

        _NumberedAccount = make.model(
            "NumberedAccount", Account, number=make.element(int)
        )

        Card = make.model("Card", name=make.element(str), number=make.element(str))

        choices = [{"name": "account", "type": Account}, {"name": "card", "type": Card}]
        payment = make.model("Payment", choice=make.elements(object, choices=choices))

        Union = make.model("Union", value=make.element(Account | Card))

        Wildcard = make.model(
            "Wildcard",
            account=make.element(Account | None, default=None),
            card=make.element(Card | None, default=None),
            value=make.wildcard(object, default=None),
        )

        card = {"name": "Ann", "number": "0042"}
        expected = Card("Ann", "0042")
        actual = self.decoder.bind_dataclass({"choice": card}, payment)
        self.assertEqual(expected, actual.choice)

        for clazz in (Union, Wildcard):
            with self.subTest(clazz=clazz.__name__):
                actual = self.decoder.bind_dataclass({"value": card}, clazz)
                self.assertEqual(expected, actual.value)

    def test_bind_dataclass_elements_error_lists_the_declared_types(self) -> None:
        Shape = make.model("Shape", name=make.element(str))

        _Circle = make.model("Circle", Shape, size=make.element(int))

        choices = [{"name": "x", "type": int}, {"name": "shape", "type": Shape}]
        compound = make.model("Compound", choice=make.elements(object, choices=choices))

        with self.assertRaises(ParserError) as cm:
            self.decoder.bind_dataclass({"choice": {"nope": 1}}, compound)

        self.assertIn("Shape", str(cm.exception))
        self.assertNotIn("Circle", str(cm.exception))

    def test_bind_attributes(self) -> None:
        AttrsType = make.model(
            "AttrsType",
            index=make.attribute(int),
            attrs=make.attributes(dict[str, str]),
        )
        data = {"attrs": {"a": 1, "b": 2}, "index": 1}

        actual = self.decoder.bind_dataclass(data, AttrsType)
        self.assertEqual(data["attrs"], actual.attrs)
        self.assertIsNot(data["attrs"], actual.attrs)

    def test_bind_simple_type_with_wildcard_var(self) -> None:
        ExtendedType = make.model(
            "ExtendedType",
            any=make.element(object | None, default=None),
            wildcard=make.wildcard(object | None, default=None),
        )
        data = {"any": 1, "wildcard": 2}
        actual = self.decoder.bind_dataclass(data, ExtendedType)
        self.assertEqual(1, actual.any)
        self.assertEqual(2, actual.wildcard)

    def test_bind_simple_type_with_elements_var(self) -> None:
        ChoiceType = make.model(
            "ChoiceType",
            choice=make.elements(
                list[object],
                choices=(
                    {"name": "int", "type": int},
                    {"name": "float", "type": float},
                    {"name": "qname", "type": QName},
                    {
                        "name": "tokens",
                        "type": list[Decimal],
                        "tokens": True,
                        "default_factory": list,
                    },
                ),
            ),
        )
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
        TypeA = make.model("TypeA", x=int)
        TypeB = make.model("TypeB", x=int, y=str)
        OptionalChoiceType = make.model(
            "OptionalChoiceType",
            a_or_b=make.elements(
                object | None,
                choices=({"name": "a", "type": TypeA}, {"name": "b", "type": TypeB}),
            ),
        )

        data = {"a_or_b": None}
        actual = self.decoder.bind_dataclass(data, OptionalChoiceType)
        self.assertIsNone(actual.a_or_b)

    def test_bind_any_element(self) -> None:
        ExtendedType = make.model(
            "ExtendedType", wildcard=make.wildcard(object | None, default=None)
        )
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
        TypeA = make.model("TypeA", x=int)
        TypeB = make.model("TypeB", x=int, y=str)
        ChoiceType = make.model(
            "ChoiceType",
            choice=make.elements(
                list[object],
                choices=(
                    {"name": "a", "type": TypeA},
                    {"name": "b", "type": TypeB},
                ),
            ),
        )
        data = {"choice": [{"x": 1}, {"x": 1, "y": "a"}]}
        expected = ChoiceType(choice=[TypeA(x=1), TypeB(x=1, y="a")])
        self.assertEqual(expected, self.decoder.bind_dataclass(data, ChoiceType))

    def test_bind_derived_value_with_choice_var(self) -> None:
        TypeA = make.model("TypeA", x=int)
        TypeB = make.model("TypeB", x=int, y=str)
        ChoiceType = make.model(
            "ChoiceType",
            choice=make.elements(
                list[object],
                choices=(
                    {"name": "a", "type": TypeA},
                    {"name": "b", "type": TypeB},
                ),
            ),
        )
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
        ChoiceType = make.model(
            "ChoiceType",
            choice=make.elements(
                list[object],
                choices=(
                    {"name": "int", "type": int},
                    {"name": "float", "type": float},
                ),
            ),
        )
        data = {"choice": [{"qname": "float", "value": 1, "type": None}]}

        actual = self.decoder.bind_dataclass(data, ChoiceType)
        expected = ChoiceType(choice=[DerivedElement(qname="float", value=1)])
        self.assertEqual(expected, actual)

    def test_bind_derived_value_with_xsi_type(self) -> None:
        Base = make.model("Base", x=int)
        Item = make.model("Item", Base, child=make.element("Item | None", default=None))
        Sub = make.model("Sub", Item)
        Sibling = make.model("Sibling", Base)
        Other = make.model("Other", x=int)
        make.model("Item", Base)
        Root = make.model(
            "Root",
            one=make.element(Item | None, default=None),
            union=make.element(Item | Other | str | None, default=None),
            text=make.element(str | None, default=None),
        )
        self.decoder.config.globalns = {"Item": Item}

        data = {"qname": "one", "type": "Sub", "value": {"x": 1}}
        self.assertIs(Sub, type(self.decoder.bind_dataclass(data, Item).value))

        for name, xsi_type, clazz in (
            ("one", "Item", Item),
            ("one", "Sub", Sub),
            ("one", "Sibling", Sibling),
            ("one", "Other", Item),
            ("union", "Sub", Sub),
            ("union", "Other", Other),
            ("union", "Unknown", Other),
        ):
            with self.subTest(name=name, xsi_type=xsi_type):
                data = {name: {"qname": name, "type": xsi_type, "value": {"x": 1}}}
                actual = getattr(self.decoder.bind_dataclass(data, Root), name)
                self.assertIs(clazz, type(actual.value))

        for name, message in (
            ("one", "Unknown property Item.y"),
            (
                "text",
                "Failed to bind object with properties(['y']) to Root.text field",
            ),
        ):
            with self.subTest(name=name), self.assertRaises(ParserError) as cm:
                data = {name: {"qname": name, "type": "Item", "value": {"y": 1}}}
                self.decoder.bind_dataclass(data, Root)

            self.assertEqual(message, str(cm.exception))

    def test_bind_wildcard_dataclass(self) -> None:
        TypeA = make.model("TypeA", x=int)
        ExtendedType = make.model(
            "ExtendedType",
            a=make.element(TypeA | None, default=None),
            wildcard=make.wildcard(object | None, default=None),
        )
        data = {"a": None, "wildcard": {"x": 1}}
        expected = ExtendedType(wildcard=TypeA(x=1))
        self.assertEqual(expected, self.decoder.bind_dataclass(data, ExtendedType))

    def test_bind_wildcard_with_derived_dataclass(self) -> None:
        TypeB = make.model("TypeB", meta={"target_namespace": "xsdata"}, x=int, y=str)
        ExtendedType = make.model(
            "ExtendedType", wildcard=make.wildcard(object | None, default=None)
        )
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
        TypeA = make.model("TypeA", x=int)
        ExtendedType = make.model(
            "ExtendedType",
            a=make.element(TypeA | None, default=None),
            any=make.element(object | None, default=None),
        )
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
        Fixture = make.model(
            "Fixture", x=make.var(list[int | float | str | bool], tokens=True)
        )

        values = ["foo", 12.2, "12.2", 12, "12", True, "false"]

        result = self.decoder.decode({"x": values}, Fixture)
        expected = ["foo", 12.2, 12.2, 12, 12, True, False]
        self.assertEqual({"x": expected}, asdict(result))

    def test_bind_text_with_enum_of_lists(self) -> None:
        class Size(Enum):
            SMALL = (1, 2)
            LARGE = (3, 4)

        Fixture = make.model(
            "Fixture",
            one=make.var(Size | None, default=None),
            many=make.var(list[Size], default_factory=list),
        )

        data = {"one": [1, 2], "many": [[3, 4], [1, 2]]}
        actual = self.decoder.decode(data, Fixture)
        self.assertEqual(Fixture(Size.SMALL, [Size.LARGE, Size.SMALL]), actual)

    def test_find_var(self) -> None:
        TypeA = make.model("TypeA", x=int)
        TypeB = make.model("TypeB", x=int, y=str)
        ExtendedType = make.model(
            "ExtendedType", a=make.element(TypeA | None, default=None)
        )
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
        self.assertIsNone(self.decoder.find_var(xml_vars, "alphas", ["alpha"]))
        self.assertIsNone(self.decoder.find_var(xml_vars, "other", {"alpha": "foo"}))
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
