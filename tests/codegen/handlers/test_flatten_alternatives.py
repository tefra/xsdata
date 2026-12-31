from xsdata.codegen.container import ClassContainer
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
        self.add_type("empty")
        self.add_type("full", AttrFactory.element(name="a"))
        self.add_type("none", base="{a}full", tag=Tag.RESTRICTION)
        for base, expected in (
            ("{a}empty", []),
            ("{a}full", ["a", "open"]),
            ("{a}none", ["a"]),
        ):
            with self.subTest(base=base):
                wildcard = AttrFactory.any(name="open", needs_content=True)
                name = f"open_{base[3:]}"
                self.add_type(name, wildcard, base=base)
                target = self.create_element(f"{{a}}{name}")

                self.processor.process(target)

                self.assertEqual(expected, [x.name for x in target.attrs])
