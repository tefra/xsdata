from unittest import TestCase

from tests.fixtures.xml.artists import Artist
from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.models.elements import XmlType
from xsdata.formats.dataclass.models.generics import DerivedElement
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.nodes import SkipNode, StandardNode
from xsdata.models.enums import DataType
from xsdata.utils.testing import XmlMetaFactory, XmlVarFactory


class StandardNodeTests(TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.meta = XmlMetaFactory.create(clazz=Artist)
        self.var = XmlVarFactory.create()
        self.config = ParserConfig()

    def test_bind_simple(self) -> None:
        datatype = DataType.INT
        node = StandardNode(
            self.meta, self.var, datatype, {}, self.config, False, False, "a"
        )
        objects = []

        self.assertTrue(node.bind("a", "13", None, objects))
        self.assertEqual(("a", 13), objects[-1])

    def test_bind_derived(self) -> None:
        datatype = DataType.INT
        node = StandardNode(
            self.meta, self.var, datatype, {}, self.config, False, DerivedElement, "a"
        )
        objects = []

        self.assertTrue(node.bind("a", "13", None, objects))
        self.assertEqual(("a", DerivedElement("a", 13, str(datatype))), objects[-1])

    def test_bind_wrapper_type(self) -> None:
        datatype = DataType.HEX_BINARY
        node = StandardNode(
            self.meta, self.var, datatype, {}, self.config, False, DerivedElement, "a"
        )
        objects = []

        self.assertTrue(node.bind("a", "13", None, objects))
        self.assertEqual(
            ("a", DerivedElement("a", b"\x13", str(datatype))), objects[-1]
        )

        self.assertTrue(node.bind("a", None, None, objects))
        self.assertEqual(("a", DerivedElement("a", b"", str(datatype))), objects[-1])

    def test_bind_nillable(self) -> None:
        datatype = DataType.STRING
        node = StandardNode(
            self.meta, self.var, datatype, {}, self.config, True, None, "a"
        )
        objects = []

        self.assertTrue(node.bind("a", None, None, objects))
        self.assertEqual(("a", None), objects[-1])

        node.nillable = False
        self.assertTrue(node.bind("a", None, None, objects))
        self.assertEqual(("a", ""), objects[-1])

        node.var = XmlVarFactory.create(default="b")
        self.assertTrue(node.bind("a", None, None, objects))
        self.assertEqual(("a", "b"), objects[-1])

    def test_bind_nil_content_with_default(self) -> None:
        self.config.fail_on_converter_warnings = True
        for datatype, init, text, expected in (
            (DataType.INT, True, "1", 1),
            (DataType.INT, True, "", None),
            (DataType.INT, False, None, 5),
            (DataType.HEX_BINARY, True, None, None),
        ):
            with self.subTest(datatype=datatype, init=init, text=text):
                var = XmlVarFactory.create(default=5, init=init)
                node = StandardNode(
                    self.meta, var, datatype, {}, self.config, True, None, "a"
                )
                objects = []

                self.assertTrue(node.bind("a", text, None, objects))
                self.assertEqual([("a", expected)], objects)

    def test_bind_mixed_content(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.WILDCARD, mixed=True)
        meta = XmlMetaFactory.create(clazz=Artist, wildcards=[var])
        datatype = DataType.INT
        node = StandardNode(meta, var, datatype, {}, self.config, False, None, "a")
        objects = []

        self.assertTrue(node.bind("a", "13", " tail ", objects))
        self.assertTrue(node.bind("a", "13", None, objects))
        self.assertEqual([("a", 13), (None, " tail "), ("a", 13)], objects)

    def test_child(self) -> None:
        datatype = DataType.STRING
        node = StandardNode(
            self.meta, self.var, datatype, {}, self.config, False, False, "a"
        )

        with self.assertRaises(ParserError) as cm:
            node.child("b", {}, {}, 0)

        self.assertEqual("Unknown property a:b", str(cm.exception))

        self.config.fail_on_unknown_properties = False
        skipped = []
        self.config.on_skip = lambda *args: skipped.append(args)
        self.assertIsInstance(node.child("b", {}, {}, 0), SkipNode)
        self.assertEqual([(self.meta.clazz, "a/b")], skipped)
