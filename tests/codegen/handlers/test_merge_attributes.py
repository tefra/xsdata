from xsdata.codegen.handlers import MergeAttributes
from xsdata.codegen.models import Restrictions
from xsdata.models.enums import DataType, Tag
from xsdata.utils.testing import (
    AttrFactory,
    AttrTypeFactory,
    ClassFactory,
    FactoryTestCase,
)


class MergeAttributesTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.processor = MergeAttributes

    def test_process_with_enumeration(self) -> None:
        target = ClassFactory.create()
        target.attrs = [
            AttrFactory.enumeration(default=1),
            AttrFactory.enumeration(default=1),
            AttrFactory.enumeration(default=2),
            AttrFactory.enumeration(default=2),
        ]

        self.processor.process(target)
        self.assertEqual([1, 2], [x.default for x in target.attrs])

    def test_process_with_non_enumeration(self) -> None:
        one = AttrFactory.attribute(fixed=True)
        one_clone = one.clone()
        places = [(("e", index, 1, 1),) for index in range(3)]
        two = AttrFactory.element(
            restrictions=Restrictions(places=places[:1]), fixed=True
        )
        two_clone = two.clone()
        two_clone.restrictions.places = places[1:2]
        two_clone_two = two.clone()
        two_clone_two.restrictions.places = places[2:]
        three = AttrFactory.element()
        four = AttrFactory.enumeration()
        four_clone = four.clone()
        five = AttrFactory.element()
        five.types = [AttrTypeFactory.native(DataType.INT)]
        five_clone = five.clone()
        five_clone_two = five.clone()
        five_clone_two.types.append(AttrTypeFactory.native(DataType.FLOAT))

        target = ClassFactory.create(
            attrs=[
                one,
                one_clone,
                two,
                two_clone,
                two_clone_two,
                three,
                four,
                four_clone,
                five,
                five_clone,
                five_clone_two,
            ]
        )

        winners = [one, two, three, four, five]

        self.processor.process(target)
        self.assertEqual(winners, target.attrs)

        self.assertTrue(one.fixed)
        self.assertFalse(two.fixed)
        self.assertEqual(places, two.restrictions.places)
        self.assertEqual(["int", "float"], [x.name for x in five.types])

    def test_process_with_attributes(self) -> None:
        for default, expected in (("a", ("a", True)), ("b", (None, False))):
            with self.subTest(default=default):
                first = AttrFactory.native(
                    DataType.INT, tag=Tag.ATTRIBUTE, default="a", fixed=True
                )
                second = first.clone()
                second.default = default
                second.types = [AttrTypeFactory.native(DataType.DATE)]
                target = ClassFactory.create(attrs=[first, second])

                self.processor.process(target)

                self.assertEqual([first], target.attrs)
                self.assertEqual(["int", "date"], [x.name for x in first.types])
                self.assertEqual(expected, (first.default, first.fixed))

    def test_process_keeps_the_first_sequence_outside_a_choice(self) -> None:
        choice, repeated, own = ("c", 1, 1, 1), ("s", 2, 1, 3), ("e", 3, 1, 1)
        cases = {
            "(a,b)+,a": [(2, (repeated, own)), (1, (own,))],
            "a|(b,a)+": [(None, (choice, own)), (2, (choice, repeated, own))],
            "(a,b)+|a": [(2, (choice, repeated, own)), (None, (choice, own))],
        }
        for shape, elements in cases.items():
            with self.subTest(shape=shape):
                attrs = [
                    AttrFactory.element(
                        name="a",
                        restrictions=Restrictions(sequence=sequence, places=[place]),
                    )
                    for sequence, place in elements
                ]

                self.processor.process(ClassFactory.create(attrs=attrs))

                self.assertEqual(2, attrs[0].restrictions.sequence)

    def test_process_sorts_the_merged_attrs(self) -> None:
        """Every two names are a branch of a choice, only the first has a fix."""
        choice = ("c", 1, 1, 1)
        for names, expected in (
            ("abcb", "acb"),
            ("abbac", "abc"),
            ("abbcca", "abc"),
        ):
            with self.subTest(names=names):
                target = ClassFactory.create(
                    attrs=[
                        AttrFactory.element(
                            name=name,
                            restrictions=Restrictions(
                                places=[
                                    (choice, ("s", 2 + i // 2, 1, 1), ("e", i, 1, 1))
                                ]
                            ),
                        )
                        for i, name in enumerate(names)
                    ]
                )

                self.processor.process(target)
                self.assertEqual(list(expected), [x.name for x in target.attrs])

    def test_process_sorts_the_attrs_with_many_places(self) -> None:
        """Test ((b|c),b), where b is already merged."""
        seq, choice = ("s", 1, 1, 1), ("c", 2, 1, 1)
        places = {
            "b": [(seq, choice, ("e", 0, 1, 1)), (seq, ("e", 2, 1, 1))],
            "c": [(seq, choice, ("e", 1, 1, 1))],
        }
        target = ClassFactory.create(
            attrs=[
                AttrFactory.element(name=name, restrictions=Restrictions(places=value))
                for name, value in places.items()
            ]
        )

        self.processor.process(target)
        self.assertEqual(["c", "b"], [x.name for x in target.attrs])
