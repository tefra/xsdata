from unittest import mock

from xsdata.codegen.container import ClassContainer
from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.handlers import FilterClasses
from xsdata.models.config import (
    FilterAction,
    FilterType,
    GeneratorConfig,
    GeneratorFilter,
)
from xsdata.models.enums import Tag
from xsdata.utils.testing import (
    AttrFactory,
    ClassFactory,
    ExtensionFactory,
    FactoryTestCase,
)


class FilterClassesTests(FactoryTestCase):
    maxDiff = None

    def setUp(self) -> None:
        super().setUp()

        self.container = ClassContainer(config=GeneratorConfig())
        self.handler = FilterClasses(self.container)

    def test_filter_all_globals(self) -> None:
        complex_type = ClassFactory.elements(1)
        enum_1 = ClassFactory.enumeration(2)
        complex_type.attrs[0].types[0].reference = enum_1.ref

        simple_type = ClassFactory.simple_type()
        enum_2 = ClassFactory.enumeration(3)
        simple_type.attrs[0].types[0].reference = enum_2.ref

        element = ClassFactory.create(tag=Tag.ELEMENT, abstract=True)

        unused, used, nested = ClassFactory.list(
            3, tag=Tag.COMPLEX_TYPE, local_type=True
        )
        for obj, inner in ((complex_type, used), (used, nested)):
            obj.attrs.append(AttrFactory.reference(inner.qname, reference=inner.ref))

        expected = [complex_type, enum_1, element, used, nested]
        self.container.extend([complex_type, enum_1, simple_type, enum_2, element])
        self.container.extend([unused, used, nested])
        self.handler.run()
        self.assertEqual(expected, list(self.container))

    def test_filter_all_globals_with_actions(self) -> None:
        classes = ClassFactory.list(6, tag=Tag.COMPLEX_TYPE)
        base, child, middle, grandchild, used, unused = classes
        element = ClassFactory.create(tag=Tag.ELEMENT)
        bases = ((child, base), (middle, base), (grandchild, middle), (element, base))
        for obj, parent in bases:
            extension = ExtensionFactory.reference(parent.qname)
            extension.type.reference = parent.ref
            obj.extensions.append(extension)

        child.attrs.append(AttrFactory.reference(used.qname, reference=used.ref))
        self.container.extend([*classes, element])

        unused.action = FilterAction.EXCLUDE
        actual = self.handler.filter_all_globals()
        self.assertEqual([base, child, middle, grandchild, used, element], actual)

        unused.action = None
        middle.action = FilterAction.EXCLUDE
        base.action = FilterAction.INCLUDE
        self.container.config.filters.filter.append(
            GeneratorFilter(FilterType.CLASS, FilterAction.INCLUDE, base.name)
        )
        actual = self.handler.filter_all_globals()
        self.assertEqual([base, child, middle, grandchild, used], actual)

        grandchild.action = FilterAction.EXCLUDE
        self.assertEqual([base, child, used], self.handler.filter_all_globals())

        base.action = FilterAction.EXCLUDE
        with self.assertRaises(CodegenError) as cm:
            self.handler.run()

        self.assertEqual("The filters leave no classes to generate", str(cm.exception))

    @mock.patch("xsdata.codegen.handlers.filter_classes.logger.warning")
    def test_run_with_no_global_types(self, mock_warning) -> None:
        classes = [ClassFactory.enumeration(2), ClassFactory.simple_type()]
        self.container.extend(classes)
        self.handler.run()
        self.assertEqual(classes, list(self.container))

        mock_warning.assert_called_once_with(
            "No global types exist, will generate all types.",
        )
