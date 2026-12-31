import sys

from xsdata.codegen.mappers.mixins import RawDocumentMapper
from xsdata.models.enums import DataType, QNames, Tag
from xsdata.utils.testing import AttrFactory, ClassFactory, FactoryTestCase


class RawDocumentMapperTests(FactoryTestCase):
    def test_build_attr_type(self) -> None:
        actual = RawDocumentMapper.build_attr_type(QNames.XSI_TYPE, "")
        self.assertEqual(str(DataType.QNAME), actual.qname)
        self.assertTrue(actual.native)

        actual = RawDocumentMapper.build_attr_type("name", "foo")
        self.assertEqual(str(DataType.STRING), actual.qname)
        self.assertTrue(actual.native)

        actual = RawDocumentMapper.build_attr_type("name", "")
        self.assertEqual(str(DataType.ANY_SIMPLE_TYPE), actual.qname)
        self.assertTrue(actual.native)

        actual = RawDocumentMapper.build_attr_type("name", None)
        self.assertEqual(str(DataType.ANY_SIMPLE_TYPE), actual.qname)
        self.assertTrue(actual.native)

        actual = RawDocumentMapper.build_attr_type("name", 1)
        self.assertEqual(str(DataType.SHORT), actual.qname)
        self.assertTrue(actual.native)

        actual = RawDocumentMapper.build_attr_type("name", "1.9")
        self.assertEqual(str(DataType.DOUBLE), actual.qname)
        self.assertTrue(actual.native)

    def test_add_attribute(self) -> None:
        target = ClassFactory.elements(2)
        attr = target.attrs[0].clone()
        attr.index += 1

        RawDocumentMapper.add_attribute(target, attr)

        self.assertEqual(2, len(target.attrs))
        self.assertEqual(sys.maxsize, target.attrs[0].restrictions.max_occurs)
        self.assertEqual(1, len(target.attrs[0].types))

        attr = target.attrs[1].clone()
        RawDocumentMapper.add_attribute(target, attr)

        attr = AttrFactory.create()
        RawDocumentMapper.add_attribute(target, attr)
        self.assertEqual(3, len(target.attrs))

    def test_select_namespace(self) -> None:
        self.assertEqual("a", RawDocumentMapper.select_namespace("a", "a", Tag.ELEMENT))
        self.assertEqual("b", RawDocumentMapper.select_namespace("b", "a", Tag.ELEMENT))
        self.assertEqual("", RawDocumentMapper.select_namespace(None, "a", Tag.ELEMENT))

        self.assertEqual(
            "a", RawDocumentMapper.select_namespace("a", "a", Tag.ATTRIBUTE)
        )
        self.assertEqual(
            "b", RawDocumentMapper.select_namespace("b", "a", Tag.ATTRIBUTE)
        )
        self.assertIsNone(RawDocumentMapper.select_namespace(None, "a", Tag.ATTRIBUTE))
