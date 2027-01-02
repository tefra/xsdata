from itertools import permutations

from xsdata.codegen.container import ClassContainer
from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.handlers import MatchFilters
from xsdata.models.config import (
    FilterAction,
    FilterType,
    GeneratorConfig,
    GeneratorFilter,
)
from xsdata.models.enums import Tag
from xsdata.utils.testing import ClassFactory, FactoryTestCase


class MatchFiltersTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()

        self.classes = [
            ClassFactory.create(qname="{a}Foo", tag=Tag.ELEMENT),
            ClassFactory.create(qname="{a}Foo", tag=Tag.COMPLEX_TYPE),
            ClassFactory.create(qname="{b}Foo", tag=Tag.COMPLEX_TYPE),
            ClassFactory.create(qname="Bar_in", tag=Tag.ELEMENT),
            ClassFactory.create(qname="{b}Code", tag=Tag.SIMPLE_TYPE),
        ]

    def run_filters(self, *filters: GeneratorFilter) -> list[FilterAction | None]:
        config = GeneratorConfig()
        config.filters.filter.extend(filters)
        container = ClassContainer(config=config)
        container.extend([obj.clone(action=None) for obj in self.classes])
        MatchFilters(container).run()
        return [obj.action for obj in container]

    def test_run(self) -> None:
        include = FilterAction.INCLUDE
        cases = {
            (FilterType.CLASS, "Foo"): [include, include, include, None, None],
            (FilterType.CLASS, "{b}Foo"): [None, None, include, None, None],
            (FilterType.NAMESPACE, "b"): [None, None, include, None, include],
            (FilterType.NAMESPACE, ""): [None, None, None, include, None],
        }
        for (filter_type, name), expected in cases.items():
            with self.subTest(type=filter_type, name=name):
                item = GeneratorFilter(type=filter_type, action=include, name=name)
                self.assertEqual(expected, self.run_filters(item))

    def test_run_with_many_actions(self) -> None:
        name = {"type": FilterType.CLASS, "name": "{b}Foo"}
        include = GeneratorFilter(action=FilterAction.INCLUDE, **name)
        exclude = GeneratorFilter(action=FilterAction.EXCLUDE, **name)
        ignore = GeneratorFilter(action=FilterAction.IGNORE, **name)
        for other in (exclude, ignore):
            for filters in permutations((include, other, other)):
                with self.subTest(actions=[x.action for x in filters]):
                    actions = self.run_filters(*filters)
                    self.assertEqual([None, None, other.action, None, None], actions)

        for filters in permutations((exclude, ignore)):
            with self.assertRaises(CodegenError) as cm:
                self.run_filters(*filters)

            self.assertEqual(
                "The filters exclude and ignore the same class", str(cm.exception)
            )
            self.assertEqual({"type": "{b}Foo"}, cm.exception.meta)

    def test_run_with_unknown_name(self) -> None:
        cases = {
            (FilterType.CLASS, "BarIn"): "class in the filters, did you mean Bar_in?",
            (FilterType.CLASS, "Code"): "class in the filters",
            (FilterType.NAMESPACE, "b/"): "namespace in the filters, did you mean b?",
        }
        for (filter_type, name), message in cases.items():
            with self.subTest(name=name), self.assertRaises(CodegenError) as cm:
                item = GeneratorFilter(filter_type, FilterAction.EXCLUDE, name)
                self.run_filters(item)

            self.assertEqual(f"Unknown {message}", str(cm.exception))
            self.assertEqual({"name": name}, cm.exception.meta)
