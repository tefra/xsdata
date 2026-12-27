from dataclasses import replace

from xsdata.codegen.container import ClassContainer
from xsdata.codegen.handlers import DisambiguateChoices
from xsdata.codegen.models import Restrictions, Status
from xsdata.models.config import GeneratorConfig
from xsdata.models.enums import DataType, Tag
from xsdata.utils.testing import (
    AttrFactory,
    AttrTypeFactory,
    ClassFactory,
    FactoryTestCase,
)


class DisambiguateChoicesTests(FactoryTestCase):
    maxDiff = None

    def setUp(self) -> None:
        super().setUp()

        self.container = ClassContainer(config=GeneratorConfig())
        self.handler = DisambiguateChoices(self.container)

    def test_process_with_duplicate_wildcards(self) -> None:
        compound = AttrFactory.create(tag=Tag.CHOICE, types=[])
        target = ClassFactory.create()
        target.attrs.append(compound)
        compound.choices.append(AttrFactory.native(DataType.STRING))
        compound.choices.append(AttrFactory.any(namespace="foo"))
        compound.choices.append(
            AttrFactory.any(
                namespace="bar", restrictions=Restrictions(min_occurs=1, max_occurs=1)
            )
        )
        compound.choices.append(
            AttrFactory.any(
                namespace="bar", restrictions=Restrictions(max_occurs=3, min_occurs=0)
            )
        )
        self.container.add(target)
        self.handler.process(target)

        self.assertEqual(2, len(compound.choices))

        wildcard = compound.choices[-1]
        self.assertEqual("content", wildcard.name)
        self.assertEqual([AttrTypeFactory.native(DataType.ANY_TYPE)], wildcard.types)
        self.assertEqual("foo bar", wildcard.namespace)
        self.assertEqual(1, wildcard.restrictions.min_occurs)
        self.assertEqual(4, wildcard.restrictions.max_occurs)

    def test_process_with_duplicate_simple_types(self) -> None:
        compound = AttrFactory.create(tag=Tag.CHOICE)
        compound.types.clear()
        target = ClassFactory.create()
        target.attrs.append(compound)
        compound.choices.append(
            AttrFactory.native(DataType.STRING, name="a", default="abc")
        )
        compound.choices.append(
            AttrFactory.native(DataType.STRING, name="b", namespace="xs")
        )
        self.container.add(target)

        self.handler.process(target)
        self.assertEqual(2, len(compound.choices))

        self.assertEqual("a", compound.choices[0].types[0].qname)
        self.assertEqual("{xs}b", compound.choices[1].types[0].qname)

        self.assertEqual(2, len(target.inner))
        self.assertEqual("a", target.inner[0].qname)
        self.assertEqual("{xs}b", target.inner[1].qname)

        # The default value moves to the intermediate class
        self.assertIsNone(compound.choices[0].default)
        self.assertEqual("abc", target.inner[0].attrs[0].default)
        self.assertIsNone(target.inner[1].attrs[0].default)

        self.assertEqual([], [x.qname for x in compound.types])

    def test_process_with_multiple_lists(self) -> None:
        compound = AttrFactory.create(tag=Tag.CHOICE, types=[])
        target = ClassFactory.create()
        target.attrs.append(compound)
        compound.choices.extend(
            [
                AttrFactory.native(
                    DataType.INT, name="a", restrictions=Restrictions(tokens=True)
                ),
                AttrFactory.native(
                    DataType.DATE, name="b", restrictions=Restrictions(tokens=True)
                ),
                AttrFactory.native(DataType.STRING, name="c"),
            ]
        )
        self.container.add(target)

        self.handler.process(target)

        self.assertEqual(
            ["a", "b", str(DataType.STRING)],
            [choice.types[0].qname for choice in compound.choices],
        )
        self.assertEqual(["a", "b"], [inner.qname for inner in target.inner])
        for inner in target.inner:
            self.assertTrue(inner.attrs[0].restrictions.tokens)

    def test_process_with_single_list(self) -> None:
        compound = AttrFactory.create(tag=Tag.CHOICE, types=[])
        target = ClassFactory.create()
        target.attrs.append(compound)
        compound.choices.extend(
            [
                AttrFactory.native(
                    DataType.INT, name="a", restrictions=Restrictions(tokens=True)
                ),
                AttrFactory.reference("tokens", name="b"),
                AttrFactory.native(DataType.STRING, name="c"),
            ]
        )

        self.assertEqual([], list(self.handler.find_ambiguous_choices(compound)))

    def test_process_with_duplicate_any_types(self) -> None:
        compound = AttrFactory.create(tag=Tag.CHOICE, types=[])
        target = ClassFactory.create()
        target.attrs.append(compound)
        compound.choices.append(AttrFactory.native(DataType.ANY_TYPE, name="a"))
        compound.choices.append(
            AttrFactory.native(DataType.ANY_TYPE, name="b", namespace="xs")
        )
        self.container.add(target)

        self.handler.process(target)
        self.assertEqual(2, len(compound.choices))

        self.assertEqual("a", compound.choices[0].types[0].qname)
        self.assertEqual("{xs}b", compound.choices[1].types[0].qname)

        self.assertEqual(2, len(target.inner))
        self.assertEqual("a", target.inner[0].qname)
        self.assertEqual("{xs}b", target.inner[1].qname)

    def test_process_with_duplicate_complex_types(self) -> None:
        compound = AttrFactory.any()
        target = ClassFactory.create()
        target.attrs.append(compound)
        compound.choices.append(AttrFactory.reference(qname="myint"))
        compound.choices.append(AttrFactory.reference(qname="myint"))
        self.container.add(target)

        self.handler.process(target)
        self.assertEqual(2, len(compound.choices))

        self.assertEqual("attr_C", compound.choices[0].types[0].qname)
        self.assertEqual("attr_D", compound.choices[1].types[0].qname)

        self.assertEqual(2, len(target.inner))
        self.assertEqual("attr_C", target.inner[0].qname)
        self.assertEqual("attr_D", target.inner[1].qname)

        for inner in target.inner:
            self.assertEqual("myint", inner.extensions[0].type.qname)
            self.assertEqual("myint", inner.extensions[0].type.qname)

        self.assertEqual(DataType.ANY_TYPE, compound.types[0].datatype)

    def test_disambiguate_choice_with_unnest_true(self) -> None:
        target = ClassFactory.create()
        attr = AttrFactory.reference(qname="a")

        config = GeneratorConfig()
        config.output.unnest_classes = True
        container = ClassContainer(config=config)
        handler = DisambiguateChoices(container)

        container.add(target)
        handler.disambiguate_choice(target, attr)

        self.assertIsNotNone(container.find(attr.qname))

    def test_disambiguate_choice_with_circular_ref(self) -> None:
        target = ClassFactory.create()
        attr = AttrFactory.reference(qname="a")
        attr.types[0].circular = True

        self.container.add(target)
        self.handler.disambiguate_choice(target, attr)

        self.assertTrue(attr.types[0].circular)
        self.assertIsNotNone(self.container.find(attr.qname))

    def test_find_ambiguous_choices_ignore_wildcards(self) -> None:
        """Wildcards are merged."""
        attr = AttrFactory.create()
        attr.choices.append(AttrFactory.any())
        attr.choices.append(AttrFactory.any())
        attr.choices.append(
            AttrFactory.create(
                name="this", types=[AttrTypeFactory.native(DataType.ANY_TYPE)]
            )
        )

        result = self.handler.find_ambiguous_choices(attr)
        self.assertEqual(["this"], [x.name for x in result])

    def test_is_simple_type(self) -> None:
        attr = AttrFactory.native(DataType.STRING)
        self.assertTrue(self.handler.is_simple_type(attr))

        enumeration = ClassFactory.enumeration(2)
        self.container.add(enumeration)
        attr = AttrFactory.reference(qname=enumeration.qname)
        self.assertTrue(self.handler.is_simple_type(attr))

        complex = ClassFactory.create()
        self.container.add(complex)
        attr = AttrFactory.reference(qname=complex.qname)
        self.assertFalse(self.handler.is_simple_type(attr))

    def test_create_ref_class(self) -> None:
        source = ClassFactory.create(
            status=Status.RESOLVED,
            location="here.xsd",
            ns_map={"foo": "bar"},
        )
        attr = AttrFactory.create(
            namespace="test",
            restrictions=Restrictions(nillable=True),
        )

        result = self.handler.create_ref_class(source, attr, inner=True)

        self.assertTrue(result.local_type)
        self.assertEqual("{test}attr_B", result.qname)
        self.assertEqual(Status.RAW, result.status)
        self.assertEqual(Tag.ELEMENT, result.tag)
        self.assertEqual(source.location, result.location)
        self.assertEqual(source.ns_map, result.ns_map)
        self.assertEqual(attr.restrictions.nillable, result.nillable)

    def test_create_ref_class_creates_unique_inner_names(self) -> None:
        source = ClassFactory.create(
            status=Status.RESOLVED,
            location="here.xsd",
            ns_map={"foo": "bar"},
        )
        attr = AttrFactory.create(name="a")
        source.inner.append(ClassFactory.create(qname="{xs}a"))
        result = self.handler.create_ref_class(source, attr, inner=True)

        self.assertEqual("a_1", result.name)

    def test_add_any_type_value(self) -> None:
        target = ClassFactory.elements(2)
        self.handler.add_any_type_value(target)

        content, any_attributes = target.attrs[-2:]
        any_type = AttrTypeFactory.native(DataType.ANY_TYPE)
        self.assertEqual("content", content.name)
        self.assertEqual(Tag.ANY, content.tag)
        self.assertEqual("##any", content.namespace)
        self.assertEqual([any_type], content.types)
        # anyType elements can be empty
        self.assertTrue(content.restrictions.is_optional)
        self.assertFalse(content.restrictions.is_list)

        self.assertEqual("any_attributes", any_attributes.name)
        self.assertEqual(Tag.ANY_ATTRIBUTE, any_attributes.tag)
        self.assertEqual("##any", any_attributes.namespace)
        self.assertEqual([any_type], any_attributes.types)

    def test_add_simply_type_value(self) -> None:
        target = ClassFactory.elements(2)
        source = AttrFactory.native(
            DataType.STRING,
            restrictions=Restrictions(
                max_length=2, nillable=True, path=[("s", 1, 1, 1)]
            ),
        )
        self.handler.add_simple_type_value(target, source)

        last = target.attrs[-1]
        self.assertEqual("value", last.name)
        self.assertEqual(Tag.EXTENSION, last.tag)
        self.assertIsNone(last.namespace)
        self.assertEqual(source.types, last.types)
        self.assertFalse(last.restrictions.is_optional)
        self.assertFalse(last.restrictions.is_list)
        self.assertEqual([], last.restrictions.path)
        self.assertTrue(last.restrictions.nillable)

    def test_add_extension(self) -> None:
        target = ClassFactory.create()
        source = AttrFactory.reference("{xs}type")
        source.types[0].forward = True
        source.types[0].circular = True
        self.handler.add_extension(target, source)

        last = target.extensions[-1]
        self.assertEqual(Tag.EXTENSION, last.tag)

        expected = replace(source.types[0], forward=False, circular=False)
        self.assertEqual(expected, last.type)
        self.assertEqual(Restrictions(), last.restrictions)
