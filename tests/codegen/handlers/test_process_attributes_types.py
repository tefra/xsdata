from unittest import mock

from xsdata.codegen.container import ClassContainer
from xsdata.codegen.handlers import ProcessAttributeTypes
from xsdata.codegen.models import AttrType, Restrictions, Status
from xsdata.codegen.utils import ClassUtils
from xsdata.models.config import FilterAction, GeneratorConfig
from xsdata.models.enums import DataType, Tag
from xsdata.utils.testing import (
    AttrFactory,
    AttrTypeFactory,
    ClassFactory,
    ExtensionFactory,
    FactoryTestCase,
)


class ProcessAttributeTypesTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()

        container = ClassContainer(config=GeneratorConfig())
        self.processor = ProcessAttributeTypes(container=container)

    @mock.patch.object(ProcessAttributeTypes, "process_type")
    def test_process_types(self, mock_process_type) -> None:
        target = ClassFactory.create()
        attr = AttrFactory.create()
        types = [
            AttrTypeFactory.native(DataType.STRING),
            AttrTypeFactory.native(DataType.INT),
            AttrTypeFactory.native(DataType.STRING),
        ]

        attr.types = types

        self.processor.process_types(target, attr)

        mock_process_type.assert_has_calls(
            [mock.call(target, attr, tp) for tp in types]
        )

        self.assertEqual(types[:-1], attr.types)

    def test_process_types_with_ignore_restrictions(self) -> None:
        target = ClassFactory.create()
        attr = AttrFactory.native(DataType.DECIMAL)
        attr.restrictions.pattern = r"\d{2}.\d{2}"
        attr.restrictions.max_inclusive = "50"
        attr.restrictions.max_occurs = 3

        self.processor.container.config.output.ignore_restrictions = True
        self.processor.process_types(target, attr)
        self.assertEqual(DataType.DECIMAL, attr.types[0].datatype)
        self.assertEqual({}, self.processor.get_facets(attr))
        self.assertEqual(3, attr.restrictions.max_occurs)

    def test_process_types_with_boolean_patterns(self) -> None:
        boolean = AttrTypeFactory.native(DataType.BOOLEAN)
        integer = AttrTypeFactory.native(DataType.INT)
        cases = [
            ("true|false", [boolean], DataType.BOOLEAN, None),
            ("(false|true)", [boolean], DataType.BOOLEAN, None),
            (None, [boolean], DataType.BOOLEAN, None),
            ("true", [boolean], DataType.STRING, "true"),
            ("1|true|false|0", [boolean], DataType.STRING, "1|true|false|0"),
            ("true|false", [integer], DataType.STRING, "true|false"),
            ("true|false", [boolean, integer], DataType.STRING, "true|false"),
        ]
        for pattern, types, datatype, expected in cases:
            with self.subTest(pattern=pattern, types=[tp.name for tp in types]):
                attr = AttrFactory.create(
                    types=[tp.clone() for tp in types],
                    restrictions=Restrictions(pattern=pattern),
                )
                self.processor.process_types(ClassFactory.create(), attr)
                self.assertEqual([datatype], [tp.datatype for tp in attr.types])
                self.assertEqual(expected, attr.restrictions.pattern)

    def test_process_types_merges_the_facets_of_unions(self) -> None:
        def simple(name: str, **facets: str) -> AttrType:
            attr = AttrFactory.native(
                DataType.STRING,
                tag=Tag.RESTRICTION,
                restrictions=Restrictions(**facets),
            )
            source = ClassFactory.create(
                qname=name, tag=Tag.SIMPLE_TYPE, attrs=[attr], status=Status.FLATTENED
            )
            self.processor.container.extend([source])
            return AttrTypeFactory.create(qname=name)

        first = simple("first", pattern="a+", min_length=1, max_length=4)
        third = simple("third", min_length=0, max_length=2, max_inclusive="5")
        fourth = simple("fourth", min_length=3, max_length=3, max_inclusive="10")
        second = simple("second", pattern="b+", min_length=1, max_length=8)
        plain = simple("plain")
        enumeration = ClassFactory.enumeration(2, qname="enum")
        self.processor.container.extend([enumeration])
        enum = AttrTypeFactory.create(qname="enum")
        inner = ClassFactory.enumeration(2, qname="inner")
        inline = AttrTypeFactory.create(qname="inner", forward=True)
        native = AttrTypeFactory.native(DataType.INT)
        circular = AttrTypeFactory.create(qname="loop", circular=True, forward=True)

        cases = [
            (
                [first, second],
                {},
                {"pattern": "a+|b+", "min_length": 1, "max_length": 8},
            ),
            ([third, fourth], {}, {"min_length": 0, "max_length": 3}),
            ([enum, first], {}, {"pattern": "a+", "max_length": 4, "min_length": 1}),
            ([inline, second], {}, {"pattern": "b+", "max_length": 8, "min_length": 1}),
            ([first, plain], {}, {}),
            ([first, native], {}, {}),
            (
                [first, circular],
                {},
                {"pattern": "a+", "min_length": 1, "max_length": 4},
            ),
            ([first, plain], {"pattern": "c"}, {"pattern": "c"}),
            ([enum, inline], {"pattern": "c"}, {"pattern": "c"}),
        ]
        for types, own, expected in cases:
            with self.subTest(types=[tp.name for tp in types], own=own):
                attr = AttrFactory.create(
                    types=[tp.clone() for tp in types],
                    restrictions=Restrictions(**own),
                )
                target = ClassFactory.create(attrs=[attr], inner=[inner])
                self.processor.process_types(target, attr)
                self.assertEqual(expected, self.processor.get_facets(attr))

    def test_process_types_with_restrictions_on_a_union(self) -> None:
        native = AttrTypeFactory.native(DataType.STRING, facets=(("max_length", 4),))
        attr = AttrFactory.create(
            types=[native], restrictions=Restrictions(max_length=2)
        )

        self.processor.process_types(ClassFactory.create(), attr)
        self.assertEqual({"max_length": 2}, self.processor.get_facets(attr))

    def test_process_types_with_a_pattern_on_one_member(self) -> None:
        source = ClassFactory.create(
            qname="other",
            tag=Tag.SIMPLE_TYPE,
            attrs=[
                AttrFactory.native(
                    DataType.STRING, restrictions=Restrictions(pattern="a+")
                )
            ],
            status=Status.FLATTENED,
        )
        self.processor.container.extend([source])
        named = AttrTypeFactory.create(qname="other")
        inline = AttrTypeFactory.native(DataType.STRING, facets=(("pattern", "a+"),))
        number = AttrTypeFactory.native(DataType.INT)
        string = AttrTypeFactory.native(DataType.STRING)

        cases = [
            ("named first", [named, number], [string]),
            ("named last", [number, named], [number, string]),
            ("inline first", [inline, number], [string]),
            ("inline last", [number, inline], [string]),
        ]
        for name, types, expected in cases:
            with self.subTest(name):
                attr = AttrFactory.create(types=[tp.clone() for tp in types])
                self.processor.process_types(ClassFactory.create(), attr)
                self.assertEqual(expected, attr.types)

    def test_process_types_with_anonymous_union_members(self) -> None:
        def types() -> list[AttrType]:
            return [
                AttrTypeFactory.native(DataType.INT, facets=(("pattern", "a+"),)),
                AttrTypeFactory.create(qname="other", facets=(("max_length", 2),)),
            ]

        source = ClassFactory.create(
            qname="other",
            tag=Tag.SIMPLE_TYPE,
            attrs=[
                AttrFactory.native(
                    DataType.STRING,
                    restrictions=Restrictions(pattern="b+", max_length=4),
                )
            ],
            status=Status.FLATTENED,
        )
        self.processor.container.extend([source])
        target = ClassFactory.create()

        attr = AttrFactory.create(types=types())
        self.processor.process_types(target, attr)
        self.assertEqual({"pattern": "a+|b+"}, self.processor.get_facets(attr))
        self.assertEqual([AttrTypeFactory.native(DataType.STRING)], attr.types)

        attr = AttrFactory.create(types=types()[1:])
        self.processor.process_types(target, attr)
        expected = {"pattern": "b+", "max_length": 2}
        self.assertEqual(expected, self.processor.get_facets(attr))

        native = AttrTypeFactory.native(DataType.INT, facets=(("max_length", 2),))
        attr = AttrFactory.create(types=[native])
        self.processor.process_types(target, attr)
        self.assertEqual({"max_length": 2}, self.processor.get_facets(attr))
        self.assertEqual([AttrTypeFactory.native(DataType.INT)], attr.types)

        native = AttrTypeFactory.native(DataType.FLOAT)
        attr = AttrFactory.create(types=[*types()[:1], native])
        self.processor.process_types(target, attr)
        self.assertEqual({}, self.processor.get_facets(attr))
        self.assertEqual([AttrTypeFactory.native(DataType.STRING)], attr.types)

        self.processor.container.config.output.ignore_restrictions = True
        attr = AttrFactory.create(types=types()[:1])
        self.processor.process_types(target, attr)
        self.assertEqual({}, self.processor.get_facets(attr))
        self.assertEqual([AttrTypeFactory.native(DataType.INT)], attr.types)

    def test_process_with_default_and_inherited_text(self) -> None:
        base = ClassFactory.create(
            attrs=[
                AttrFactory.attribute(),
                AttrFactory.native(DataType.INT, tag=Tag.EXTENSION, default="1"),
            ]
        )
        target = ClassFactory.create(
            default="2",
            fixed=True,
            attrs=[AttrFactory.attribute()],
            extensions=[ExtensionFactory.reference(base.qname)],
        )
        self.processor.container.extend([base, target])

        self.processor.process(target)

        self.assertEqual(2, len(target.attrs))
        self.assertEqual(base.attrs[1].name, target.attrs[0].name)
        self.assertEqual("2", target.attrs[0].default)
        self.assertTrue(target.attrs[0].fixed)
        self.assertEqual("1", base.attrs[1].default)

    def test_add_default_text_ignores_classes(self) -> None:
        text = ClassFactory.create(attrs=[AttrFactory.extension()])
        element = ClassFactory.create(attrs=[AttrFactory.element()])
        self.processor.container.extend([text, element])

        for reason, base, default, attrs in (
            ("no default", text, None, []),
            ("own text", text, "2", [AttrFactory.extension()]),
            ("no inherited text", element, "2", []),
        ):
            with self.subTest(reason=reason):
                target = ClassFactory.create(
                    default=default,
                    attrs=attrs.copy(),
                    extensions=[ExtensionFactory.reference(base.qname)],
                )
                self.processor.add_default_text(target)
                self.assertEqual(attrs, target.attrs)

    def test_cascade_properties(self) -> None:
        target = ClassFactory.create(default="2", fixed=True, nillable=True)
        attr = AttrFactory.native(DataType.STRING, tag=Tag.EXTENSION)
        self.processor.cascade_properties(target, attr)

        self.assertEqual(target.default, attr.default)
        self.assertTrue(attr.fixed)
        self.assertTrue(attr.restrictions.nillable)

        target.default = "3"
        target.fixed = False
        target.nillable = False
        self.processor.cascade_properties(target, attr)
        self.assertNotEqual(target.default, attr.default)
        self.assertTrue(attr.fixed)
        self.assertTrue(attr.restrictions.nillable)

        attr = AttrFactory.native(DataType.STRING, tag=Tag.ELEMENT)
        self.processor.cascade_properties(target, attr)
        self.assertIsNone(attr.default)
        self.assertFalse(attr.fixed)
        self.assertFalse(attr.restrictions.nillable)

    @mock.patch.object(ProcessAttributeTypes, "process_dependency_type")
    @mock.patch.object(ProcessAttributeTypes, "process_native_type")
    def test_process_type_with_native_type(
        self, mock_process_native_type, mock_process_dependency_type
    ) -> None:
        attr = AttrFactory.create()
        target = ClassFactory.create()
        xs_int = AttrTypeFactory.native(DataType.INT)

        self.processor.process_type(target, attr, xs_int)
        self.assertEqual(0, mock_process_dependency_type.call_count)
        mock_process_native_type.assert_called_once_with(attr, xs_int)

    @mock.patch.object(ProcessAttributeTypes, "process_dependency_type")
    @mock.patch.object(ProcessAttributeTypes, "process_native_type")
    def test_process_type_with_dependency_type(
        self, mock_process_native_type, mock_process_dependency_type
    ) -> None:
        attr = AttrFactory.create()
        target = ClassFactory.create()
        attr_type = AttrTypeFactory.create()

        self.processor.process_type(target, attr, attr_type)
        self.assertEqual(0, mock_process_native_type.call_count)
        mock_process_dependency_type.assert_called_once_with(target, attr, attr_type)

    def test_process_native_type(self) -> None:
        attr = AttrFactory.native(DataType.INT)
        nm_tokens_type = AttrTypeFactory.native(DataType.NMTOKENS)

        self.processor.process_native_type(attr, attr.types[0])
        self.assertEqual(str(DataType.INT), attr.types[0].qname)

        attr.restrictions.pattern = "[a-z]"
        self.processor.process_native_type(attr, attr.types[0])
        self.assertEqual(str(DataType.STRING), attr.types[0].qname)

        self.processor.process_native_type(attr, nm_tokens_type)
        self.assertTrue(attr.restrictions.tokens)

    @mock.patch.object(ProcessAttributeTypes, "reset_attribute_type")
    @mock.patch.object(ProcessAttributeTypes, "find_dependency")
    def test_process_dependency_type_with_absent_type(
        self, mock_find_dependency, mock_reset_attribute_type
    ) -> None:
        mock_find_dependency.return_value = None
        target = ClassFactory.create()
        attr = AttrFactory.create()
        attr_type = attr.types[0]

        self.processor.process_dependency_type(target, attr, attr_type)
        mock_reset_attribute_type.assert_called_once_with(attr_type)

    @mock.patch.object(ProcessAttributeTypes, "find_dependency")
    def test_process_dependency_type_with_enumeration_type(
        self, mock_find_dependency
    ) -> None:
        enumeration = ClassFactory.enumeration(2)
        enumeration.attrs[1].restrictions.format = "base16"
        mock_find_dependency.return_value = enumeration

        target = ClassFactory.simple_type()
        attr = target.attrs[0]
        attr.restrictions.min_length = 10
        attr.restrictions.max_length = 12
        attr.types[0] = AttrTypeFactory.create(qname=enumeration.qname)
        attr.namespace = "##lazy"

        self.processor.process_dependency_type(target, attr, attr.types[0])
        self.assertIsNone(attr.namespace)
        self.assertEqual("base16", attr.restrictions.format)

        nm_tokens_type = AttrTypeFactory.native(DataType.NMTOKENS)
        self.processor.process_native_type(attr, nm_tokens_type)
        self.assertTrue(attr.restrictions.tokens)
        self.assertIsNone(attr.restrictions.min_length)
        self.assertIsNone(attr.restrictions.max_length)

    @mock.patch.object(ProcessAttributeTypes, "find_dependency")
    def test_process_dependency_type_with_complex_type(
        self, mock_find_dependency
    ) -> None:
        complex_type = ClassFactory.elements(1)
        mock_find_dependency.return_value = complex_type

        target = ClassFactory.create()
        attr = AttrFactory.create()
        attr_type = attr.types[0]

        self.processor.process_dependency_type(target, attr, attr_type)

        self.assertFalse(attr.restrictions.nillable)

        complex_type.nillable = True
        self.processor.process_dependency_type(target, attr, attr_type)
        self.assertTrue(attr.restrictions.nillable)
        self.assertEqual(complex_type.ref, attr_type.reference)

    @mock.patch.object(ProcessAttributeTypes, "find_dependency")
    def test_process_dependency_type_with_abstract_type_type(
        self, mock_find_dependency
    ) -> None:
        complex_type = ClassFactory.create(tag=Tag.ELEMENT, abstract=True)
        mock_find_dependency.return_value = complex_type

        attr = AttrFactory.create()
        attr_type = attr.types[0]
        target = ClassFactory.create()
        target.attrs.append(attr)

        self.assertEqual(1, len(target.attrs))
        self.processor.process_dependency_type(target, attr, attr_type)
        self.assertEqual(0, len(target.attrs))

    def test_process_dependency_type_with_filtered_type(self) -> None:
        exclude, ignore = FilterAction.EXCLUDE, FilterAction.IGNORE
        cases = (
            ("{a}b", Tag.ELEMENT, False, exclude, Tag.ANY, "@a_element", "a"),
            ("b", Tag.ELEMENT, False, exclude, Tag.ANY, "@local_element", "##local"),
            ("{a}b", Tag.COMPLEX_TYPE, True, exclude, Tag.ANY, "@a_element", "a"),
            ("{a}b", Tag.COMPLEX_TYPE, False, exclude, Tag.ELEMENT, "foo", "x"),
            ("{a}b", Tag.ELEMENT, True, ignore, Tag.IGNORED, "foo", "x"),
        )
        for qname, tag, declaration, action, *expected in cases:
            with self.subTest(qname=qname, tag=tag, action=action):
                source = ClassFactory.create(
                    qname=qname, tag=tag, action=action, status=Status.FLATTENED
                )
                self.processor.container.set([source])
                attr_type = AttrType(qname, declaration=declaration)
                attr = AttrFactory.create(
                    types=[attr_type],
                    tag=Tag.ELEMENT,
                    name="foo",
                    namespace="x",
                    default="1",
                    fixed=True,
                )
                target = ClassFactory.create(attrs=[attr])
                self.processor.process_dependency_type(target, attr, attr_type)

                self.assertEqual(expected, [attr.tag, attr.name, attr.namespace])
                self.assertEqual(attr.name, attr.local_name)
                self.assertEqual(
                    [AttrTypeFactory.native(DataType.ANY_TYPE)], attr.types
                )
                self.assertIsNone(attr.default)
                self.assertFalse(attr.fixed)

    def test_process_types_with_filtered_alternative(self) -> None:
        for action in (FilterAction.EXCLUDE, FilterAction.IGNORE):
            with self.subTest(action=action):
                kept, filtered = ClassFactory.list(
                    2, tag=Tag.COMPLEX_TYPE, status=Status.FLATTENED
                )
                filtered.action = action
                self.processor.container.set([kept, filtered])
                types = [AttrType(kept.qname), AttrType(filtered.qname)]
                attr = AttrFactory.create(tag=Tag.ELEMENT, types=types)
                self.processor.process_types(ClassFactory.create(attrs=[attr]), attr)

                self.assertEqual(Tag.ELEMENT, attr.tag)
                self.assertEqual(
                    [AttrTypeFactory.native(DataType.ANY_TYPE)], attr.types
                )

    @mock.patch.object(ProcessAttributeTypes, "update_restrictions")
    @mock.patch.object(ProcessAttributeTypes, "copy_attribute_properties")
    def test_process_inner_type_with_simple_type(
        self, mock_copy_attribute_properties, mock_update_restrictions
    ) -> None:
        attr = AttrFactory.create(types=[AttrTypeFactory.create(qname="{bar}a")])
        inner = ClassFactory.simple_type(qname="{bar}a", status=Status.FLATTENED)
        target = ClassFactory.create(inner=[inner])

        self.processor.process_inner_type(target, attr, attr.types[0])
        self.assertNotIn(inner, target.inner)

        self.assertEqual(0, mock_update_restrictions.call_count)
        mock_copy_attribute_properties.assert_called_once_with(
            inner, target, attr, attr.types[0]
        )

    @mock.patch.object(ProcessAttributeTypes, "update_restrictions")
    @mock.patch.object(ProcessAttributeTypes, "copy_attribute_properties")
    def test_process_inner_type_with_complex_type(
        self, mock_copy_attribute_properties, mock_update_restrictions
    ) -> None:
        target = ClassFactory.create()
        inner = ClassFactory.elements(2, qname="a", status=Status.FLATTENED)
        attr = AttrFactory.create(types=[AttrTypeFactory.create(qname="a")])

        target.inner.append(inner)
        self.processor.process_inner_type(target, attr, attr.types[0])
        self.assertIn(inner, target.inner)
        self.assertEqual(0, mock_copy_attribute_properties.call_count)
        self.assertEqual(0, mock_update_restrictions.call_count)

    @mock.patch.object(ProcessAttributeTypes, "update_restrictions")
    @mock.patch.object(ProcessAttributeTypes, "copy_attribute_properties")
    def test_process_inner_type_with_circular_reference(
        self, mock_copy_attribute_properties, mock_update_restrictions
    ) -> None:
        target = ClassFactory.create()
        attr = AttrFactory.create()
        attr_type = AttrTypeFactory.create(circular=True)

        self.processor.process_inner_type(target, attr, attr_type)

        self.assertEqual(target.ref, attr_type.reference)
        self.assertEqual(0, mock_copy_attribute_properties.call_count)
        self.assertEqual(0, mock_update_restrictions.call_count)

    @mock.patch.object(ClassUtils, "copy_inner_class")
    def test_copy_attribute_properties(self, mock_copy_inner_class) -> None:
        source = ClassFactory.elements(1, qname="Foobar")
        source.attrs[0].restrictions.max_length = 100
        source.attrs[0].restrictions.min_length = 1
        source.attrs[0].restrictions.min_occurs = 0
        source.attrs[0].restrictions.max_occurs = 10
        source.attrs[0].help = "foo"
        source.attrs[0].types = [
            AttrTypeFactory.create(qname="first"),
            AttrTypeFactory.create(qname="second"),
        ]

        target = ClassFactory.elements(1)
        attr = target.attrs[0]
        attr.restrictions.min_occurs = 1
        attr.restrictions.max_occurs = 2
        attr.restrictions.min_length = 2
        attr.types.clear()
        attr.types.append(AttrTypeFactory.create(qname=source.name))

        self.assertEqual("Foobar", attr.types[0].name)
        self.processor.copy_attribute_properties(source, target, attr, attr.types[0])

        self.assertEqual("first", attr.types[0].name)
        self.assertEqual("second", attr.types[1].name)
        self.assertEqual("foo", attr.help)
        self.assertEqual(
            Restrictions(min_length=2, min_occurs=1, max_occurs=2, max_length=100),
            attr.restrictions,
        )
        mock_copy_inner_class.assert_has_calls(
            [
                mock.call(source, target, source.attrs[0].types[0]),
                mock.call(source, target, source.attrs[0].types[1]),
            ]
        )

    @mock.patch.object(ProcessAttributeTypes, "reset_attribute_type")
    def test_copy_attribute_properties_from_empty_source(
        self, mock_reset_attribute_type
    ) -> None:
        source = ClassFactory.create()
        target = ClassFactory.elements(1)
        attr = target.attrs[0]

        self.processor.copy_attribute_properties(source, target, attr, attr.types[0])

        mock_reset_attribute_type.assert_called_once_with(attr.types[0])

    def test_copy_attribute_properties_from_nillable_source(self) -> None:
        source = ClassFactory.elements(1, nillable=True)
        target = ClassFactory.elements(1)
        attr = target.attrs[0]

        self.processor.copy_attribute_properties(source, target, attr, attr.types[0])
        self.assertTrue(attr.restrictions.nillable)

    def test_copy_attribute_properties_to_nillable_attr(self) -> None:
        source = ClassFactory.elements(1)
        target = ClassFactory.elements(1)
        attr = target.attrs[0]
        attr.restrictions.nillable = True

        self.processor.copy_attribute_properties(source, target, attr, attr.types[0])
        self.assertTrue(attr.restrictions.nillable)

    def test_copy_attribute_properties_set_default_value_if_none(self) -> None:
        target = ClassFactory.create(attrs=AttrFactory.list(1, tag=Tag.ATTRIBUTE))
        attr = target.attrs[0]

        source = ClassFactory.elements(1)
        source.attrs[0].default = "foo"
        source.attrs[0].fixed = True

        self.processor.copy_attribute_properties(source, target, attr, attr.types[0])
        self.assertEqual("foo", attr.default)
        self.assertTrue(attr.fixed)

        source.attrs[0].default = "bar"
        source.attrs[0].fixed = False
        self.processor.copy_attribute_properties(source, target, attr, attr.types[0])
        self.assertEqual("foo", attr.default)
        self.assertTrue(attr.fixed)

    def test_find_dependency(self) -> None:
        attr_type = AttrTypeFactory.create(qname="a")

        element = ClassFactory.create(qname="a", tag=Tag.ELEMENT)
        complex_type = ClassFactory.create(qname="a", tag=Tag.COMPLEX_TYPE)
        simple_type = ClassFactory.create(qname="a", tag=Tag.SIMPLE_TYPE)
        target = ClassFactory.create()

        actual = self.processor.find_dependency(target, attr_type, Tag.ELEMENT)
        self.assertIsNone(actual)

        self.processor.container.extend([element, simple_type])
        actual = self.processor.find_dependency(target, attr_type, Tag.ELEMENT)
        self.assertEqual(simple_type, actual)

        actual = self.processor.find_dependency(simple_type, attr_type, Tag.ELEMENT)
        self.assertEqual(element, actual)

        actual = self.processor.find_dependency(target, attr_type, Tag.EXTENSION)
        self.assertEqual(simple_type, actual)

        self.processor.container.remove(simple_type)
        self.processor.container.add(complex_type)
        actual = self.processor.find_dependency(target, attr_type, Tag.ELEMENT)
        self.assertEqual(complex_type, actual)

        actual = self.processor.find_dependency(complex_type, attr_type, Tag.ELEMENT)
        self.assertEqual(element, actual)

        actual = self.processor.find_dependency(target, attr_type, Tag.COMPLEX_TYPE)
        self.assertEqual(complex_type, actual)

        attr_type.declaration = True
        actual = self.processor.find_dependency(target, attr_type, Tag.ELEMENT)
        self.assertEqual(element, actual)
        attr_type.declaration = False

        referenced = ClassFactory.create()
        self.processor.container.add(referenced)
        attr_type.reference = referenced.ref
        attr_type.qname = referenced.qname
        actual = self.processor.find_dependency(target, attr_type, Tag.EXTENSION)
        self.assertEqual(referenced, actual)

    def test_update_restrictions(self) -> None:
        attr = AttrFactory.native(DataType.NMTOKENS)
        self.processor.update_restrictions(attr, attr.types[0].datatype)
        self.assertTrue(attr.restrictions.tokens)

        attr = AttrFactory.native(DataType.IDREFS)
        self.processor.update_restrictions(attr, attr.types[0].datatype)
        self.assertTrue(attr.restrictions.tokens)
        self.assertTrue(attr.restrictions.idref)
        self.assertIsNone(attr.restrictions.id)

        attr = AttrFactory.native(DataType.IDREF)
        self.processor.update_restrictions(attr, attr.types[0].datatype)
        self.assertTrue(attr.restrictions.idref)
        self.assertIsNone(attr.restrictions.tokens)

        attr = AttrFactory.native(DataType.ID)
        self.processor.update_restrictions(attr, attr.types[0].datatype)
        self.assertTrue(attr.restrictions.id)
        self.assertIsNone(attr.restrictions.idref)

        attr = AttrFactory.native(DataType.BASE64_BINARY)
        self.processor.update_restrictions(attr, attr.types[0].datatype)
        self.assertEqual("base64", attr.restrictions.format)

        attr = AttrFactory.native(DataType.HEX_BINARY)
        self.processor.update_restrictions(attr, attr.types[0].datatype)
        self.assertEqual("base16", attr.restrictions.format)

        nm_tokens_type = AttrTypeFactory.native(DataType.NMTOKENS)
        self.processor.process_native_type(attr, nm_tokens_type)
        self.assertTrue(attr.restrictions.tokens)

    def test_detect_lazy_namespace(self) -> None:
        source = ClassFactory.create(namespace="foo", tag=Tag.ELEMENT)
        target = ClassFactory.create()
        attr = AttrFactory.create(namespace="##lazy")

        self.processor.detect_lazy_namespace(source, target, attr)
        self.assertEqual("foo", attr.namespace)

        attr.namespace = "##lazy"
        source.namespace = None
        self.processor.detect_lazy_namespace(source, target, attr)
        self.assertIsNone(attr.namespace)

        attr.namespace = "##lazy"
        target.namespace = "foo"
        self.processor.detect_lazy_namespace(source, target, attr)
        self.assertEqual("", attr.namespace)

        attr.namespace = "##lazy"
        self.processor.detect_lazy_namespace(None, target, attr)
        self.assertEqual("", attr.namespace)
