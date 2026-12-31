from unittest import TestCase

from xsdata.codegen import paths


class PathsTests(TestCase):
    def test_repetitions(self) -> None:
        self.assertEqual(1, paths.repetitions(()))
        self.assertEqual(6, paths.repetitions((("s", 1, 1, 2), ("g", 2, 1, 3))))

    def test_steps_until(self) -> None:
        place = (("s", 1, 1, 1), ("c", 3, 1, 1), ("e", 4, 1, 1))

        self.assertEqual(place[:1], paths.steps_until(place, 1))
        self.assertEqual(place[:2], paths.steps_until(place, 3))
        self.assertEqual((), paths.steps_until(place, 4))
        self.assertEqual((), paths.steps_until(place, None))

    def test_steps_below(self) -> None:
        place = (("s", 1, 1, 1), ("c", 3, 1, 1), ("e", 1, 1, 1))

        self.assertEqual(place[1:], paths.steps_below(place, 1))
        self.assertEqual(place[2:], paths.steps_below(place, 3))
        self.assertEqual(place, paths.steps_below(place, 4))

    def test_is_exclusive(self) -> None:
        seq = ("s", 1, 1, 1)
        choice = ("c", 2, 1, 1)
        first = ("s", 3, 1, 1)
        second = ("s", 4, 1, 1)
        own = ("e", 0, 1, 1)

        self.assertFalse(paths.is_exclusive((own,), (own,)))
        self.assertFalse(paths.is_exclusive((choice, first, own), (choice, first, own)))
        self.assertTrue(paths.is_exclusive((choice, first, own), (choice, second, own)))
        self.assertTrue(paths.is_exclusive((choice, first, own), (choice, own)))
        self.assertFalse(
            paths.is_exclusive((seq, first, choice, own), (seq, choice, own))
        )
        self.assertFalse(paths.is_exclusive((first, own), (second, own)))

        one, two = ("t", 5, 0, 1), ("t", 6, 0, 1)
        self.assertTrue(paths.is_exclusive((one, seq, own), (two, seq, own)))
        self.assertFalse(paths.is_exclusive((one, first, own), (one, second, own)))

    def test_is_before(self) -> None:
        seq, choice = ("s", 1, 1, 1), ("c", 2, 1, 1)
        first, second = ("e", 3, 1, 1), ("e", 4, 1, 1)
        substitute = (("c", -4, 1, 1), ("e", 9, 1, 1))

        self.assertTrue(paths.is_before((seq, first), (seq, second)))
        self.assertFalse(paths.is_before((seq, second), (seq, first)))
        self.assertTrue(paths.is_before((seq, first), (seq, choice, second)))
        self.assertTrue(paths.is_before((seq, *substitute), (seq, second)))
        self.assertFalse(paths.is_before((seq, choice, first), (seq, choice, second)))
        self.assertFalse(paths.is_before((first,), (second,)))

        one, two = ("t", 5, 0, 1), ("t", 6, 0, 1)
        self.assertFalse(paths.is_before((one, first), (two, second)))

    def test_is_mixed(self) -> None:
        seq, many = ("s", 1, 1, 1), ("s", 2, 0, 3)
        choice, many_choice = ("c", 3, 1, 1), ("c", 4, 0, 3)
        a, b, last = ("e", 5, 1, 1), ("e", 6, 1, 1), ("e", 7, 1, 1)
        optional, double = ("e", 6, 0, 1), ("e", 6, 1, 2)
        cases = {
            "(a,b)": ([(seq, a)], [(seq, b)], False),
            "(a|b)": ([(choice, a)], [(choice, b)], False),
            "(a|b)*": ([(many_choice, a)], [(many_choice, b)], True),
            "(a,b)*": ([(many, a)], [(many, b)], False),
            "(a,b?)*": ([(many, a)], [(many, optional)], True),
            "(a,b{1,2})*": ([(many, a)], [(many, double)], True),
            "(a,b,a)": ([(seq, a), (seq, last)], [(seq, b)], True),
            "(a?,(a,b)*)": ([(seq, a), (seq, many, b)], [(seq, many, last)], True),
            "open(a)": ([(seq, ("o", 8, 0, 9), a)], [(seq, b)], True),
            "open()": ([(seq, ("o", 8, 0, 9), a)], [], False),
            "((a|b),a)": ([(seq, choice, a), (seq, last)], [(seq, choice, b)], False),
        }

        for shape, (first, second, expected) in cases.items():
            with self.subTest(shape=shape):
                self.assertIs(expected, paths.is_mixed(first, second))
                self.assertIs(expected, paths.is_mixed(second, first))

    def test_occurrences(self) -> None:
        """Test the content (a{2},(b|(c,b?)){1,3})."""
        sequence, choice, branch = ("s", 1, 1, 1), ("c", 2, 1, 3), ("s", 3, 1, 1)
        a = (sequence, ("e", 0, 2, 2))
        b1 = (sequence, choice, ("e", 1, 1, 1))
        c = (sequence, choice, branch, ("e", 2, 1, 1))
        b2 = (sequence, choice, branch, ("e", 3, 0, 1))
        content = [a, b1, c, b2]
        tree = paths.build_tree(content)

        self.assertEqual((2, 2), paths.occurrences(tree, [a]))
        self.assertEqual((0, 3), paths.occurrences(tree, [c]))
        self.assertEqual((0, 3), paths.occurrences(tree, [b1, b2]))
        self.assertEqual((1, 6), paths.occurrences(tree, [b1, c, b2]))
        self.assertEqual((3, 8), paths.occurrences(tree, content))

    def test_occurrences_of_alternatives(self) -> None:
        one, two = ("t", 1, 0, 1), ("t", 2, 0, 1)
        content = [(one, ("e", 0, 1, 1)), (two, ("e", 1, 1, 1)), (two, ("e", 2, 1, 1))]
        tree = paths.build_tree(content)

        self.assertEqual((0, 1), paths.occurrences(tree, content[:2]))
        self.assertEqual((0, 2), paths.occurrences(tree, content))

    def test_occurrences_ignores_prohibited_options(self) -> None:
        choice = ("c", 1, 1, 1)
        a, b, c = (
            (choice, ("e", 0, 0, 0)),
            (choice, ("e", 1, 1, 1)),
            (choice, ("e", 2, 1, 1)),
        )
        d = (choice, ("s", 2, 1, 1), ("e", 3, 0, 0))
        tree = paths.build_tree([a, b, c])

        self.assertEqual((1, 1), paths.occurrences(paths.build_tree([b]), [b]))
        self.assertEqual((1, 1), paths.occurrences(paths.build_tree([a, b]), [b]))
        self.assertEqual((1, 1), paths.occurrences(tree, [b, c]))
        self.assertEqual((0, 0), paths.occurrences(paths.build_tree([a]), [a, a]))
        self.assertEqual((1, 1), paths.occurrences(paths.build_tree([b, d]), [b]))
