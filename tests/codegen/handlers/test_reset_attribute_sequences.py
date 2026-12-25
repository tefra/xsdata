from xsdata.codegen.handlers import ResetAttributeSequences
from xsdata.codegen.models import Restrictions
from xsdata.utils.testing import AttrFactory, ClassFactory, FactoryTestCase


class ResetAttributeSequencesTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()

        self.processor = ResetAttributeSequences()

    def test_process(self) -> None:
        target = ClassFactory.create(
            attrs=[
                AttrFactory.element(),
                AttrFactory.element(restrictions=Restrictions(sequence=1)),
                AttrFactory.element(
                    restrictions=Restrictions(
                        sequence=2, places=[(("s", 2, 1, 1), ("e", 0, 1, 1))]
                    ),
                ),
                AttrFactory.element(
                    restrictions=Restrictions(
                        sequence=2, places=[(("s", 2, 1, 1), ("e", 0, 1, 1))]
                    ),
                ),
                AttrFactory.element(
                    restrictions=Restrictions(
                        sequence=3, places=[(("s", 3, 1, 1), ("e", 0, 1, 1))]
                    ),
                ),
                # Effective choices
                AttrFactory.element(
                    restrictions=Restrictions(
                        sequence=3, places=[(("s", 3, 1, 2), ("e", 0, 1, 1))]
                    ),
                ),
                AttrFactory.element(
                    restrictions=Restrictions(
                        sequence=3, places=[(("s", 3, 1, 2), ("e", 0, 1, 1))]
                    ),
                ),
                # Nested Group Sequence
                AttrFactory.element(
                    restrictions=Restrictions(
                        sequence=4,
                        places=[(("g", 3, 1, 2), ("s", 4, 1, 1), ("e", 0, 1, 1))],
                    ),
                ),
                AttrFactory.element(
                    restrictions=Restrictions(
                        sequence=4,
                        places=[(("g", 3, 1, 2), ("s", 4, 1, 1), ("e", 0, 1, 1))],
                    ),
                ),
                # Only one repeatable
                AttrFactory.element(
                    restrictions=Restrictions(
                        sequence=5, places=[(("s", 5, 1, 1), ("e", 0, 1, 1))]
                    ),
                ),
                AttrFactory.element(
                    restrictions=Restrictions(
                        sequence=5, places=[(("s", 5, 1, 2), ("e", 0, 1, 1))]
                    ),
                ),
            ]
        )

        self.processor.process(target)

        actual = [x.restrictions.sequence for x in target.attrs]
        expected = [None, None, None, None, None, 3, 3, 4, 4, None, None]
        self.assertEqual(expected, actual)

    def test_is_repeatable_sequence(self) -> None:
        attr = AttrFactory.create()
        self.assertFalse(self.processor.is_repeatable_sequence(attr))

        attr.restrictions.sequence = 1
        self.assertFalse(self.processor.is_repeatable_sequence(attr))

        attr.restrictions.places = [(("s", 15, 1, 2), ("e", 1, 1, 1))]
        self.assertFalse(self.processor.is_repeatable_sequence(attr))

        attr.restrictions.places = [(("s", 1, 1, 1), ("e", 0, 1, 2))]
        self.assertFalse(self.processor.is_repeatable_sequence(attr))

        attr.restrictions.places.append((("s", 1, 1, 2), ("e", 0, 1, 1)))
        self.assertTrue(self.processor.is_repeatable_sequence(attr))

        attr.restrictions.places = [(("s", 15, 1, 2), ("s", 1, 0, 0), ("e", 0, 1, 1))]
        self.assertTrue(self.processor.is_repeatable_sequence(attr))
