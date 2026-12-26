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
        self.assertFalse(two.fixed)
        self.assertEqual(places, two.restrictions.places)
        self.assertEqual(1, five.restrictions.sequence)
        self.assertEqual(["int", "float"], [x.name for x in five.types])
