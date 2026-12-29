from typing import Any

from xsdata.codegen.container import ClassContainer, Steps
from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.handlers import FlattenAttributeGroups
from xsdata.codegen.models import Class, Status
from xsdata.models.config import GeneratorConfig
from xsdata.models.enums import Tag
from xsdata.utils.testing import AttrFactory, ClassFactory, FactoryTestCase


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
        self.assertEqual(["inner_one", "inner_two"], [x.name for x in target.inner])

        for inner in target.inner:
            self.assertEqual(["one", "two"], [x.name for x in inner.attrs])
            self.assertEqual(0, len(inner.inner))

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

        def tree(obj: Class) -> list:
            attrs = [attr.name for attr in obj.attrs]
            return [obj.name, attrs, *map(tree, obj.inner)]

        # The first group refers to itself, that reference is dropped
        first = create("first", "first", element("a", "second"), tag=Tag.GROUP)
        second = create("second", "first", element("b", "third"), tag=Tag.GROUP)
        third = create("third", "third", element("c", "second"), tag=Tag.GROUP)
        target = create("root", "first", element("other", "first"))
        self.processor.container.extend([first, second, third, target])
        self.processor.container.process_classes(Steps.UNGROUP)

        c = ["c", ["b", "a"]]
        a = ["a", ["b", "a"], ["b", ["c"], c]]
        other = ["other", ["a"], a]
        self.assertEqual(["root", ["other", "a"], other, a], tree(target))

    def test_process_shares_group_enumerations(self) -> None:
        kind = ClassFactory.enumeration(1, qname="kind")
        nested_kind = ClassFactory.enumeration(1, qname="kind")
        box = ClassFactory.create(
            qname="box",
            attrs=[AttrFactory.reference(qname="kind", forward=True)],
            inner=[nested_kind],
        )
        group = ClassFactory.create(
            qname="group",
            tag=Tag.GROUP,
            attrs=[
                AttrFactory.reference(qname="kind", forward=True),
                AttrFactory.reference(qname="box", forward=True),
            ],
            inner=[kind, box],
        )
        nested_kind.parent = box
        kind.parent = group
        box.parent = group
        first = ClassFactory.create(
            attrs=[AttrFactory.reference(qname="group", tag=Tag.GROUP)]
        )
        second = first.clone(qname="second")
        self.processor.container.extend([group, first, second])

        self.processor.container.process_classes(Steps.UNGROUP)

        self.assertEqual([kind], self.processor.container.data["group_kind"])
        for target in (first, second):
            self.assertEqual(kind.ref, target.attrs[0].types[0].reference)
            self.assertFalse(target.attrs[0].types[0].forward)
            self.assertEqual(["box"], [inner.name for inner in target.inner])

            nested = target.inner[0].attrs[0].types[0]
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
