from xsdata.codegen.container import ClassContainer, Steps
from xsdata.codegen.handlers import FlattenAlternatives
from xsdata.codegen.models import Attr, Class, Restrictions
from xsdata.models.config import GeneratorConfig
from xsdata.models.enums import DataType, Tag
from xsdata.utils.testing import (
    AttrFactory,
    AttrTypeFactory,
    ClassFactory,
    ExtensionFactory,
    FactoryTestCase,
)


class FlattenAlternativesTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()

        container = ClassContainer(config=GeneratorConfig())
        self.processor = FlattenAlternatives(container=container)

    def add_type(
        self, name: str, *attrs: Attr, base: str | None = None, tag: str = Tag.EXTENSION
    ) -> Class:
        extensions = [ExtensionFactory.reference(base, tag=tag)] if base else []
        obj = ClassFactory.create(
            qname=f"{{a}}{name}",
            tag=Tag.COMPLEX_TYPE,
            attrs=list(attrs),
            extensions=extensions,
        )
        self.processor.container.add(obj)
        return obj

    def create_element(self, *alternatives: str) -> Class:
        return ClassFactory.create(
            qname="{b}root",
            tag=Tag.ELEMENT,
            extensions=[
                ExtensionFactory.reference(
                    name,
                    tag=Tag.ALTERNATIVE,
                    restrictions=Restrictions(path=[("t", index, 0, 1)]),
                )
                for index, name in enumerate(alternatives)
            ],
        )

    def test_process(self) -> None:
        self.add_type("base", AttrFactory.element(name="a"))
        child = self.add_type(
            "child",
            AttrFactory.reference("{a}inner", name="b", forward=True),
            AttrFactory.any(name="other", namespace="##other"),
            base="{a}base",
        )
        inner = ClassFactory.create(qname="{a}inner")
        inner.parent = child
        child.inner.append(inner)
        target = self.create_element("{a}base", "{a}child")

        self.processor.process(target)

        self.assertEqual([], target.extensions)
        self.assertEqual(
            [("a", 0), ("a", 1), ("b", 1), ("other", 1)],
            [(x.name, x.restrictions.path[0][1]) for x in target.attrs],
        )
        self.assertEqual("!a", target.attrs[-1].namespace)
        self.assertEqual(["inner"], [x.name for x in target.inner])

    def test_process_skips_the_inherited_types(self) -> None:
        self.add_type("base", AttrFactory.element(name="a"))
        self.add_type("child", AttrFactory.element(name="b"), base="{a}base")
        target = self.create_element("{a}base", "{a}child", str(DataType.DATE))
        extension = ExtensionFactory.reference("{a}base", tag=Tag.ELEMENT)
        target.extensions.append(extension)

        self.processor.process(target)

        self.assertEqual([extension], target.extensions)
        self.assertEqual(["b"], [x.name for x in target.attrs])

    def test_process_with_restrictions(self) -> None:
        self.add_type("base", AttrFactory.element(name="a"))
        self.add_type(
            "narrow",
            AttrFactory.element(name="a"),
            base="{a}base",
            tag=Tag.RESTRICTION,
        )
        text = self.add_type(
            "text",
            AttrFactory.attribute(name="b"),
            base=str(DataType.STRING),
            tag=Tag.RESTRICTION,
        )
        target = self.create_element("{a}narrow", "{a}text")

        self.processor.process(target)

        self.assertEqual(["a", "value", "b"], [x.name for x in target.attrs])
        self.assertIsNot(text.extensions[0].type, target.attrs[1].types[0])

    def test_process_with_simple_types(self) -> None:
        target = self.create_element("{a}simple")
        for datatype in (DataType.ERROR, DataType.DATE, DataType.ANY_TYPE):
            target.extensions.append(
                ExtensionFactory.native(datatype, tag=Tag.ALTERNATIVE)
            )

        self.processor.process(target)

        self.assertEqual(
            [("value", "simple"), ("value", "date")],
            [(x.name, x.types[0].name) for x in target.attrs],
        )
        self.assertTrue(all(x.is_optional for x in target.attrs))
        self.assertEqual(
            [(Tag.EXTENSION, AttrTypeFactory.native(DataType.ANY_TYPE))],
            [(x.tag, x.type) for x in target.extensions],
        )

    def test_process_with_default_open_content(self) -> None:
        self.add_type("full", AttrFactory.element())
        extends = ExtensionFactory.reference("{a}full", tag=Tag.EXTENSION)
        restricts = ExtensionFactory.reference("{a}full", tag=Tag.RESTRICTION)
        missing = ExtensionFactory.reference("{a}missing", tag=Tag.EXTENSION)
        any_type = ExtensionFactory.native(DataType.ANY_TYPE, tag=Tag.EXTENSION)
        for attr, extensions, expected in (
            (AttrFactory.attribute(), [], False),
            (AttrFactory.element(), [], True),
            (AttrFactory.any(), [], True),
            (AttrFactory.attribute(), [extends], True),
            (AttrFactory.attribute(), [restricts], False),
            (AttrFactory.attribute(), [missing], False),
            (AttrFactory.attribute(), [any_type], True),
        ):
            with self.subTest(attr=attr.tag, extensions=extensions):
                implied = AttrFactory.any(needs_content=True)
                target = ClassFactory.create(
                    attrs=[attr, implied], extensions=extensions
                )

                self.processor.process(target)

                self.assertEqual(expected, implied in target.attrs)

    def test_process_with_itself_as_base(self) -> None:
        self.processor.container.step = Steps.UNGROUP
        item = self.add_type(
            "item", AttrFactory.any(needs_content=True), base="{a}item"
        )

        self.processor.process(self.create_element("{a}item"))

        self.assertEqual([], item.extensions)
        self.assertEqual([], item.attrs)

        extension = ExtensionFactory.reference("{a}item", tag=Tag.EXTENSION)
        same_name = ClassFactory.create(
            qname="{a}item", tag=Tag.ELEMENT, extensions=[extension]
        )
        self.processor.process(same_name)
        self.assertEqual([extension], same_name.extensions)

    def test_process_with_default_open_content_of_alternative(self) -> None:
        self.processor.container.step = Steps.UNGROUP
        self.add_type("empty", AttrFactory.any(needs_content=True))
        target = self.create_element("{a}empty")

        self.processor.process(target)

        self.assertEqual([], target.attrs)
