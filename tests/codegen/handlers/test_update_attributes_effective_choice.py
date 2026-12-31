from xsdata.codegen.handlers import UpdateAttributesEffectiveChoice
from xsdata.codegen.models import Restrictions
from xsdata.utils.testing import AttrFactory, ClassFactory, FactoryTestCase


class UpdateAttributesEffectiveChoiceTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.processor = UpdateAttributesEffectiveChoice()

    def test_process(self) -> None:
        cases = {
            "a,b,a": ([("a", None), ("b", None), ("a", None)], [-1, -1, -1]),
            "(a|b),(c|a)": ([("a", 1), ("b", 1), ("c", 2), ("a", 2)], [1, 1, 2, 2]),
            "a,(b|a|c)": ([("a", None), ("b", 1), ("a", 1), ("c", 1)], [-1, -1, -1, 1]),
        }
        for shape, (elements, expected) in cases.items():
            with self.subTest(shape=shape):
                target = ClassFactory.create(
                    attrs=[
                        AttrFactory.element(
                            name=name, restrictions=Restrictions(choice=choice)
                        )
                        for name, choice in elements
                    ]
                )

                self.processor.process(target)

                self.assertEqual(
                    expected, [x.restrictions.choice for x in target.attrs]
                )

    def test_process_with_alternatives(self) -> None:
        for ids, expected in (((1, 1), [-1, None, -1]), ((1, 2), [None] * 3)):
            with self.subTest(ids=ids):
                target = ClassFactory.create(
                    attrs=[
                        AttrFactory.element(
                            name="a",
                            restrictions=Restrictions(
                                places=[(("t", uid, 0, 1), ("e", index, 1, 1))]
                            ),
                        )
                        for index, uid in enumerate(ids)
                    ]
                )
                target.attrs.insert(1, AttrFactory.attribute(name="b"))

                self.processor.process(target)

                self.assertEqual(
                    expected, [x.restrictions.choice for x in target.attrs]
                )

    def test_process_ignores_attributes_and_enumerations(self) -> None:
        for create in (AttrFactory.attribute, AttrFactory.enumeration):
            with self.subTest(create=create.__name__):
                target = ClassFactory.create(attrs=[create(name="a"), create(name="a")])

                self.processor.process(target)

                self.assertEqual(
                    [None, None], [x.restrictions.choice for x in target.attrs]
                )

    def test_process_symmetrical_sequence(self) -> None:
        group, sequence = ("g", 5, 1, 1), ("s", 1, 1, 1)
        target = ClassFactory.create(
            attrs=[
                AttrFactory.element(
                    name=name,
                    restrictions=Restrictions(
                        sequence=1,
                        places=[(group, sequence, ("e", index, 1, 1))],
                    ),
                )
                for index, name in enumerate("abab")
            ]
        )
        target.attrs.append(AttrFactory.element(name="c"))

        self.processor.process(target)

        repeated = ("s", 1, 2, 2)
        self.assertEqual(
            [
                ("a", None, 1, [(group, repeated, ("e", 0, 1, 1))]),
                ("b", None, 1, [(group, repeated, ("e", 1, 1, 1))]),
                ("a", None, 1, []),
                ("b", None, 1, []),
                ("c", None, None, []),
            ],
            [
                (
                    x.name,
                    x.restrictions.choice,
                    x.restrictions.sequence,
                    x.restrictions.places,
                )
                for x in target.attrs
            ],
        )

    def test_process_asymmetrical_sequence(self) -> None:
        """Test sequences that look alike, but their order can't be repeated."""
        cases = {
            "a,b,b,a": [("a", 1), ("b", 1), ("b", 1), ("a", 1)],
            "a,b,a{2},b": [("a", 1), ("b", 1), ("a", 2), ("b", 1)],
            "a{2},b,a{2},b": [("a", 2), ("b", 1), ("a", 2), ("b", 1)],
        }
        for shape, elements in cases.items():
            with self.subTest(shape=shape):
                target = ClassFactory.create(
                    attrs=[
                        AttrFactory.element(
                            name=name,
                            restrictions=Restrictions(
                                sequence=1,
                                places=[(("s", 1, 1, 1), ("e", i, occurs, occurs))],
                            ),
                        )
                        for i, (name, occurs) in enumerate(elements)
                    ]
                )

                self.processor.process(target)

                self.assertEqual(
                    [(name, -1) for name, _ in elements],
                    [(x.name, x.restrictions.choice) for x in target.attrs],
                )
