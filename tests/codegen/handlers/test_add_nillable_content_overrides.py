from xsdata.codegen.container import ClassContainer
from xsdata.codegen.handlers import AddNillableContentOverrides
from xsdata.models.config import GeneratorConfig
from xsdata.models.enums import DataType, Tag
from xsdata.utils.testing import (
    AttrFactory,
    ClassFactory,
    ExtensionFactory,
    FactoryTestCase,
)


class AddNillableContentOverridesTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()

        self.container = ClassContainer(config=GeneratorConfig())
        self.processor = AddNillableContentOverrides(container=self.container)

    def test_process(self) -> None:
        base = ClassFactory.create(
            attrs=[AttrFactory.extension(), AttrFactory.attribute()]
        )
        target = ClassFactory.create(
            nillable=True, extensions=[ExtensionFactory.reference(base.qname)]
        )
        self.container.extend([base, target])

        self.processor.process(target)

        self.assertEqual(1, len(target.attrs))
        self.assertEqual(base.attrs[0].name, target.attrs[0].name)
        self.assertTrue(target.attrs[0].is_nillable)
        self.assertFalse(base.attrs[0].is_nillable)

    def test_process_with_nillable_base_text(self) -> None:
        base = ClassFactory.create(attrs=[AttrFactory.extension()])
        base.attrs[0].restrictions.nillable = True
        target = ClassFactory.create(
            nillable=True, extensions=[ExtensionFactory.reference(base.qname)]
        )
        self.container.extend([base, target])

        self.processor.process(target)

        self.assertEqual(0, len(target.attrs))

    def test_process_with_own_text(self) -> None:
        base = ClassFactory.create(attrs=[AttrFactory.extension()])
        target = ClassFactory.create(
            nillable=True,
            attrs=[AttrFactory.extension()],
            extensions=[ExtensionFactory.reference(base.qname)],
        )
        self.container.extend([base, target])

        self.processor.process(target)

        self.assertEqual(1, len(target.attrs))
        self.assertTrue(target.attrs[0].is_nillable)

    def test_process_with_nillable_elements(self) -> None:
        base = ClassFactory.create(attrs=[AttrFactory.extension()])
        child = ClassFactory.create(
            tag=Tag.COMPLEX_TYPE,
            attrs=[AttrFactory.attribute()],
            extensions=[ExtensionFactory.reference(base.qname)],
        )
        other = ClassFactory.create(
            tag=Tag.COMPLEX_TYPE, attrs=[AttrFactory.extension()]
        )
        inner = ClassFactory.create(
            tag=Tag.COMPLEX_TYPE, attrs=[AttrFactory.extension()]
        )
        enum = ClassFactory.enumeration(1)
        target = ClassFactory.create(
            attrs=[
                AttrFactory.native(DataType.INT),
                AttrFactory.reference(child.qname, reference=child.ref),
                AttrFactory.reference(enum.qname, reference=enum.ref),
                AttrFactory.reference(inner.qname, forward=True),
                AttrFactory.reference("self", circular=True),
                AttrFactory.reference(other.qname, reference=other.ref),
            ],
            inner=[inner],
        )
        for attr in target.attrs[:-1]:
            attr.restrictions.nillable = True
        self.container.extend([base, child, other, enum, target])

        self.processor.process(target)

        self.assertTrue(child.attrs[0].is_nillable)
        self.assertEqual(base.attrs[0].name, child.attrs[0].name)
        self.assertTrue(inner.attrs[0].is_nillable)
        self.assertFalse(base.attrs[0].is_nillable)
        self.assertFalse(other.attrs[0].is_nillable)
        self.assertFalse(enum.attrs[0].is_nillable)
        self.assertEqual(6, len(target.attrs))

    def test_process_with_required_elements(self) -> None:
        base = ClassFactory.create(
            attrs=[
                AttrFactory.element(name="inherited"),
                AttrFactory.element(name="overridden"),
                AttrFactory.attribute(name="attribute"),
            ]
        )
        target = ClassFactory.create(
            nillable=True,
            attrs=[
                AttrFactory.element(name="overridden"),
                AttrFactory.any(name="wildcard"),
                AttrFactory.element(name="optional"),
                AttrFactory.element(name="repeated"),
                AttrFactory.element(name="default", default="1"),
                AttrFactory.element(name="nillable"),
            ],
            extensions=[ExtensionFactory.reference(base.qname)],
        )
        target.attrs[2].restrictions.min_occurs = 0
        target.attrs[3].restrictions.max_occurs = 2
        target.attrs[5].restrictions.nillable = True
        self.container.extend([base, target])

        self.processor.process(target)
        self.processor.process(target)

        self.assertEqual(
            ["overridden", "wildcard", "inherited"],
            [attr.name for attr in target.attrs if attr.accepts_none],
        )
        self.assertEqual(7, len(target.attrs))
        self.assertFalse(any(attr.accepts_none for attr in base.attrs))
        self.assertTrue(target.accepts_nil)
        self.assertTrue(base.accepts_nil)

    def test_process_not_nillable(self) -> None:
        base = ClassFactory.create(attrs=[AttrFactory.extension()])
        target = ClassFactory.create(
            extensions=[ExtensionFactory.reference(base.qname)]
        )
        self.container.extend([base, target])

        self.processor.process(target)

        self.assertEqual(0, len(target.attrs))

    def test_process_without_base_text(self) -> None:
        base = ClassFactory.create(attrs=[AttrFactory.attribute()])
        target = ClassFactory.create(
            nillable=True, extensions=[ExtensionFactory.reference(base.qname)]
        )
        self.container.extend([base, target])

        self.processor.process(target)

        self.assertEqual(0, len(target.attrs))
