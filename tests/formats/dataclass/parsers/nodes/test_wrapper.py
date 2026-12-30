from unittest import TestCase

from tests import make
from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.parsers import XmlParser


class WrapperTests(TestCase):
    def setUp(self) -> None:
        self.parser = XmlParser()

    def test_namespace(self) -> None:
        NamespaceWrapper = make.model(
            "NamespaceWrapper",
            items=make.element(list[str], wrapper="Items", name="item", namespace="ns"),
        )
        xml = '<NamespaceWrapper xmlns:foo="ns"><foo:Items><foo:item>a</foo:item><foo:item>b</foo:item></foo:Items></NamespaceWrapper>'
        obj = self.parser.from_string(xml, clazz=NamespaceWrapper)
        self.assertIsInstance(obj, NamespaceWrapper)
        self.assertTrue(hasattr(obj, "items"))
        self.assertEqual(len(obj.items), 2)
        self.assertEqual(obj.items[0], "a")
        self.assertEqual(obj.items[1], "b")

    def test_primitive(self) -> None:
        PrimitiveWrapper = make.model(
            "PrimitiveWrapper",
            primitive_list=make.element(
                list[str], wrapper="PrimitiveList", name="Value"
            ),
        )
        xml = r"<PrimitiveWrapper><PrimitiveList><Value>Value 1</Value><Value>Value 2</Value></PrimitiveList></PrimitiveWrapper>"
        obj = self.parser.from_string(xml, clazz=PrimitiveWrapper)
        self.assertTrue(hasattr(obj, "primitive_list"))
        self.assertIsInstance(obj.primitive_list, list)
        self.assertEqual(len(obj.primitive_list), 2)
        self.assertEqual(obj.primitive_list[0], "Value 1")
        self.assertEqual(obj.primitive_list[1], "Value 2")

        self.parser.config.fail_on_unknown_attributes = True
        xml = xml.replace("<PrimitiveList>", '<PrimitiveList a="1">')
        with self.assertRaises(ParserError) as cm:
            self.parser.from_string(xml, clazz=PrimitiveWrapper)

        self.assertEqual("Unknown attribute PrimitiveList:a", str(cm.exception))

        skipped = []
        self.parser.config.fail_on_unknown_attributes = False
        self.parser.config.fail_on_unknown_properties = False
        self.parser.config.on_skip = lambda *args: skipped.append(args)
        xml = xml.replace("</PrimitiveList>", "<x/></PrimitiveList>")
        self.assertEqual(obj, self.parser.from_string(xml, clazz=PrimitiveWrapper))
        self.assertEqual(
            [
                (PrimitiveWrapper, "PrimitiveList/@a"),
                (PrimitiveWrapper, "PrimitiveList/x"),
            ],
            skipped,
        )

    def test_element(self) -> None:
        ElementObject = make.model("ElementObject", content=make.element(str))
        ElementWrapper = make.model(
            "ElementWrapper",
            elements=make.element(
                list[ElementObject], wrapper="Elements", name="Object"
            ),
        )
        xml = "<ElementWrapper><Elements><Object><content>Hello</content></Object><Object><content>World</content></Object></Elements></ElementWrapper>"
        obj = self.parser.from_string(xml, clazz=ElementWrapper)
        self.assertTrue(hasattr(obj, "elements"))
        self.assertIsInstance(obj.elements, list)
        self.assertEqual(len(obj.elements), 2)
        self.assertIsInstance(obj.elements[0], ElementObject)
        self.assertIsInstance(obj.elements[1], ElementObject)
        self.assertEqual(obj.elements[0].content, "Hello")
        self.assertEqual(obj.elements[1].content, "World")

    def test_reused_item_name(self) -> None:
        Foo = make.model(
            "Foo", meta={"name": "Property"}, foo_id=make.attribute(int, name="Foo-Id")
        )

        Bar = make.model(
            "Bar", meta={"name": "Property"}, bar_id=make.attribute(str, name="Bar-Id")
        )

        Response = make.model(
            "Response",
            foos=make.element(list[Foo], wrapper="Foos", name="Property"),
            bars=make.element(list[Bar], wrapper="Bars", name="Property"),
        )

        xml = (
            "<Response>"
            '<Foos><Property Foo-Id="1"/><Property Foo-Id="2"/></Foos>'
            '<Bars><Property Bar-Id="3"/><Property Bar-Id="4"/></Bars>'
            "</Response>"
        )
        obj = self.parser.from_string(xml, clazz=Response)
        self.assertEqual([Foo(foo_id=1), Foo(foo_id=2)], obj.foos)
        self.assertEqual([Bar(bar_id="3"), Bar(bar_id="4")], obj.bars)

    def test_sibling_with_same_name_as_wrapped(self) -> None:
        Doc = make.model(
            "Doc",
            item=make.element(list[int]),
            items=make.element(list[int], wrapper="items", name="item"),
        )

        xml = "<Doc><item>1</item><items><item>2</item><item>3</item></items></Doc>"
        obj = self.parser.from_string(xml, clazz=Doc)
        self.assertEqual(Doc(item=[1], items=[2, 3]), obj)
