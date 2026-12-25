import sys
from unittest import TestCase

from xsdata.models.xsd import Choice, Element, Sequence


class ChoiceTests(TestCase):
    def test_normalize_max_occurs(self) -> None:
        obj = Choice(min_occurs=3, max_occurs=2)
        self.assertEqual(3, obj.max_occurs)
        self.assertEqual(3, obj.min_occurs)

        obj = Choice(min_occurs=3, max_occurs="unbounded")
        self.assertEqual(sys.maxsize, obj.max_occurs)
        self.assertEqual(3, obj.min_occurs)

    def test_get_restrictions(self) -> None:
        obj = Choice(min_occurs=1, max_occurs=2)
        self.assertEqual({"path": [("c", obj.uid, 1, 2)]}, obj.get_restrictions())

        # The option without any content can always be selected
        obj.sequences.append(Sequence())
        self.assertEqual({"path": [("c", obj.uid, 0, 2)]}, obj.get_restrictions())

        obj.sequences[0].elements.append(Element())
        self.assertEqual({"path": [("c", obj.uid, 1, 2)]}, obj.get_restrictions())
