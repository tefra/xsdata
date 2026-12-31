from enum import Enum
from unittest import TestCase, mock

from tests.fixtures.xml.artists import Artist
from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.models.elements import XmlType
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.nodes import PrimitiveNode, SkipNode
from xsdata.formats.dataclass.parsers.utils import ParserUtils
from xsdata.utils.testing import XmlMetaFactory, XmlVarFactory


class PrimitiveNodeTests(TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.meta = XmlMetaFactory.create(clazz=Artist)
        self.config = ParserConfig()

    @mock.patch.object(ParserUtils, "parse_var")
    def test_bind(self, mock_parse_var) -> None:
        mock_parse_var.return_value = 13
        var = XmlVarFactory.create(
            xml_type=XmlType.TEXT, name="foo", types=(int,), format="Nope"
        )
        ns_map = {"foo": "bar"}
        node = PrimitiveNode(self.meta, var, ns_map, self.config, None)
        objects = []

        self.assertTrue(node.bind("foo", "13", "Impossible", objects))
        self.assertEqual(("foo", 13), objects[-1])

        mock_parse_var.assert_called_once_with(
            meta=self.meta, var=var, config=self.config, value="13", ns_map=ns_map
        )

    def test_bind_nillable_content(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.TEXT, name="foo", types=(str,), nillable=False
        )
        ns_map = {"foo": "bar"}
        node = PrimitiveNode(self.meta, var, ns_map, self.config, None)
        objects = []

        self.assertTrue(node.bind("foo", None, None, objects))
        self.assertEqual("", objects[-1][1])

        var.types = (int,)
        self.assertTrue(node.bind("foo", None, None, objects))
        self.assertEqual("", objects[-1][1])

        var.types = (Enum("Fixture", {"A": "a", "EMPTY": ""}),)
        self.assertTrue(node.bind("foo", None, None, objects))
        self.assertEqual(var.types[0].EMPTY, objects[-1][1])

        var.nillable = True
        self.assertTrue(node.bind("foo", None, None, objects))
        self.assertEqual(var.types[0].EMPTY, objects[-1][1])

        var.types = (int,)
        self.assertTrue(node.bind("foo", None, None, objects))
        self.assertIsNone(objects[-1][1])

        var.types = (str,)
        node.xsi_nil = True
        self.assertTrue(node.bind("foo", None, None, objects))
        self.assertIsNone(objects[-1][1])

    def test_bind_empty_content(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.ELEMENT,
            name="foo",
            types=(int,),
            nillable=True,
            empty_value="5",
        )
        node = PrimitiveNode(self.meta, var, {}, self.config, None)
        objects = []

        self.assertTrue(node.bind("foo", None, None, objects))
        self.assertEqual(5, objects[-1][1])

        self.assertTrue(node.bind("foo", "", None, objects))
        self.assertEqual(5, objects[-1][1])

        self.assertTrue(node.bind("foo", "1", None, objects))
        self.assertEqual(1, objects[-1][1])

        node.xsi_nil = True
        self.assertTrue(node.bind("foo", None, None, objects))
        self.assertIsNone(objects[-1][1])

    def test_bind_nil_content_with_default(self) -> None:
        cases = [
            ({"nillable": True}, None, None),
            ({"nillable": True}, "1", 1),
            ({"nillable": True, "tokens_factory": list}, None, []),
            ({"nillable": True, "init": False}, None, 5),
            ({"nillable": False}, None, 5),
        ]
        for options, text, expected in cases:
            with self.subTest(options=options, text=text):
                var = XmlVarFactory.create(
                    xml_type=XmlType.ELEMENT,
                    name="foo",
                    types=(int,),
                    default=5,
                    **options,
                )
                node = PrimitiveNode(self.meta, var, {}, self.config, True)
                objects = []

                self.assertTrue(node.bind("foo", text, None, objects))
                self.assertEqual(expected, objects[-1][1])

                node.xsi_nil = None
                self.assertTrue(node.bind("foo", None, None, objects))
                self.assertEqual(5, objects[-1][1])

    def test_bind_nillable_bytes_content(self) -> None:
        var = XmlVarFactory.create(
            xml_type=XmlType.TEXT,
            name="foo",
            types=(bytes,),
            nillable=False,
        )
        ns_map = {"foo": "bar"}
        node = PrimitiveNode(self.meta, var, ns_map, self.config, None)
        objects = []

        self.assertTrue(node.bind("foo", None, None, objects))
        self.assertEqual(b"", objects[-1][1])

        var.nillable = True
        self.assertTrue(node.bind("foo", None, None, objects))
        self.assertEqual(b"", objects[-1][1])

        node.xsi_nil = True
        self.assertTrue(node.bind("foo", None, None, objects))
        self.assertIsNone(objects[-1][1])

    def test_bind_mixed_with_tail_content(self) -> None:
        self.meta.mixed_content = True
        var = XmlVarFactory.create(xml_type=XmlType.TEXT, name="foo", types=(int,))
        node = PrimitiveNode(self.meta, var, {}, self.config, None)
        objects = []

        self.assertTrue(node.bind("foo", "13", "tail", objects))
        self.assertEqual((None, "tail"), objects[-1])
        self.assertEqual(13, objects[-2][1])

    def test_bind_mixed_without_tail_content(self) -> None:
        self.meta.mixed_content = True
        var = XmlVarFactory.create(xml_type=XmlType.TEXT, name="foo", types=(int,))
        node = PrimitiveNode(self.meta, var, {}, self.config, None)
        objects = []

        self.assertTrue(node.bind("foo", "13", "", objects))
        self.assertEqual(13, objects[-1][1])

    def test_child(self) -> None:
        var = XmlVarFactory.create(xml_type=XmlType.TEXT, name="foo")
        node = PrimitiveNode(self.meta, var, {}, self.config, None)

        with self.assertRaises(ParserError) as cm:
            node.child("b", {}, {}, 0)

        self.assertEqual("Unknown property foo:b", str(cm.exception))

        self.config.fail_on_unknown_properties = False
        self.assertIsInstance(node.child("b", {}, {}, 0), SkipNode)

        skipped = []
        self.config.on_skip = lambda *args: skipped.append(args)
        node.child("b", {}, {}, 0)
        self.assertEqual([(self.meta.clazz, "foo/b")], skipped)
