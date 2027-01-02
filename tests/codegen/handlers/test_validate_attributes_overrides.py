import sys
from unittest import mock

from xsdata.codegen.container import ClassContainer
from xsdata.codegen.handlers import ValidateAttributesOverrides
from xsdata.codegen.models import Status
from xsdata.logger import logger
from xsdata.models.config import GeneratorConfig
from xsdata.models.enums import DataType, Tag
from xsdata.utils.testing import (
    AttrFactory,
    ClassFactory,
    ExtensionFactory,
    FactoryTestCase,
)


class ValidateAttributesOverridesTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()

        self.container = ClassContainer(config=GeneratorConfig())
        self.processor = ValidateAttributesOverrides(container=self.container)

    def test_prohibit_parent_attrs(self) -> None:
        child = ClassFactory.create(
            status=Status.FLATTENING,
            attrs=[
                AttrFactory.create(name="el", tag=Tag.ELEMENT),
                AttrFactory.create(name="at", tag=Tag.ATTRIBUTE),
            ],
        )

        parent = ClassFactory.create(
            status=Status.FLATTENED,
            attrs=[
                AttrFactory.element(default="foo"),
                AttrFactory.attribute(),
                AttrFactory.extension(),
                AttrFactory.element(default="bar"),
            ],
        )

        child.extensions.append(
            ExtensionFactory.reference(parent.qname, tag=Tag.RESTRICTION)
        )
        self.container.extend((parent, child))
        self.processor.process(child)

        self.assertEqual(4, len(child.attrs))

        self.assertEqual(parent.attrs[0].name, child.attrs[0].name)
        self.assertEqual([], child.attrs[0].types)
        self.assertIsNone(child.attrs[0].default)
        self.assertTrue(child.attrs[0].is_prohibited)

        self.assertEqual(parent.attrs[3].name, child.attrs[1].name)
        self.assertEqual([], child.attrs[1].types)
        self.assertIsNone(child.attrs[1].default)
        self.assertTrue(child.attrs[1].is_prohibited)

    def test_process_merges_mixed_choices(self) -> None:
        inner = ClassFactory.create(qname="inner")
        shared = AttrFactory.element(name="a")
        nested = AttrFactory.reference("inner", name="b", forward=True)
        parent = ClassFactory.create(
            status=Status.FLATTENED,
            attrs=[AttrFactory.any(name="content", mixed=True)],
            inner=[inner],
        )
        parent.attrs[0].choices = [shared, nested]
        inner.parent = parent

        child = ClassFactory.create(
            status=Status.FLATTENED,
            attrs=[AttrFactory.any(name="content", mixed=True)],
            extensions=[ExtensionFactory.reference(parent.qname, tag=Tag.EXTENSION)],
        )
        child.attrs[0].choices = [shared.clone(), AttrFactory.element(name="c")]
        same = child.clone()
        same.qname = "same"
        same.attrs[0].choices.pop()
        self.container.extend((parent, child, same))

        self.processor.process(child)
        names = [choice.name for choice in child.attrs[0].choices]
        self.assertEqual(["b", "a", "c"], names)
        self.assertEqual(["inner"], [x.qname for x in child.inner])

        self.processor.process(same)
        self.assertEqual([], same.attrs)

    @mock.patch.object(ValidateAttributesOverrides, "resolve_conflict")
    @mock.patch.object(ValidateAttributesOverrides, "validate_override")
    def test_validate_attrs(
        self, mock_validate_override, mock_resolve_conflict
    ) -> None:
        class_a = ClassFactory.create(
            status=Status.FLATTENING,
            attrs=[
                AttrFactory.create(name="el", tag=Tag.ELEMENT),
                AttrFactory.create(name="at", tag=Tag.ATTRIBUTE),
            ],
        )

        class_b = ClassFactory.elements(2, status=Status.FLATTENED)
        class_c = ClassFactory.create(status=Status.FLATTENED)

        class_b.extensions.append(
            ExtensionFactory.reference(class_c.qname, tag=Tag.EXTENSION)
        )
        class_a.extensions.append(
            ExtensionFactory.reference(class_b.qname, tag=Tag.EXTENSION)
        )

        class_c.attrs.append(class_a.attrs[0].clone())
        class_c.attrs.append(class_a.attrs[1].clone())
        class_c.attrs[1].tag = Tag.ELEMENT

        self.container.extend((class_a, class_b, class_c))
        self.processor.process(class_a)

        mock_validate_override.assert_called_once_with(
            class_a, class_a.attrs[0], class_c.attrs[0]
        )
        mock_resolve_conflict.assert_called_once_with(
            class_a.attrs[1], class_c.attrs[1]
        )

    def test_breaks_order(self) -> None:
        parent = ClassFactory.elements(3, status=Status.FLATTENED)
        parent.attrs[0].restrictions.choice = 1
        parent.attrs[1].restrictions.choice = 1
        child = ClassFactory.create(status=Status.FLATTENED)
        child.attrs = [parent.attrs[0].clone(), parent.attrs[2].clone()]
        child.attrs[0].restrictions.min_occurs = 0
        child.extensions.append(
            ExtensionFactory.reference(parent.qname, tag=Tag.RESTRICTION)
        )
        self.container.extend((parent, child))
        base_attrs_map = self.processor.base_attrs_map(child)
        first, last = child.attrs

        def breaks_order() -> bool:
            return self.processor.breaks_order(child, first, base_attrs_map)

        self.assertFalse(breaks_order())

        self.container.config.output.compound_fields.enabled = True
        self.assertTrue(breaks_order())
        self.assertFalse(self.processor.breaks_order(child, last, base_attrs_map))

        child.attrs = [last, first]
        self.assertFalse(breaks_order())

        child.attrs = [first, last]
        parent.attrs[1].restrictions.choice = None
        self.assertFalse(breaks_order())

        parent.attrs[1].restrictions.choice = 1
        child.extensions[0].tag = Tag.EXTENSION
        self.assertFalse(breaks_order())

        child.extensions[0].tag = Tag.RESTRICTION
        self.processor.process(child)
        self.assertTrue(all(attr.is_prohibited for attr in child.attrs))

    def test_validate_attrs_remove_non_overriding_prohibited_attrs(self) -> None:
        target = ClassFactory.elements(1)
        target.attrs[0].restrictions.max_occurs = 0

        self.processor.process(target)
        self.assertEqual(0, len(target.attrs))

    def test_overrides(self) -> None:
        a = AttrFactory.create(tag=Tag.SIMPLE_TYPE)
        b = a.clone()

        self.assertTrue(self.processor.overrides(a, b))

        b.tag = Tag.EXTENSION
        self.assertTrue(self.processor.overrides(a, b))

        b.namespace = "foo"
        self.assertFalse(self.processor.overrides(a, b))

    def test_validate_override(self) -> None:
        attr_a = AttrFactory.create()
        attr_b = attr_a.clone()
        attr_b.parent = ClassFactory.create().qname
        target = ClassFactory.create()
        target.attrs.append(attr_a)

        # 100 Match remove override attrs
        self.processor.validate_override(target, attr_a, attr_b)
        self.assertEqual(0, len(target.attrs))

        # default doesn't match
        target.attrs.append(attr_a)
        attr_b.default = "1"
        self.processor.validate_override(target, attr_a, attr_b)
        self.assertEqual(1, len(target.attrs))

        # mixed doesn't match
        attr_b.default = attr_a.default
        attr_b.mixed = True
        self.processor.validate_override(target, attr_a, attr_b)
        self.assertEqual(1, len(target.attrs))

        # fixed doesn't match
        attr_b.mixed = attr_a.mixed
        attr_b.fixed = True
        self.processor.validate_override(target, attr_a, attr_b)
        self.assertEqual(1, len(target.attrs))

        # Restrictions don't match
        attr_b.fixed = attr_a.fixed
        attr_a.restrictions.tokens = not attr_b.restrictions.tokens
        attr_a.restrictions.nillable = not attr_b.restrictions.nillable
        attr_a.restrictions.min_occurs = 0
        attr_b.restrictions.min_occurs = 1
        attr_a.restrictions.max_occurs = 0
        attr_b.restrictions.max_occurs = 1

        self.processor.validate_override(target, attr_a, attr_b)
        self.assertEqual(1, len(target.attrs))

        # Restrictions are compatible again
        attr_a.restrictions.tokens = attr_b.restrictions.tokens
        attr_a.restrictions.nillable = attr_b.restrictions.nillable
        attr_a.restrictions.min_occurs = attr_b.restrictions.min_occurs = 1
        attr_a.restrictions.max_occurs = attr_b.restrictions.max_occurs = 1
        self.processor.validate_override(target, attr_a, attr_b)
        self.assertEqual(0, len(target.attrs))

        # Source is list, parent is not
        target.attrs.append(attr_a)
        attr_a.restrictions.min_occurs = None
        attr_a.restrictions.max_occurs = 10
        attr_b.restrictions.min_occurs = None
        attr_b.restrictions.max_occurs = None
        attr_b.accepts_none = True
        with self.assertLogs(logger, "WARNING") as logs:
            self.processor.validate_override(target, attr_a, attr_b)
        self.assertEqual(sys.maxsize, attr_b.restrictions.max_occurs)
        self.assertFalse(attr_b.accepts_none)
        self.assertIn(
            f"Field `{attr_b.parent}::{attr_b.name}` is a list because its child "
            f"`{target.qname}` allows many values",
            logs.output[0],
        )

        # Parent is list, source is not
        target.attrs = [attr_a]
        attr_a.restrictions.min_occurs = 0
        attr_a.restrictions.max_occurs = 1
        attr_b.restrictions.min_occurs = 0
        attr_b.restrictions.max_occurs = 2
        attr_a.accepts_none = True
        with self.assertLogs(logger, "WARNING") as logs:
            self.processor.validate_override(target, attr_a, attr_b)
        self.assertEqual(2, attr_a.restrictions.max_occurs)
        self.assertFalse(attr_a.accepts_none)
        self.assertIn(
            f"Field `{target.name}::{attr_a.name}` is a list because its parent "
            f"`{attr_b.parent}` allows many values",
            logs.output[0],
        )

        # Source is list, parent is prohibited
        target.attrs = [attr_a]
        attr_a.restrictions.min_occurs = None
        attr_a.restrictions.max_occurs = 10
        attr_b.restrictions.min_occurs = 0
        attr_b.restrictions.max_occurs = 0
        self.processor.validate_override(target, attr_a, attr_b)
        self.assertEqual(0, attr_b.restrictions.max_occurs)
        self.assertIn(attr_a, target.attrs)

        # Parent is any type, source isn't, skip
        attr_a = AttrFactory.native(DataType.STRING)
        attr_b = AttrFactory.native(DataType.ANY_SIMPLE_TYPE)
        target = ClassFactory.create(attrs=[attr_a])
        self.processor.validate_override(target, attr_a.clone(), attr_b)
        self.assertEqual(attr_a, target.attrs[0])

    def test_validate_override_with_narrower_type(self) -> None:
        base = ClassFactory.create(qname="base")
        middle = ClassFactory.create(
            qname="middle", extensions=[ExtensionFactory.reference("base")]
        )
        narrow = ClassFactory.create(
            qname="narrow", extensions=[ExtensionFactory.reference("middle")]
        )
        self.container.extend([base, middle, narrow, ClassFactory.create(qname="x")])
        output = self.container.config.output
        cases = (
            ("narrow", "base", {}, {}, True),
            ("base", "base", {}, {}, False),
            ("base", "narrow", {}, {}, False),
            ("x", "base", {}, {}, False),
            ("narrow", "base", {"max_occurs": 2}, {}, False),
            ("narrow", "base", {"max_occurs": 2}, {"frozen": True}, True),
            ("narrow", "base", {"max_occurs": 2}, {"generic": True}, True),
            ("narrow", "base", {"choice": 1}, {}, True),
            ("narrow", "base", {"choice": 1}, {"compound": True}, False),
            ("narrow", "base", {}, {"compound": True}, True),
            ("narrow", "base", {}, {"wrapper": True}, False),
        )
        for child, parent, restrictions, config, expected in cases:
            with self.subTest(child=child, parent=parent, **restrictions, **config):
                output.format.frozen = config.get("frozen", False)
                output.generic_collections = config.get("generic", False)
                output.compound_fields.enabled = config.get("compound", False)
                output.wrapper_fields = config.get("wrapper", False)
                attr = AttrFactory.reference(child, name="a")
                parent_attr = AttrFactory.reference(parent, name="a")
                for key, value in restrictions.items():
                    setattr(attr.restrictions, key, value)
                    setattr(parent_attr.restrictions, key, value)
                target = ClassFactory.create(attrs=[attr])

                self.processor.validate_override(target, attr, parent_attr)

                self.assertEqual([attr] if expected else [], target.attrs)

    def test_resolve_conflicts(self) -> None:
        a = AttrFactory.create(name="foo", tag=Tag.ATTRIBUTE)
        b = a.clone()
        b.tag = Tag.ELEMENT
        self.processor.resolve_conflict(a, b)

        self.assertEqual("foo_Attribute", a.name)
        self.assertEqual("foo", b.name)
