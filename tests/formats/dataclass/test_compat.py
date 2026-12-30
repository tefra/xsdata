from unittest import TestCase, mock

from tests import make
from xsdata.exceptions import XmlContextError
from xsdata.formats.dataclass.compat import Dataclasses
from xsdata.formats.dataclass.parsers import DictDecoder, XmlParser
from xsdata.formats.dataclass.parsers.config import ParserConfig


class ClassTypeTests(TestCase):
    def test_create(self) -> None:
        TypeA = make.model("TypeA", x=int)
        class_type = Dataclasses()
        self.assertEqual(TypeA(1), class_type.create(TypeA, {"x": 1}))

    def test_parsers_create_models_with_the_class_type(self) -> None:
        TypeA = make.model("TypeA", x=int)
        with mock.patch.object(Dataclasses, "create", return_value=TypeA(2)) as create:
            xml = XmlParser().from_string("<TypeA>1</TypeA>", TypeA)
            obj = DictDecoder().decode({"x": 1}, TypeA)

        self.assertEqual([TypeA(2), TypeA(2)], [xml, obj])
        create.assert_has_calls([mock.call(TypeA, {"x": 1})] * 2)

    def test_parsers_prefer_the_config_class_factory(self) -> None:
        TypeA = make.model("TypeA", x=int)
        config = ParserConfig(class_factory=lambda clazz, params: clazz(x=3))

        xml = XmlParser(config=config).from_string("<TypeA>1</TypeA>", TypeA)
        obj = DictDecoder(config=config).decode({"x": 1}, TypeA)

        self.assertEqual([TypeA(3), TypeA(3)], [xml, obj])

    def test_score_object(self) -> None:
        TypeC = make.model(
            "TypeC",
            x=int,
            y=str,
            z=float,
            fixed=make.var(str, init=False, default="ignored"),
        )
        class_type = Dataclasses()
        self.assertEqual(-1.0, class_type.score_object(None))

        obj = TypeC(1, "1", 1.1)
        self.assertEqual(5.0, class_type.score_object(obj))

        self.assertEqual(-1, class_type.score_object(None))
        self.assertEqual(1.0, class_type.score_object("a"))
        self.assertEqual(1.5, class_type.score_object(2.9))
        self.assertEqual(1.5, class_type.score_object(0))
        self.assertEqual(1.5, class_type.score_object(False))
        self.assertEqual(1.0, class_type.score_object(""))
        self.assertEqual(1.5, class_type.score_object([0]))
        for empty in ([], (), {}):
            self.assertEqual(0.0, class_type.score_object(empty))


class DataclassesTests(TestCase):
    def test_is_model(self) -> None:
        TypeA = make.model("TypeA", x=int)
        class_type = Dataclasses()
        self.assertTrue(class_type.is_model(TypeA))
        self.assertTrue(class_type.is_model(TypeA(1)))
        self.assertFalse(class_type.is_model(1))

    def test_verify_model(self) -> None:
        TypeA = make.model("TypeA", x=int)
        class_type = Dataclasses()
        class_type.verify_model(TypeA)

        with self.assertRaises(XmlContextError) as cm:
            class_type.verify_model(int)

        self.assertEqual(f"Type '{int}' is not a dataclass.", str(cm.exception))
