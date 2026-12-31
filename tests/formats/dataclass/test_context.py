import copy
import sys
from pathlib import Path
from types import ModuleType
from unittest import mock

from tests import make
from tests.fixtures.xml.artists import Artist, BeginArea
from tests.fixtures.xsd.books import BookForm, BooksForm
from xsdata.formats.dataclass.context import XmlContext
from xsdata.models.enums import DataType
from xsdata.utils.testing import FactoryTestCase, XmlMetaFactory


class XmlContextTests(FactoryTestCase):
    def setUp(self) -> None:
        self.ctx = XmlContext()
        self.ctx.reset()
        super().setUp()

    @mock.patch.object(XmlContext, "find_subclass")
    @mock.patch.object(XmlContext, "build")
    def test_fetch(self, mock_build, mock_find_subclass) -> None:
        meta = XmlMetaFactory.create(clazz=Artist, qname="Artist")
        mock_build.return_value = meta
        actual = self.ctx.fetch(Artist, "foo")
        self.assertEqual(meta, actual)
        self.assertEqual(0, mock_find_subclass.call_count)
        mock_build.assert_called_once_with(Artist, "foo", None)

    @mock.patch.object(XmlContext, "find_subclass")
    @mock.patch.object(XmlContext, "build")
    def test_fetch_with_xsi_type_and_subclass_not_found(
        self, mock_build, mock_find_subclass
    ) -> None:
        meta = XmlMetaFactory.create(
            clazz=Artist,
            qname="Artist",
            target_qname="Artist",
            nillable=False,
        )

        mock_build.return_value = meta
        mock_find_subclass.return_value = None
        actual = self.ctx.fetch(Artist, xsi_type="foo")
        self.assertEqual(meta, actual)
        mock_find_subclass.assert_called_once_with(Artist, "foo")

    @mock.patch.object(XmlContext, "find_subclass")
    @mock.patch.object(XmlContext, "build")
    def test_fetch_with_xsi_type_and_subclass_found(
        self, mock_build, mock_find_subclass
    ) -> None:
        meta = XmlMetaFactory.create(clazz=Artist)
        xsi_meta = copy.deepcopy(meta)
        xsi_meta.qname = "XsiType"

        mock_build.side_effect = [meta, xsi_meta]
        mock_find_subclass.return_value = xsi_meta
        actual = self.ctx.fetch(Artist, xsi_type="foo")
        self.assertEqual(xsi_meta, actual)
        mock_find_subclass.assert_called_once_with(Artist, "foo")

    def test_build_xsi_cache_with_other_threads(self) -> None:
        def walk(_: type) -> list[type]:
            # Another thread reads the cache and imports a module
            self.assertIn("old", self.ctx.xsi_cache)
            sys.modules["late"] = ModuleType("late")
            return [BooksForm]

        self.ctx.xsi_cache["old"].append(BookForm)
        with (
            mock.patch.dict(sys.modules),
            mock.patch.object(XmlContext, "get_subclasses", side_effect=walk),
        ):
            self.ctx.build_xsi_cache()
            self.assertEqual(len(sys.modules) - 1, self.ctx.sys_modules)

        self.assertEqual([[BooksForm]], list(self.ctx.xsi_cache.values()))

    def test_find(self) -> None:
        self.assertIsNone(self.ctx.find_type(str(DataType.FLOAT)))
        self.assertEqual(BookForm, self.ctx.find_type("{urn:books}BookForm"))

        self.ctx.xsi_cache["{urn:books}BookForm"].append(BooksForm)
        self.assertEqual(BooksForm, self.ctx.find_type("{urn:books}BookForm"))

    def test_find_type_by_fields(self) -> None:
        field_names = {"id", "name", "sort-name"}
        self.assertEqual(BeginArea, self.ctx.find_type_by_fields(field_names))

        field_names.update({"please", "dont", "exist"})  # Test matching with more
        self.assertIsNone(self.ctx.find_type_by_fields(field_names))

    def test_local_names_match_remove_clazz_from_cache_on_error(self) -> None:
        undefined = make.model("UndefinedType", content="Literal['yes']")
        unsupported = make.model("UndefinedType", content=Path)
        uncached = make.model("Uncached", content=Path)

        builder = self.ctx.get_builder()
        for clazz in (undefined, unsupported):
            meta = builder.build_class_meta(clazz)
            self.ctx.xsi_cache[meta.target_qname].append(clazz)

        types = self.ctx.xsi_cache["UndefinedType"]
        self.assertFalse(self.ctx.local_names_match({"content"}, undefined))
        self.assertFalse(self.ctx.local_names_match({"content"}, undefined))
        self.assertFalse(self.ctx.local_names_match({"content"}, unsupported))
        self.assertFalse(self.ctx.local_names_match({"content"}, uncached))

        self.assertEqual([], self.ctx.xsi_cache["UndefinedType"])
        # Another loop can be in the middle of the same list
        self.assertEqual([undefined, unsupported], types)

    def test_find_subclass(self) -> None:
        a = make.model("A")
        b = make.model("B", a)
        c = make.model("C", a)
        make.model("Other")  # Included in the locals

        self.assertEqual(b, self.ctx.find_subclass(a, "B"))
        self.assertEqual(b, self.ctx.find_subclass(c, "B"))
        self.assertIsNone(self.ctx.find_subclass(b, "A"))
        self.assertIsNone(self.ctx.find_subclass(c, "A"))
        self.assertIsNone(self.ctx.find_subclass(c, "Unknown"))
        self.assertIsNone(self.ctx.find_subclass(c, "Other"))

    def test_find_subclass_with_slots(self) -> None:
        a = make.model("A", options={"slots": True}, x=int)
        b = make.model("B", a, options={"slots": True}, x=int)

        # Hold on to the class that slots replaced, or it might get collected
        replaced, latest = a.__subclasses__()
        self.assertIsNot(b, replaced)
        self.assertIs(b, latest)

        self.assertEqual([b], list(self.ctx.get_subclasses(a)))
        self.assertIs(b, self.ctx.find_subclass(a, "B"))
        self.assertNotIn(replaced, self.ctx.xsi_cache["B"])

    def test_is_binding_model(self) -> None:
        TypeA = make.model("TypeA", x=int)
        self.assertTrue(self.ctx.is_binding_model(TypeA))

        self.ctx.models_package = __name__
        self.assertTrue(self.ctx.is_binding_model(TypeA))

        self.ctx.models_package = "tests.formats"
        self.assertTrue(self.ctx.is_binding_model(TypeA))

        self.ctx.models_package = "tests.format"
        self.assertFalse(self.ctx.is_binding_model(TypeA))

        self.ctx.models_package = "xsdata.models"
        self.assertFalse(self.ctx.is_binding_model(TypeA))

        clazz = make.model("A")
        clazz.__module__ = "missing"
        self.assertFalse(self.ctx.is_binding_model(clazz))

    def test_is_derived(self) -> None:
        a = make.model("A")
        b = make.model("B", a)
        c = make.model("C", a)
        d = make.model("D")

        self.assertTrue(self.ctx.is_derived(c(), b))
        self.assertTrue(self.ctx.is_derived(b(), c))
        self.assertTrue(self.ctx.is_derived(a(), b))
        self.assertTrue(self.ctx.is_derived(a(), c))
        self.assertTrue(self.ctx.is_derived(a(), a))
        self.assertFalse(self.ctx.is_derived(a(), d))
        self.assertFalse(self.ctx.is_derived(None, d))

    def test_build_recursive(self) -> None:
        TypeA = make.model("TypeA", x=int)
        TypeB = make.model("TypeB", x=int, y=str)
        UnionType = make.model("UnionType", element=TypeA | TypeB)
        ChoiceType = make.model(
            "ChoiceType",
            choice=make.elements(
                list[object],
                choices=(
                    {"name": "a", "type": TypeA},
                    {"name": "union", "type": UnionType},
                ),
            ),
        )
        self.ctx.build_recursive(ChoiceType)
        self.assertEqual(4, len(self.ctx.cache))

        nested = make.model("Nested", element=make.model("Child", x=str))
        self.ctx.build_recursive(nested)
        self.assertEqual(6, len(self.ctx.cache))

        self.ctx.build_recursive(UnionType)
        self.assertEqual(6, len(self.ctx.cache))

    def test_build_with_parent_namespace(self) -> None:
        Owner = make.model("Owner", meta={"namespace": "urn:o"})
        Child = make.model("Child", Owner, value=make.element(str))
        Named = make.model("Named", meta={"name": "named"})

        meta_a = self.ctx.build(Child, "urn:a")
        meta_b = self.ctx.build(Child, "urn:b")

        self.assertIsNot(meta_a, meta_b)
        self.assertEqual("urn:a", meta_a.namespace)
        self.assertEqual("urn:b", meta_b.namespace)
        self.assertEqual(("{urn:a}value",), tuple(meta_a.elements))
        self.assertEqual(("{urn:b}value",), tuple(meta_b.elements))
        self.assertIs(meta_a, self.ctx.build(Child, "urn:a"))
        self.assertIs(self.ctx.build(Owner), self.ctx.build(Owner, "urn:a"))
        self.assertIsNot(self.ctx.build(Named), self.ctx.build(Named, "urn:a"))

        with mock.patch.object(
            XmlContext, "build", autospec=True, wraps=XmlContext.build
        ) as build:
            self.ctx.build_recursive(Child, "urn:a")
            self.ctx.build_recursive(Owner, "urn:b")
            build.assert_not_called()
