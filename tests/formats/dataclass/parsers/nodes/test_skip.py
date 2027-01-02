from unittest import TestCase

from xsdata.formats.dataclass.parsers.nodes import SkipNode


class SkipNodeTests(TestCase):
    def test_child(self) -> None:
        node = SkipNode()
        actual = node.child("foo", {}, {}, 1)

        self.assertIs(node, actual)

    def test_bind(self) -> None:
        node = SkipNode()
        self.assertEqual(False, node.bind("foo", None, None, []))

    def test_bind_with_mixed_content(self) -> None:
        objects = []
        node = SkipNode(mixed=True)
        node.child("foo", {}, {}, 1).bind("foo", "a", "b", objects)
        self.assertEqual([], objects)

        node.bind("foo", "a", None, objects)
        self.assertEqual([], objects)

        node.bind("foo", "a", " c ", objects)
        self.assertEqual([(None, " c ")], objects)
