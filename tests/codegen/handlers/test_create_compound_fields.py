from unittest import mock

from xsdata.codegen.container import ClassContainer
from xsdata.codegen.handlers import (
    CalculateAttributeOccurrences,
    CreateCompoundFields,
    ResetAttributeSequences,
)
from xsdata.codegen.models import Attr, Class, Restrictions
from xsdata.codegen.paths import Place
from xsdata.models.config import GeneratorConfig
from xsdata.models.enums import Tag
from xsdata.utils.namespaces import local_name
from xsdata.utils.testing import (
    AttrFactory,
    AttrTypeFactory,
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

    def create_class(self, *elements: tuple[int | None, list[Place]]) -> Class:
        """Create a class from the choice and the places of its elements."""
        target = ClassFactory.elements(len(elements))
        for attr, (choice, places) in zip(target.attrs, elements, strict=True):
            sequences = (step[1] for step in places[0] if step[0] == "s")
            attr.restrictions = Restrictions(
                choice=choice, sequence=next(sequences, None), places=places
            )

        CalculateAttributeOccurrences().process(target)
        return target

    @mock.patch("xsdata.codegen.handlers.create_compound_fields.logger.warning")
    def test_process_with_config_enabled_false(self, mock_warning) -> None:
        """Test a|b, and (a|b)* twice, which can lose the order."""
        self.processor.config.enabled = False
        classes = [
            self.create_class(*((1, [(step, ("e", i, 1, 1))]) for i in range(2)))
            for step in (("c", 1, 1, 1), ("c", 1, 0, 3), ("c", 1, 0, 3))
        ]
        for target in classes:
            self.processor.process(target)
            self.assertEqual(2, len(target.attrs))

        mock_warning.assert_called_once_with(
            "Some classes can lose the order of their elements, e.g. %s\n"
            "Use --compound-fields to keep it.",
            classes[1].name,
        )

    def test_group_fields(self) -> None:
        choice = ("c", 1, 1, 1)
        target = self.create_class(
            *(
                (1, [(choice, ("e", index, *occurs))])
                for index, occurs in enumerate(((10, 15), (5, 20), (2, 4), (1, 3)))
            )
        )
        expected = AttrFactory.create(
            name="choice",
            tag="Choice",
            index=0,
            types=[],
            choices=[
                AttrFactory.create(tag=attr.tag, name=attr.name, types=attr.types)
                for attr in target.attrs
            ],
        )

        self.processor.group_fields(target, target.attrs.copy())

        self.assertEqual([expected], target.attrs)
        self.assertEqual(
            Restrictions(min_occurs=1, max_occurs=20), target.attrs[0].restrictions
        )

    def test_group_fields_without_places(self) -> None:
        target = ClassFactory.elements(2)
        for attr, max_occurs in zip(target.attrs, (2, 4), strict=True):
            attr.restrictions = Restrictions(
                min_occurs=0, max_occurs=max_occurs, choice=1
            )

        self.processor.group_fields(target, target.attrs.copy())

        self.assertEqual(
            Restrictions(min_occurs=0, max_occurs=4), target.attrs[0].restrictions
        )

    def test_group_fields_with_effective_choices_sums_occurs(self) -> None:
        """Test the attrs of a repeating pattern, a,b{3,4},a?."""
        target = self.create_class(
            (-1, [(("e", 0, 1, 1),), (("e", 2, 0, 1),)]),
            (-1, [(("e", 1, 3, 4),)]),
        )

        self.processor.process(target)

        self.assertEqual(1, len(target.attrs))
        self.assertEqual(
            Restrictions(min_occurs=4, max_occurs=6), target.attrs[0].restrictions
        )

    def test_group_fields_with_attr_in_different_branches(self) -> None:
        """Test an attr that is also part of another branch, a{1,2}|(b,a)."""
        choice, sequence = ("c", 1, 1, 1), ("s", 2, 1, 1)
        target = self.create_class(
            (1, [(choice, ("e", 0, 1, 2)), (choice, sequence, ("e", 2, 1, 1))]),
            (1, [(choice, sequence, ("e", 1, 1, 1))]),
        )

        self.processor.process(target)

        self.assertEqual(
            Restrictions(min_occurs=1, max_occurs=2), target.attrs[0].restrictions
        )

    def test_group_fields_with_nillable_class(self) -> None:
        choice = ("c", 1, 1, 1)
        for accepts_nil in (True, False):
            target = self.create_class(
                *((1, [(choice, ("e", index, 1, 1))]) for index in range(2))
            )
            target.accepts_nil = accepts_nil

            self.processor.process(target)

            self.assertEqual(accepts_nil, target.attrs[0].accepts_none)

    def test_restrict_parent_fields(self) -> None:
        """Test restrictions of a|b, with all, some and none of the options."""
        base = ClassFactory.create(
            attrs=[
                AttrFactory.create(
                    name="a_Or_b",
                    tag=Tag.CHOICE,
                    choices=[
                        AttrFactory.element(name="a"),
                        AttrFactory.element(name="b"),
                    ],
                    restrictions=Restrictions(min_occurs=1, max_occurs=1),
                )
            ]
        )
        extension = ExtensionFactory.reference(base.qname, tag=Tag.RESTRICTION)
        replaced = ClassFactory.create(
            attrs=[AttrFactory.element(name="b"), AttrFactory.element(name="a")],
            extensions=[extension],
        )
        partial = ClassFactory.create(
            attrs=[AttrFactory.element(name="b")], extensions=[extension.clone()]
        )
        prohibited = ClassFactory.create(
            attrs=[
                AttrFactory.element(name=name, restrictions=Restrictions(max_occurs=0))
                for name in "ab"
            ],
            extensions=[extension.clone()],
        )
        nested = ClassFactory.create(
            extensions=[
                ExtensionFactory.reference(prohibited.qname, tag=Tag.RESTRICTION)
            ]
        )
        unchanged = ClassFactory.create(extensions=[extension.clone()])
        self.container.extend([base, replaced, partial, prohibited, nested, unchanged])

        self.processor.process(unchanged)
        self.processor.process(replaced)
        self.processor.process(partial)

        self.assertEqual([], unchanged.attrs)
        self.assertEqual(["a_Or_b", "b", "a"], [x.name for x in replaced.attrs])
        self.assertTrue(replaced.attrs[0].is_prohibited)
        self.assertEqual(["a_Or_b", "b"], [x.name for x in partial.attrs])
        self.assertEqual(["a"], [x.name for x in partial.attrs[0].choices])
        self.assertFalse(partial.attrs[0].is_prohibited)
        self.assertEqual(["a", "b"], [x.name for x in base.attrs[0].choices])
        self.assertFalse(base.attrs[0].is_prohibited)

        base.attrs[0].restrictions.min_occurs = 0
        base.attrs[0].restrictions.max_occurs = 2
        self.processor.process(prohibited)
        self.processor.process(nested)

        self.assertEqual(["a_Or_b"], [x.name for x in prohibited.attrs])
        self.assertTrue(prohibited.attrs[0].is_prohibited)
        self.assertEqual([], nested.attrs)

    def test_remove_leftover_fields(self) -> None:
        """Test a restriction of ((a|b),c) that only allows b."""
        base = ClassFactory.create(
            attrs=[
                AttrFactory.create(
                    name="a_Or_b",
                    tag=Tag.CHOICE,
                    choices=[
                        AttrFactory.element(name="a"),
                        AttrFactory.element(name="b"),
                    ],
                ),
                AttrFactory.element(name="c"),
            ]
        )
        target = ClassFactory.create(
            attrs=[
                AttrFactory.element(name=name, restrictions=Restrictions(max_occurs=0))
                for name in "ac"
            ],
            extensions=[ExtensionFactory.reference(base.qname, tag=Tag.RESTRICTION)],
        )
        self.container.extend([base, target])

        self.processor.process(target)

        self.assertEqual(["a_Or_b", "c"], [x.name for x in target.attrs])
        self.assertEqual(["b"], [x.name for x in target.attrs[0].choices])

    def test_restrict_parent_fields_with_lists(self) -> None:
        """Test a restriction of (a|b){0,2} that only allows b."""
        cases = (
            (False, False, []),
            (True, False, ["a_Or_b"]),
            (False, True, ["a_Or_b"]),
        )
        for frozen, generic, expected in cases:
            with self.subTest(frozen=frozen, generic=generic):
                self.config.output.format.frozen = frozen
                self.config.output.generic_collections = generic
                target = self.create_restriction(
                    AttrFactory.element(name="b"), max_occurs=2
                )

                self.processor.process(target)

                self.assertEqual(expected, [x.name for x in target.attrs])

    def test_restrict_parent_fields_with_inner_classes(self) -> None:
        """Test a restriction of a|b that only allows b, an inner class."""
        cases = (({"forward": True}, []), ({"circular": True}, ["a_Or_b"]))
        for flags, expected in cases:
            with self.subTest(**flags):
                tp = AttrTypeFactory.create(qname="b", **flags)
                target = self.create_restriction(
                    AttrFactory.element(name="b", types=[tp]), max_occurs=1
                )

                self.processor.process(target)

                self.assertEqual(expected, [x.name for x in target.attrs])

    def test_restrict_parent_fields_with_inherited_options(self) -> None:
        """Test restrictions of (a|b,c) that have the same c."""
        a, b, c = (AttrFactory.element(name=name) for name in "abc")
        prohibited = AttrFactory.element(
            name="b", restrictions=Restrictions(max_occurs=0)
        )
        choice = ("c", 1, 1, 1)
        x, y, z = ("e", 1, 1, 1), ("e", 2, 1, 1), ("e", 3, 1, 1)
        either = {a.key: [(choice, x)], b.key: [(choice, y)], c.key: [(z,)]}
        cases = (
            ("(a|b)? to a", 0, [prohibited], {a.key: [(x,)], c.key: [(z,)]}, 1),
            ("(a|b)? to a|b", 0, [], either, 1),
            ("a|b to a|b, with its own b", 1, [b], either, 0),
        )
        for name, parent_min, attrs, content, expected in cases:
            with self.subTest(name):
                compound = AttrFactory.create(
                    name="a_Or_b",
                    tag=Tag.CHOICE,
                    choices=[a, b],
                    restrictions=Restrictions(min_occurs=parent_min, max_occurs=1),
                )
                base = ClassFactory.create(attrs=[compound])
                target = ClassFactory.create(
                    attrs=attrs,
                    content=content,
                    accepts_nil=True,
                    extensions=[
                        ExtensionFactory.reference(base.qname, tag=Tag.RESTRICTION)
                    ],
                )
                self.container.extend([base, target])

                self.processor.process(target)

                result = target.attrs[0]
                self.assertEqual("a_Or_b", result.name)
                self.assertEqual([a] if attrs else [a, b], result.choices)
                self.assertEqual(expected, result.restrictions.min_occurs)
                self.assertEqual(bool(expected), result.accepts_none)

    def test_restrict_parent_fields_with_narrower_types(self) -> None:
        """Test restrictions of (a|b){0,2} with a narrower type for b."""
        a = AttrFactory.element(name="a")
        prohibited = AttrFactory.element(
            name="a", restrictions=Restrictions(max_occurs=0)
        )
        wide = AttrFactory.reference("wide", name="b")
        cases = (
            ("a|b", "narrow", True, [], 0, {"a_Or_b": ["string", "narrow"]}),
            ("b?", "narrow", True, [prohibited], 0, {"a_Or_b": ["narrow"]}),
            ("b", "narrow", True, [prohibited], 1, {"a_Or_b": [], "b": []}),
            ("a|b in a list", "narrow", False, [], 0, {"b": []}),
            ("a|b, same type", "wide", True, [], 0, {"a_Or_b": ["string"], "b": []}),
        )
        for name, qname, frozen, attrs, min_occurs, expected in cases:
            with self.subTest(name):
                self.config.output.format.frozen = frozen
                compound = AttrFactory.create(
                    name="a_Or_b",
                    tag=Tag.CHOICE,
                    choices=[a.clone(), wide.clone()],
                    restrictions=Restrictions(min_occurs=0, max_occurs=2),
                )
                base = ClassFactory.create(attrs=[compound])
                own = AttrFactory.reference(qname, name="b")
                own.restrictions.min_occurs = min_occurs
                target = ClassFactory.create(
                    attrs=[own, *(attr.clone() for attr in attrs)],
                    extensions=[
                        ExtensionFactory.reference(base.qname, tag=Tag.RESTRICTION)
                    ],
                )
                self.container.extend(
                    [
                        base,
                        target,
                        ClassFactory.create(qname="wide"),
                        ClassFactory.create(
                            qname="narrow",
                            extensions=[ExtensionFactory.reference("wide")],
                        ),
                    ]
                )

                self.processor.process(target)

                result = {
                    attr.name: [local_name(x.types[0].qname) for x in attr.choices]
                    for attr in target.attrs
                }
                self.assertEqual(expected, result)
                self.assertEqual("wide", compound.choices[1].types[0].qname)

    def test_restrict_parent_fields_with_narrower_inner_types(self) -> None:
        """Test a restriction of (a|b,c) with a narrower type for b, an inner class."""
        inner = ClassFactory.create(
            qname="b", extensions=[ExtensionFactory.reference("wide")]
        )
        compound = AttrFactory.create(
            name="a_Or_b",
            tag=Tag.CHOICE,
            choices=[
                AttrFactory.element(name="a"),
                AttrFactory.reference("b", name="b", forward=True),
            ],
            restrictions=Restrictions(min_occurs=0, max_occurs=2),
        )
        base = ClassFactory.create(
            attrs=[compound, AttrFactory.element(name="c")], inner=[inner]
        )
        narrow = AttrFactory.reference("narrow", name="b")
        narrow.restrictions.min_occurs = 0
        target = ClassFactory.create(
            attrs=[narrow],
            extensions=[ExtensionFactory.reference(base.qname, tag=Tag.RESTRICTION)],
        )
        wide = ClassFactory.create(qname="wide")
        subclass = ClassFactory.create(
            qname="narrow", extensions=[ExtensionFactory.reference("wide")]
        )
        self.config.output.format.frozen = True
        self.container.extend([base, target, wide, subclass])

        self.processor.process(target)

        self.assertEqual([], target.attrs)

    def create_restriction(self, option: Attr, max_occurs: int) -> Class:
        """Create a restriction of a parent with a|option that prohibits a."""
        base = ClassFactory.create(
            attrs=[
                AttrFactory.create(
                    name="a_Or_b",
                    tag=Tag.CHOICE,
                    choices=[AttrFactory.element(name="a"), option],
                    restrictions=Restrictions(min_occurs=0, max_occurs=max_occurs),
                )
            ]
        )
        prohibited = Restrictions(max_occurs=0)
        target = ClassFactory.create(
            attrs=[AttrFactory.element(name="a", restrictions=prohibited)],
            extensions=[ExtensionFactory.reference(base.qname, tag=Tag.RESTRICTION)],
        )
        self.container.extend([base, target])
        return target

    def test_group_fields_in_repeating_sequence(self) -> None:
        sequence = ("s", 1, 1, 2)
        first, second = ("c", 2, 1, 1), ("c", 3, 1, 1)
        target = self.create_class(
            (None, [(sequence, ("e", 0, 1, 1))]),
            (2, [(sequence, first, ("e", 1, 1, 1))]),
            (2, [(sequence, first, ("e", 2, 1, 1))]),
            (3, [(sequence, second, ("e", 3, 1, 1))]),
            (3, [(sequence, second, ("e", 4, 1, 1))]),
        )

        self.processor.process(target)

        self.assertEqual([1, 1, 1], [x.restrictions.sequence for x in target.attrs])

    def test_is_unordered(self) -> None:
        """Test (a,b)|(b,a), and a,a that can't be out of order."""
        choice, first, second = ("c", 1, 1, 1), ("s", 2, 1, 1), ("s", 3, 1, 1)
        a = [(choice, first, ("e", 0, 1, 1)), (choice, second, ("e", 3, 1, 1))]
        b = [(choice, first, ("e", 1, 1, 1)), (choice, second, ("e", 2, 1, 1))]
        twice = [(first, ("e", 0, 1, 1)), (first, ("e", 1, 1, 1))]

        self.assertTrue(self.processor.is_unordered(self.create_class((1, a), (1, b))))
        self.assertFalse(self.processor.is_unordered(self.create_class((None, twice))))

    def test_connect_choices(self) -> None:
        """Test an element that is also outside the choice, (d,a,(a|b|c)*)."""
        sequence, choice = ("s", 1, 1, 1), ("c", 2, 0, 3)
        places = [(sequence, ("e", 1, 1, 1)), (sequence, choice, ("e", 2, 1, 1))]
        for effective_choice in (-1, None):
            with self.subTest(choice=effective_choice):
                target = self.create_class(
                    (None, [(sequence, ("e", 0, 1, 1))]),
                    (effective_choice, places),
                    (2, [(sequence, choice, ("e", 3, 1, 1))]),
                    (2, [(sequence, choice, ("e", 4, 1, 1))]),
                )

                first = target.attrs[0]
                ResetAttributeSequences().process(target)
                self.processor.process(target)

                self.assertEqual(2, len(target.attrs))
                self.assertIs(first, target.attrs[0])
                self.assertEqual(3, len(target.attrs[1].choices))
                self.assertEqual(
                    Restrictions(min_occurs=1, max_occurs=4),
                    target.attrs[1].restrictions,
                )

    def test_group_sequences_with_repeated_elements(self) -> None:
        """Test a repetition with many values per field, (a{2},b){1,3}."""
        sequence = ("s", 1, 1, 3)
        target = self.create_class(
            (None, [(sequence, ("e", 0, 2, 2))]),
            (None, [(sequence, ("e", 1, 1, 1))]),
            (None, [(("e", 2, 1, 1),)]),
        )

        last = target.attrs[2]
        self.processor.process(target)

        self.assertEqual(2, len(target.attrs))
        self.assertEqual(2, len(target.attrs[0].choices))
        self.assertEqual(
            Restrictions(min_occurs=3, max_occurs=9), target.attrs[0].restrictions
        )
        self.assertIs(last, target.attrs[1])

    def test_group_sequences_with_optional_elements(self) -> None:
        """Test repetitions that can skip some or all of their fields."""
        sequence, pair = ("s", 1, 0, 3), ("s", 2, 0, 1)
        cases = {
            "(a?,b?){0,3}": ([sequence], (0, 0), 1),
            "((a,b?)?){0,3}": ([sequence, pair], (1, 0), 1),
            "(a,b?){0,3}": ([sequence], (1, 0), 1),
            "(a,b){0,3}": ([sequence], (1, 1), 2),
            "((a,b)?){0,3}": ([sequence, pair], (1, 1), 2),
            "(a?,b?)": ([("s", 1, 1, 1)], (0, 0), 2),
        }

        for shape, (path, elements, expected) in cases.items():
            with self.subTest(shape=shape):
                target = self.create_class(
                    *(
                        (None, [(*path, ("e", index, min_occurs, 1))])
                        for index, min_occurs in enumerate(elements)
                    )
                )

                self.processor.process(target)
                self.assertEqual(expected, len(target.attrs))

    def test_group_sequences_with_choice(self) -> None:
        """Test choices with one or more values, (a,(b|c)){1,2}, (a,(b|(c,b))){1,2}."""
        sequence, choice, branch = ("s", 1, 1, 2), ("c", 2, 1, 1), ("s", 3, 1, 1)
        a = (None, [(sequence, ("e", 0, 1, 1))])
        b = (sequence, choice, ("e", 1, 1, 1))
        c = (2, [(sequence, choice, branch, ("e", 2, 1, 1))])

        target = self.create_class(a, (2, [b]), c)
        self.processor.process(target)
        self.assertEqual(2, len(target.attrs))

        nested = (sequence, choice, branch, ("e", 3, 1, 1))
        target = self.create_class(a, (2, [b, nested]), c)
        self.processor.process(target)
        self.assertEqual(1, len(target.attrs))
        self.assertEqual(
            Restrictions(min_occurs=2, max_occurs=6), target.attrs[0].restrictions
        )

    def test_group_sequences_ignores_wider_choices(self) -> None:
        """Test a sequence inside a choice, c|(a{2},b){1,2}."""
        choice, sequence = ("c", 1, 1, 1), ("s", 2, 1, 2)
        target = self.create_class(
            (1, [(choice, sequence, ("e", 0, 2, 2))]),
            (1, [(choice, sequence, ("e", 1, 1, 1))]),
            (1, [(choice, ("e", 2, 1, 1))]),
        )

        self.processor.process(target)

        self.assertEqual(1, len(target.attrs))
        self.assertEqual(3, len(target.attrs[0].choices))

    def test_group_fields_resets_sequence(self) -> None:
        # The choice is the only content of the sequence or an effective choice
        for choices in ((2, 2, 2), (None, -1, -1)):
            target = self.create_class(
                *(
                    (choice, [(("s", 1, 1, 2), ("e", index, 1, 1))])
                    for index, choice in enumerate(choices)
                )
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
