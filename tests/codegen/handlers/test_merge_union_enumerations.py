from xsdata.codegen.handlers import MergeUnionEnumerations
from xsdata.codegen.models import Class
from xsdata.models.enums import DataType, Tag
from xsdata.utils.testing import (
    AttrFactory,
    ClassFactory,
    ExtensionFactory,
    FactoryTestCase,
)


class MergeUnionEnumerationsTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.processor = MergeUnionEnumerations()

    def test_process(self) -> None:
        first = self.enumeration("foo", Tag.UNION, "a", "b")
        second = self.enumeration("foo", Tag.UNION, "b", "c")
        other = self.enumeration("bar", Tag.UNION, "d")
        target = ClassFactory.create(inner=[first, second, other])
        extensions = first.extensions + second.extensions

        self.processor.process(target)

        self.assertEqual([first.ref, other.ref], [x.ref for x in target.inner])
        self.assertEqual(["a", "b", "c"], [attr.default for attr in first.attrs])
        self.assertEqual(["d"], [attr.default for attr in other.attrs])
        self.assertEqual(extensions, first.extensions)

    def test_process_ignores_other_inner_classes(self) -> None:
        first = self.enumeration("foo", Tag.UNION, "a")
        second = self.enumeration("foo", Tag.ALTERNATIVE, "b")
        third = ClassFactory.elements(1, qname="foo", container=Tag.UNION)
        target = ClassFactory.create(inner=[first, second, third])

        self.processor.process(target)

        self.assertEqual(3, len(target.inner))
        self.assertEqual(["a"], [attr.default for attr in first.attrs])

    @classmethod
    def enumeration(cls, qname: str, container: str, *values: str) -> Class:
        return ClassFactory.create(
            qname=qname,
            tag=Tag.SIMPLE_TYPE,
            container=container,
            attrs=[AttrFactory.enumeration(default=value) for value in values],
            extensions=[ExtensionFactory.native(DataType.STRING)],
        )
