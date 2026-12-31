from xsdata.codegen.container import ClassContainer
from xsdata.codegen.handlers import VacuumInnerClasses
from xsdata.models.config import GeneratorConfig, NameCase
from xsdata.models.enums import DataType
from xsdata.utils.testing import (
    AttrFactory,
    ClassFactory,
    ExtensionFactory,
    FactoryTestCase,
)


class VacuumInnerClassesTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.processor = VacuumInnerClasses(ClassContainer(GeneratorConfig()))

    def test_remove_duplicate_inners(self) -> None:
        target = ClassFactory.elements(3)

        inner_1 = ClassFactory.elements(2)
        inner_2 = inner_1.clone()

        target.inner.extend([inner_1, inner_2])

        target.attrs[1].types[0].qname = inner_1.qname
        target.attrs[1].types[0].forward = True
        target.attrs[1].types[0].reference = 4

        target.attrs[2].types[0].qname = inner_2.qname
        target.attrs[2].types[0].forward = True
        target.attrs[2].types[0].circular = True
        target.attrs[2].types[0].reference = 5

        self.processor.process(target)
        self.assertEqual(1, len(target.inner))

    def test_remove_inner(self) -> None:
        target = ClassFactory.elements(3)

        inner_1 = ClassFactory.elements(2)
        inner_2 = ClassFactory.create(extensions=ExtensionFactory.list(2))

        inner_3 = ClassFactory.create()
        inner_4 = ClassFactory.create(
            extensions=[ExtensionFactory.reference("foo", reference=15)]
        )

        target.inner.extend([inner_1, inner_2, inner_3, inner_4])

        target.attrs[1].types[0].qname = inner_3.qname
        target.attrs[1].types[0].forward = True
        target.attrs[1].types[0].reference = 4

        target.attrs[2].types[0].qname = inner_4.qname
        target.attrs[2].types[0].forward = True
        target.attrs[2].types[0].circular = True
        target.attrs[2].types[0].reference = 5

        self.processor.process(target)

        self.assertEqual(2, len(target.inner))

        # Not bare: has attrs
        self.assertIn(inner_1, target.inner)
        # Not bare: has more than one extension
        self.assertIn(inner_2, target.inner)

        self.assertEqual(str(DataType.ANY_SIMPLE_TYPE), target.attrs[1].types[0].qname)
        self.assertEqual(0, target.attrs[1].types[0].reference)
        self.assertFalse(target.attrs[1].types[0].forward)
        self.assertFalse(target.attrs[1].types[0].circular)
        self.assertTrue(target.attrs[1].types[0].native)

        self.assertEqual(
            inner_4.extensions[0].type.qname, target.attrs[2].types[0].qname
        )
        self.assertEqual(
            inner_4.extensions[0].type.reference, target.attrs[2].types[0].reference
        )
        self.assertFalse(target.attrs[2].types[0].forward)
        self.assertFalse(target.attrs[2].types[0].circular)
        self.assertFalse(target.attrs[2].types[0].native)

    def test_remove_bare_local_type(self) -> None:
        extension = ExtensionFactory.reference("foo", reference=15)
        bare = ClassFactory.create(local_type=True, extensions=[extension])
        empty = ClassFactory.create(local_type=True)
        named = ClassFactory.create(extensions=[extension.clone()])
        classes = [bare, empty, named]
        users = [
            ClassFactory.create(
                attrs=[
                    AttrFactory.reference(obj.qname, reference=obj.ref)
                    for obj in classes
                ]
            )
            for _ in range(2)
        ]

        # One uses them before they are removed, one after
        container = self.processor.container
        container.extend([users[0], *classes, users[1]])
        for obj in container:
            self.processor.process(obj)

        self.assertEqual([users[0], named, users[1]], list(container))
        for user in users:
            types = [attr.types[0] for attr in user.attrs]
            self.assertEqual([15, 0, named.ref], [tp.reference for tp in types])
            self.assertEqual("foo", types[0].qname)
            self.assertEqual(DataType.ANY_SIMPLE_TYPE, types[1].datatype)

    def test_rename_inner(self) -> None:
        outer = ClassFactory.create(qname="{xsdata}foo")
        inner = ClassFactory.elements(1, qname="{xsdata}foo")
        outer.attrs.append(
            AttrFactory.reference(inner.qname, forward=True, reference=inner.ref)
        )
        outer.inner.append(inner)

        self.assertEqual("{xsdata}foo", outer.attrs[0].types[0].qname)
        self.assertEqual("{xsdata}foo", outer.inner[0].qname)

        self.processor.process(outer)

        self.assertEqual("{xsdata}foo_Inner", outer.attrs[0].types[0].qname)
        self.assertEqual("{xsdata}foo_Inner", outer.inner[0].qname)

    def test_rename_inner_with_field_name(self) -> None:
        outer = ClassFactory.create(qname="order")
        inner = ClassFactory.create(qname="Item")
        nested = ClassFactory.create(qname="Part")
        nested.attrs.append(
            AttrFactory.reference(
                "Item", name="Child", forward=True, reference=inner.ref
            )
        )
        inner.attrs.append(
            AttrFactory.reference(
                "Part", name="Spare", forward=True, reference=nested.ref
            )
        )
        inner.inner.append(nested)
        outer.attrs.append(
            AttrFactory.reference(
                "Item", name="Item", forward=True, reference=inner.ref
            )
        )
        outer.inner.append(inner)

        self.processor.process(outer)
        self.assertEqual("Item", inner.qname)

        conventions = self.processor.container.config.conventions
        conventions.class_name.case = NameCase.ORIGINAL
        conventions.field_name.case = NameCase.ORIGINAL
        self.processor.process(outer)
        self.processor.process(inner)

        self.assertEqual("Item_Inner", inner.qname)
        self.assertEqual("Item_Inner", outer.attrs[0].types[0].qname)
        self.assertEqual("Item_Inner", nested.attrs[0].types[0].qname)
        self.assertEqual("Part", nested.qname)
