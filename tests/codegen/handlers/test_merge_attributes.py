from xsdata.codegen.handlers import MergeAttributes
from xsdata.codegen.models import Restrictions
from xsdata.models.enums import DataType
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
        restrictions = Restrictions(min_occurs=10, max_occurs=15)
        two = AttrFactory.element(restrictions=restrictions, fixed=True)
        two_clone = two.clone()
        two_clone.restrictions.min_occurs = 5
        two_clone.restrictions.max_occurs = 5
        two_clone_two = two.clone()
        two_clone_two.restrictions.min_occurs = 4
        two_clone_two.restrictions.max_occurs = 4
        three = AttrFactory.element()
        four = AttrFactory.enumeration()
        four_clone = four.clone()
        five = AttrFactory.element()
        five.types = [AttrTypeFactory.native(DataType.INT)]
        five_clone = five.clone()
        five_clone_two = five.clone()
        five_clone_two.restrictions.sequence = 1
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
        self.assertIsNone(one.restrictions.min_occurs)
        self.assertIsNone(one.restrictions.max_occurs)
        self.assertFalse(two.fixed)
        self.assertEqual(4, two.restrictions.min_occurs)
        self.assertEqual(24, two.restrictions.max_occurs)
        self.assertIsNone(three.restrictions.min_occurs)
        self.assertIsNone(three.restrictions.max_occurs)
        self.assertIsNone(four.restrictions.min_occurs)
        self.assertIsNone(four.restrictions.max_occurs)
        self.assertEqual(1, five.restrictions.sequence)
        self.assertEqual(0, five.restrictions.min_occurs)
        self.assertEqual(3, five.restrictions.max_occurs)
        self.assertEqual(["int", "float"], [x.name for x in five.types])

    def test_process_elements_in_different_choice_groups(self) -> None:
        """Test that elements in different choice groups use sum, not max.

        Example XSD pattern:
            <xs:sequence>
                <xs:choice>configOption | optionA</xs:choice>
                <xs:choice>configOption | optionB</xs:choice>
            </xs:sequence>
        """
        choice1_id = 12345
        choice2_id = 67890

        attr1 = AttrFactory.element(
            name="configOption",
            index=5,
            restrictions=Restrictions(min_occurs=0, max_occurs=1, choice=choice1_id),
        )
        attr2 = AttrFactory.element(
            name="configOption",
            index=8,
            restrictions=Restrictions(min_occurs=0, max_occurs=1, choice=choice2_id),
        )

        target = ClassFactory.create(attrs=[attr1, attr2])

        self.processor.process(target)

        self.assertEqual(1, len(target.attrs))
        self.assertEqual("configOption", target.attrs[0].name)
        self.assertEqual(0, target.attrs[0].restrictions.min_occurs)
        self.assertEqual(2, target.attrs[0].restrictions.max_occurs)

    def test_process_elements_in_same_choice_different_branches(self) -> None:
        """Test that elements in the same choice but different branches use max.

        Only one branch is selected at runtime, but the occurrences of the next
        choice add up in every branch, e.g. (b{0,2}|(a,b)),(b|c)
        """
        choice, sequence = ("c", 1, 1, 1), ("s", 2, 1, 1)
        attrs = [
            AttrFactory.element(
                name="b",
                index=index,
                restrictions=Restrictions(
                    min_occurs=min_occurs,
                    max_occurs=max_occurs,
                    choice=path[0][1],
                    path=path,
                ),
            )
            for index, (min_occurs, max_occurs, path) in enumerate(
                [
                    (0, 2, [choice]),
                    (1, 1, [choice, sequence]),
                    (1, 1, [("c", 3, 1, 1)]),
                ]
            )
        ]

        target = ClassFactory.create(attrs=attrs[:2])
        self.processor.process(target)

        self.assertEqual(1, len(target.attrs))
        restrictions = target.attrs[0].restrictions
        self.assertEqual((0, 2), (restrictions.min_occurs, restrictions.max_occurs))
        self.assertEqual(
            [(0, 2, [choice]), (1, 1, [choice, sequence])],
            [(x.min_occurs, x.max_occurs, x.path) for x in restrictions.branches],
        )

        target.attrs.append(attrs[2])
        self.processor.process(target)

        self.assertEqual(1, len(target.attrs))
        self.assertEqual(3, restrictions.max_occurs)
        self.assertEqual([3, 2], [x.max_occurs for x in restrictions.branches])
