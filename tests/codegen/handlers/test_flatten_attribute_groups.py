from typing import Any

from xsdata.codegen.container import ClassContainer, Steps
from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.handlers import FlattenAttributeGroups
from xsdata.codegen.models import Class, Status
from xsdata.models.config import GeneratorConfig
from xsdata.models.enums import DataType, Tag
from xsdata.utils.testing import (
    AttrFactory,
    ClassFactory,
    ExtensionFactory,
    FactoryTestCase,
)


class FlattenAttributeGroupsTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()

        container = ClassContainer(config=GeneratorConfig())
        self.processor = FlattenAttributeGroups(container=container)

    def test_process(self) -> None:
        group = ClassFactory.create(qname="group", tag=Tag.GROUP)
        group.attrs = [
            AttrFactory.reference(name="one", qname="inner_one", forward=True),
            AttrFactory.reference(name="two", qname="inner_two", forward=True),
        ]
        inner_one = ClassFactory.create(
            qname="inner_one",
            tag=Tag.COMPLEX_TYPE,
            attrs=[
                AttrFactory.reference(qname="group", tag=Tag.GROUP),
            ],
        )
        inner_two = inner_one.clone(qname="inner_two")
        inner_one.parent = group
        inner_two.parent = group
        group.inner.extend([inner_one, inner_two])
        target = ClassFactory.create(
            attrs=[
                AttrFactory.reference(qname="group", tag=Tag.GROUP),
            ]
        )
        self.processor.container.extend([group, target])
        self.processor.container.process()

        self.assertEqual(["one", "two"], [x.name for x in target.attrs])
        self.assertEqual([], target.inner)

        for inner in (inner_one, inner_two):
            self.assertEqual(["one", "two"], [x.name for x in inner.attrs])
            self.assertEqual([], inner.inner)

    def test_process_with_groups_that_lead_back_to_each_other(self) -> None:
        def create(name: str, group: str, inner: Class, **kwargs: Any) -> Class:
            attrs = [
                AttrFactory.reference(name=inner.name, qname=inner.name, forward=True),
                AttrFactory.reference(qname=group, tag=Tag.GROUP),
            ]
            obj = ClassFactory.create(qname=name, attrs=attrs, inner=[inner], **kwargs)
            inner.parent = obj
            return obj

        def element(name: str, group: str) -> Class:
            attr = AttrFactory.reference(qname=group, tag=Tag.GROUP)
            return ClassFactory.create(qname=name, attrs=[attr])

        # The first group refers to itself, that reference is dropped
        first = create("first", "first", element("a", "second"), tag=Tag.GROUP)
        second = create("second", "first", element("b", "third"), tag=Tag.GROUP)
        third = create("third", "third", element("c", "second"), tag=Tag.GROUP)
        target = create("root", "first", element("other", "first"))
        self.processor.container.extend([first, second, third, target])
        self.processor.container.process_classes(Steps.UNGROUP)

        expected = {
            "first_a": ["b", "a"],
            "second_b": ["c"],
            "third_c": ["b", "a"],
            "root": ["other", "a"],
        }
        container = self.processor.container
        for name, attrs in expected.items():
            obj = container.first(name)
            self.assertEqual(attrs, [attr.name for attr in obj.attrs])

        self.assertEqual(["other"], [inner.name for inner in target.inner])
        self.assertEqual(["a"], [attr.name for attr in target.inner[0].attrs])

    def test_process_shares_inner_classes(self) -> None:
        any_type = ExtensionFactory.native(DataType.ANY_TYPE)
        string = ExtensionFactory.native(DataType.STRING)
        nested_kind = ClassFactory.enumeration(1, qname="kind")
        box = ClassFactory.create(
            qname="box",
            attrs=[AttrFactory.reference(qname="kind", forward=True)],
            inner=[nested_kind],
        )
        nested_kind.parent = box
        shared = [
            ClassFactory.enumeration(1, qname="kind"),
            box,
            ClassFactory.create(qname="mixed", mixed=True),
            ClassFactory.create(qname="any", extensions=[any_type]),
        ]
        copied = [
            ClassFactory.create(qname="empty"),
            ClassFactory.create(qname="text", extensions=[string]),
        ]
        group = ClassFactory.create(
            qname="group",
            tag=Tag.GROUP,
            attrs=[
                AttrFactory.reference(qname=inner.qname, forward=True)
                for inner in (*shared, *copied)
            ],
            inner=[*shared, *copied],
        )
        for inner in group.inner:
            inner.parent = group
        first = ClassFactory.create(
            attrs=[AttrFactory.reference(qname="group", tag=Tag.GROUP)]
        )
        second = first.clone(qname="second")
        self.processor.container.extend([group, first, second])

        self.processor.container.process_classes(Steps.UNGROUP)

        for name, inner in zip(("kind", "box", "mixed", "any"), shared, strict=True):
            self.assertEqual([inner], self.processor.container.data[f"group_{name}"])

        for target in (first, second):
            types = [attr.types[0] for attr in target.attrs]
            references = [tp.reference for tp in types if not tp.forward]
            self.assertEqual([inner.ref for inner in shared], references)
            self.assertEqual(["empty", "text"], [x.name for x in target.inner])

        nested = box.attrs[0].types[0]
        self.assertEqual("kind", nested.qname)
        self.assertTrue(nested.forward)

    def test_process_attribute_with_self_reference(self) -> None:
        group_attr = AttrFactory.attribute_group(name="bar")
        target = ClassFactory.create(qname="bar", tag=Tag.ATTRIBUTE_GROUP)
        target.attrs.append(group_attr)

        target.status = Status.FLATTENING
        self.processor.container.add(target)

        self.processor.process_attribute(target, group_attr)
        self.assertFalse(group_attr in target.attrs)

    def test_process_attribute_with_unknown_source(self) -> None:
        group_attr = AttrFactory.attribute_group(name="bar")
        target = ClassFactory.create()
        target.attrs.append(group_attr)

        with self.assertRaises(CodegenError):
            self.processor.process_attribute(target, group_attr)
