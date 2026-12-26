from xsdata.codegen.handlers import CalculateAttributeOccurrences
from xsdata.utils.testing import AttrFactory, ClassFactory, FactoryTestCase


class CalculateAttributeOccurrencesTests(FactoryTestCase):
    def test_process(self) -> None:
        """Test the content (a|(b,a){2,2}), with an attr without any places."""
        choice, sequence = ("c", 1, 1, 1), ("s", 2, 2, 2)
        target = ClassFactory.create(
            attrs=[*AttrFactory.list(2), AttrFactory.attribute()]
        )
        first, second, last = (attr.restrictions for attr in target.attrs)
        first.places = [
            (choice, ("e", 0, 1, 1)),
            (choice, sequence, ("e", 2, 1, 1)),
        ]
        second.places = [(choice, sequence, ("e", 1, 1, 1))]

        CalculateAttributeOccurrences().process(target)

        self.assertEqual(
            {
                target.attrs[0].key: first.places,
                target.attrs[1].key: second.places,
            },
            target.content,
        )
        self.assertEqual((1, 2), (first.min_occurs, first.max_occurs))
        self.assertEqual((0, 2), (second.min_occurs, second.max_occurs))
        self.assertIsNone(last.min_occurs)
