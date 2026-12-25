from unittest import mock

from xsdata.codegen.container import ClassContainer
from xsdata.codegen.handlers import CreateCompoundFields
from xsdata.codegen.models import Restrictions
from xsdata.models.config import GeneratorConfig
from xsdata.models.enums import Tag
from xsdata.utils.testing import (
    AttrFactory,
    ClassFactory,
    ExtensionFactory,
    FactoryTestCase,
)


class CreateCompoundFieldsTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()

        self.config = GeneratorConfig()
        self.config.output.compound_fields.enabled = True
        self.container = ClassContainer(config=self.config)
        self.processor = CreateCompoundFields(container=self.container)

    @mock.patch.object(CreateCompoundFields, "group_fields")
    def test_process(self, mock_group_fields) -> None:
        target = ClassFactory.elements(8)
        # First group repeating
        target.attrs[0].restrictions.choice = "1"
        target.attrs[1].restrictions.choice = "1"
        target.attrs[1].restrictions.max_occurs = 1
        # Second group repeating
        target.attrs[2].restrictions.choice = "2"
        target.attrs[3].restrictions.choice = "2"
        target.attrs[3].restrictions.max_occurs = 2
        # Third group optional
        target.attrs[4].restrictions.choice = "3"
        target.attrs[5].restrictions.choice = "3"

        self.processor.process(target)
        mock_group_fields.assert_has_calls(
            [
                mock.call(target, target.attrs[0:2]),
                mock.call(target, target.attrs[2:4]),
            ]
        )

    def test_process_with_config_enabled_false_calculate_min_occurs(self) -> None:
        self.processor.config.enabled = False
        target = ClassFactory.elements(5)
        target.attrs[0].restrictions.choice = 1
        target.attrs[1].restrictions.choice = 1
        target.attrs[2].restrictions.choice = 2
        target.attrs[3].restrictions.choice = 2

        for attr in target.attrs:
            attr.restrictions.min_occurs = 2
            attr.restrictions.max_occurs = 3

        target.attrs[0].restrictions.path = [("g", 0, 1, 1), ("c", 1, 2, 1)]
        target.attrs[1].restrictions.path = [("g", 0, 1, 1), ("c", 1, 2, 1)]
        target.attrs[2].restrictions.path = [("g", 0, 1, 1), ("c", 2, 1, 1)]
        target.attrs[3].restrictions.path = [("g", 0, 1, 1), ("c", 2, 1, 1)]
        self.processor.process(target)

        actual = [
            (attr.restrictions.min_occurs, attr.restrictions.max_occurs)
            for attr in target.attrs
        ]
        expected = [(2, 3), (2, 3), (0, 3), (0, 3), (2, 3)]
        self.assertEqual(expected, actual)

    def test_group_fields(self) -> None:
        target = ClassFactory.create(attrs=AttrFactory.list(4))
        target.attrs[0].restrictions.choice = 1
        target.attrs[1].restrictions.choice = 1
        target.attrs[0].restrictions.min_occurs = 10
        target.attrs[0].restrictions.max_occurs = 15
        target.attrs[1].restrictions.min_occurs = 5
        target.attrs[1].restrictions.max_occurs = 20
        target.attrs[2].restrictions.min_occurs = 2
        target.attrs[2].restrictions.max_occurs = 4
        target.attrs[3].restrictions.min_occurs = 1
        target.attrs[3].restrictions.max_occurs = 3

        target.attrs[0].restrictions.path = [("g", 0, 1, 1), ("c", 1, 1, 1)]
        target.attrs[1].restrictions.path = [("g", 0, 1, 1), ("c", 1, 1, 1)]
        target.attrs[2].restrictions.path = [("g", 0, 1, 1), ("c", 1, 1, 1)]
        target.attrs[3].restrictions.path = [("g", 0, 1, 1), ("c", 1, 1, 1)]

        expected = AttrFactory.create(
            name="choice",
            tag="Choice",
            index=0,
            types=[],
            choices=[
                AttrFactory.create(
                    tag=target.attrs[0].tag,
                    name="attr_B",
                    types=target.attrs[0].types,
                ),
                AttrFactory.create(
                    tag=target.attrs[1].tag,
                    name="attr_C",
                    types=target.attrs[1].types,
                ),
                AttrFactory.create(
                    tag=target.attrs[2].tag,
                    name="attr_D",
                    types=target.attrs[2].types,
                ),
                AttrFactory.create(
                    tag=target.attrs[3].tag,
                    name="attr_E",
                    types=target.attrs[3].types,
                ),
            ],
        )
        expected_res = Restrictions(min_occurs=0, max_occurs=20)

        self.processor.group_fields(target, target.attrs.copy())
        self.assertEqual(1, len(target.attrs))
        self.assertEqual(expected, target.attrs[0])
        self.assertEqual(expected_res, target.attrs[0].restrictions)

    def test_group_fields_with_effective_choices_sums_occurs(self) -> None:
        target = ClassFactory.create(attrs=AttrFactory.list(2))
        target.attrs[0].restrictions.choice = -1
        target.attrs[1].restrictions.choice = -1
        target.attrs[0].restrictions.min_occurs = 1
        target.attrs[0].restrictions.max_occurs = 2
        target.attrs[1].restrictions.min_occurs = 3
        target.attrs[1].restrictions.max_occurs = 4

        expected_res = Restrictions(min_occurs=4, max_occurs=6)

        self.processor.group_fields(target, target.attrs.copy())
        self.assertEqual(1, len(target.attrs))
        self.assertEqual(expected_res, target.attrs[0].restrictions)

    def test_group_fields_with_attr_in_different_branches(self) -> None:
        """Test an attr that is also part of another branch, a{1,2}|(b,a)."""
        target = ClassFactory.elements(2)
        choice, sequence = ("c", 1, 1, 1), ("s", 2, 1, 1)
        for attr, path in zip(
            target.attrs, ([choice], [choice, sequence]), strict=True
        ):
            attr.restrictions = Restrictions(
                min_occurs=1, max_occurs=1, choice=1, path=path
            )
        target.attrs[0].restrictions.max_occurs = 2
        target.attrs[0].restrictions.branches = [
            Restrictions(min_occurs=1, max_occurs=2, path=[choice]),
            Restrictions(min_occurs=1, max_occurs=1, path=[choice, sequence]),
        ]

        self.processor.process(target)

        self.assertEqual(0, target.attrs[0].restrictions.min_occurs)
        self.assertEqual(2, target.attrs[0].restrictions.max_occurs)

    def test_group_fields_in_repeating_sequence(self) -> None:
        target = ClassFactory.elements(5)
        for attr, choice in zip(target.attrs, (None, 2, 2, 3, 3), strict=True):
            attr.restrictions = Restrictions(
                min_occurs=1,
                max_occurs=2,
                sequence=1,
                choice=choice,
                path=[("s", 1, 1, 2), *([("c", choice, 1, 1)] if choice else [])],
            )

        self.processor.process(target)

        self.assertEqual([1, 1, 1], [x.restrictions.sequence for x in target.attrs])

    def test_group_sequences_with_repeated_elements(self) -> None:
        """Test a repetition with many values per field, (a{2},b){1,3}."""
        target = ClassFactory.elements(3)
        for attr, max_occurs in zip(target.attrs, (6, 3, 1), strict=True):
            attr.restrictions = Restrictions(min_occurs=1, max_occurs=max_occurs)
        for attr in target.attrs[:2]:
            attr.restrictions.sequence = 1
            attr.restrictions.path = [("s", 1, 1, 3)]

        last = target.attrs[2]
        self.processor.process(target)

        self.assertEqual(2, len(target.attrs))
        self.assertEqual(2, len(target.attrs[0].choices))
        self.assertEqual(
            Restrictions(min_occurs=2, max_occurs=9), target.attrs[0].restrictions
        )
        self.assertIs(last, target.attrs[1])

    def test_group_sequences_with_optional_elements(self) -> None:
        """Test repetitions that can skip some or all of their fields."""
        sequence, pair = ("s", 1, 0, 3), ("s", 2, 0, 1)
        optional, required = (0, [sequence]), (1, [sequence])
        cases = {
            "(a?,b?){0,3}": ([optional, optional], 1),
            "((a,b?)?){0,3}": ([(1, [sequence, pair]), (0, [sequence, pair])], 1),
            "(a,b){0,3}": ([required, required], 2),
            "(a,b?){0,3}": ([required, optional], 2),
            "((a,b)?){0,3}": ([(1, [sequence, pair]), (1, [sequence, pair])], 2),
            "(a?,b?)": ([(0, [("s", 1, 1, 1)]), (0, [("s", 1, 1, 1)])], 2),
        }

        for shape, (elements, expected) in cases.items():
            with self.subTest(shape=shape):
                target = ClassFactory.elements(2)
                for attr, (own, path) in zip(target.attrs, elements, strict=True):
                    attr.restrictions = Restrictions(
                        min_occurs=0,
                        max_occurs=path[0][3],
                        sequence=1,
                        path=path,
                        own_min_occurs=own,
                    )

                self.processor.process(target)
                self.assertEqual(expected, len(target.attrs))

    def test_group_sequences_with_choice(self) -> None:
        """Test a choice with many values per repetition, (a,(b|(c,b))){1,2}."""
        sequence, choice, branch = ("s", 1, 1, 2), ("c", 2, 1, 1), ("s", 3, 1, 1)
        target = ClassFactory.elements(3)
        for attr, path in zip(
            target.attrs,
            ([sequence], [sequence, choice], [sequence, choice, branch]),
            strict=True,
        ):
            attr.restrictions = Restrictions(
                min_occurs=1, max_occurs=2, sequence=1, path=path
            )
        for attr in target.attrs[1:]:
            attr.restrictions.choice = 2

        without_branches = target.clone()
        target.attrs[1].restrictions.branches = [
            Restrictions(min_occurs=1, max_occurs=2, path=path)
            for path in ([sequence, choice], [sequence, choice, branch])
        ]

        self.processor.process(target)
        self.assertEqual(1, len(target.attrs))
        self.assertEqual(6, target.attrs[0].restrictions.max_occurs)

        self.processor.process(without_branches)
        self.assertEqual(2, len(without_branches.attrs))

    def test_group_sequences_ignores_wider_choices(self) -> None:
        """Test a sequence inside a choice, c|(a{2},b){1,2}."""
        choice, sequence = ("c", 1, 1, 1), ("s", 2, 1, 2)
        target = ClassFactory.elements(3)
        for attr, max_occurs in zip(target.attrs, (4, 2, 1), strict=True):
            attr.restrictions = Restrictions(
                min_occurs=1, max_occurs=max_occurs, choice=1, path=[choice]
            )
        for attr in target.attrs[:2]:
            attr.restrictions.sequence = 2
            attr.restrictions.path = [choice, sequence]

        self.processor.process(target)

        self.assertEqual(1, len(target.attrs))
        self.assertEqual(3, len(target.attrs[0].choices))

    def test_group_fields_resets_sequence(self) -> None:
        # The choice is the only content of the sequence or an effective choice
        for choices in ((2, 2, 2), (None, -1, -1)):
            target = ClassFactory.elements(3)
            for attr, choice in zip(target.attrs, choices, strict=True):
                attr.restrictions = Restrictions(
                    min_occurs=1, max_occurs=2, sequence=1, choice=choice
                )

            self.processor.process(target)

            self.assertIsNone(target.attrs[-1].restrictions.sequence)

    def test_choose_name(self) -> None:
        target = ClassFactory.create()

        actual = self.processor.choose_name(target, ["a", "b", "c"], [])
        self.assertEqual("a_Or_b_Or_c", actual)

        actual = self.processor.choose_name(target, ["a", "b", "c", "d"], [])
        self.assertEqual("choice", actual)

        target.attrs.append(AttrFactory.create(name="choice"))
        actual = self.processor.choose_name(target, ["a", "b", "c", "d"], [])
        self.assertEqual("choice_1", actual)

        actual = self.processor.choose_name(target, ["a", "b", "c", "d"], [])
        self.assertEqual("choice_1", actual)

        self.processor.config.default_name = "ThisOrThat"
        actual = self.processor.choose_name(target, ["a", "b", "c", "d"], [])
        self.assertEqual("ThisOrThat", actual)

        self.processor.config.force_default_name = True
        actual = self.processor.choose_name(target, ["a", "b", "c"], [])
        self.assertEqual("ThisOrThat", actual)

        self.processor.config.force_default_name = False
        self.processor.config.use_substitution_groups = True
        actual = self.processor.choose_name(target, ["a", "b", "c"], ["d", "e", "f"])
        self.assertEqual("d_Or_e_Or_f", actual)

        actual = self.processor.choose_name(target, ["a", "b", "c"], ["d", "f"])
        self.assertEqual("a_Or_b_Or_c", actual)

    def test_build_reserved_names(self) -> None:
        base = ClassFactory.create(
            attrs=[
                AttrFactory.create("standalone"),
                AttrFactory.create(
                    name="first",
                    tag=Tag.CHOICE,
                    choices=[
                        AttrFactory.create(name="a"),
                        AttrFactory.create(name="b"),
                        AttrFactory.create(name="c"),
                    ],
                ),
                AttrFactory.create(
                    name="second",
                    tag=Tag.CHOICE,
                    choices=[
                        AttrFactory.create(name="b"),
                        AttrFactory.create(name="c"),
                    ],
                ),
            ]
        )

        target = ClassFactory.create()
        target.extensions.append(ExtensionFactory.reference(qname=base.qname))
        self.processor.container.extend([base, target])

        actual = self.processor.build_reserved_names(target, names=["b", "c"])
        expected = {"standalone", "first"}

        self.assertEqual(expected, actual)

    def test_build_attr_choice(self) -> None:
        attr = AttrFactory.create(
            name="a", namespace="xsdata", default="123", help="help", fixed=True
        )
        attr.local_name = "aaa"
        attr.restrictions = Restrictions(
            min_occurs=1,
            max_occurs=1,
            min_exclusive="1.1",
            min_inclusive="1",
            min_length=1,
            max_exclusive="1",
            max_inclusive="1.1",
            max_length=10,
            total_digits=333,
            fraction_digits=2,
            length=5,
            white_space="collapse",
            pattern=r"[A-Z]",
            explicit_timezone="+1",
            nillable=True,
            choice="abc",
            sequence=1,
        )
        expected_res = attr.restrictions.clone(min_occurs=0, sequence=None)

        actual = self.processor.build_attr_choice(attr)

        self.assertEqual(attr.name, actual.name)
        self.assertEqual(attr.local_name, actual.local_name)
        self.assertEqual(attr.namespace, actual.namespace)
        self.assertEqual(attr.default, actual.default)
        self.assertEqual(attr.tag, actual.tag)
        self.assertEqual(attr.types, actual.types)
        self.assertEqual(expected_res, actual.restrictions)
        self.assertEqual(attr.help, actual.help)
        self.assertFalse(actual.fixed)

    def test_sum_counters(self) -> None:
        counters = {
            ("g", 184, 1, 1): {
                "min": [],
                "max": [],
                ("s", 183, 1, 1): {
                    "min": [],
                    "max": [],
                    ("g", 185, 1, 1): {
                        "min": [],
                        "max": [],
                        ("s", 188, 1, 1): {
                            "min": [],
                            "max": [],
                            ("c", 192, 1, 1): {
                                "min": [0],
                                "max": [1],
                                ("s", 193, 1, 1): {
                                    "min": [0, 0],
                                    "max": [1, 1],
                                    ("c", 200, 1, 1): {"min": [0, 0], "max": [1, 1]},
                                },
                            },
                        },
                    },
                },
            }
        }

        result = self.processor.sum_counters(counters)
        self.assertEqual((0, 3), (sum(result[0]), sum(result[1])))

    def test_update_counters(self) -> None:
        attr = AttrFactory.create()
        attr.restrictions.min_occurs = 2
        attr.restrictions.max_occurs = 3
        attr.restrictions.path = [("c", 0, 1, 1)]

        counters = {}
        self.processor.update_counters(attr, counters)

        expected = {("c", 0, 1, 1): {"max": [3], "min": [0]}}
        self.assertEqual(expected, counters)

        attr.restrictions.min_occurs = 2
        attr.restrictions.path = [("c", 0, 2, 1)]

        counters = {}
        self.processor.update_counters(attr, counters)
        expected = {("c", 0, 2, 1): {"max": [3], "min": [2]}}
        self.assertEqual(expected, counters)
