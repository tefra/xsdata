import sys
from unittest import TestCase

from xsdata.models.enums import Mode
from xsdata.models.xsd import OpenContent


class OpenContentTests(TestCase):
    def test_get_restrictions(self) -> None:
        for mode, name in ((Mode.INTERLEAVE, "o"), (Mode.SUFFIX, "g")):
            with self.subTest(mode=mode):
                obj = OpenContent(mode=mode)
                self.assertEqual(
                    {"path": [(name, obj.uid, 0, sys.maxsize)]},
                    obj.get_restrictions(),
                )
