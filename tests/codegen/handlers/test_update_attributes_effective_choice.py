from xsdata.codegen.handlers import UpdateAttributesEffectiveChoice
from xsdata.codegen.models import Attr, Restrictions
from xsdata.utils.testing import AttrFactory, ClassFactory, FactoryTestCase


class UpdateAttributesEffectiveChoiceTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.processor = UpdateAttributesEffectiveChoice()

    def test_process(self) -> None:
        target = ClassFactory.create(
            attrs=[
                AttrFactory.attribute(
                    name="i",
                    namespace="b",
                    restrictions=Restrictions(min_occurs=1, max_occurs=1),
                ),
                AttrFactory.element(
                    name="a",
                    namespace="b",
                    restrictions=Restrictions(min_occurs=1, max_occurs=1),
                ),
                AttrFactory.element(
                    name="b",
                    namespace="b",
                    restrictions=Restrictions(min_occurs=1, max_occurs=1),
                ),
                AttrFactory.element(
                    name="a",
                    namespace="b",
                    restrictions=Restrictions(min_occurs=1, max_occurs=1),
                ),
                AttrFactory.element(
                    name="b",
                    namespace="b",
                    restrictions=Restrictions(min_occurs=1, max_occurs=1),
                ),
                AttrFactory.element(
                    name="a",
                    namespace="b",
                    restrictions=Restrictions(min_occurs=1, max_occurs=1),
                ),
            ]
        )

        self.processor.process(target)

        self.assertEqual(3, len(target.attrs))

        actual = [
            (
                x.name,
                x.restrictions.choice,
                x.restrictions.min_occurs,
                x.restrictions.max_occurs,
            )
            for x in target.attrs
        ]
        expected = [("i", None, 1, 1), ("a", -1, 3, 3), ("b", -1, 2, 2)]
        self.assertEqual(expected, actual)

    def test_process_symmetrical_sequence(self) -> None:
        restrictions = Restrictions(
            sequence=1,
            min_occurs=1,
            max_occurs=1,
            path=[("g", 0, 1, 1), ("s", 1, 1, 1)],
        )
        target = ClassFactory.create(
            attrs=[
                AttrFactory.element(
                    name="a", namespace="b", restrictions=restrictions.clone()
                ),
                AttrFactory.element(
                    name="b", namespace="b", restrictions=restrictions.clone()
                ),
                AttrFactory.element(
                    name="a", namespace="b", restrictions=restrictions.clone()
                ),
                AttrFactory.element(
                    name="b", namespace="b", restrictions=restrictions.clone()
                ),
                AttrFactory.element(name="c", namespace="b"),
                AttrFactory.element(
                    name="d", namespace="b", restrictions=Restrictions(choice=1)
                ),
            ]
        )

        self.processor.process(target)

        self.assertEqual(4, len(target.attrs))

        actual = [
            (
                x.name,
                x.restrictions.choice,
                x.restrictions.sequence,
                x.restrictions.min_occurs,
                x.restrictions.max_occurs,
                x.restrictions.path,
            )
            for x in target.attrs
        ]
        expected = [
            ("a", None, 1, 2, 2, [("g", 0, 1, 1), ("s", 1, 1, 2)]),
            ("b", None, 1, 2, 2, [("g", 0, 1, 1), ("s", 1, 1, 2)]),
            ("c", None, None, None, None, []),
            ("d", 1, None, None, None, []),
        ]
        self.assertEqual(expected, actual)

    def test_process_enumeration(self) -> None:
        target = ClassFactory.create(
            attrs=[
                AttrFactory.enumeration(name="a"),
                AttrFactory.enumeration(name="a"),
                AttrFactory.enumeration(name="a"),
            ]
        )

        self.processor.process(target)

        self.assertEqual(3, len(target.attrs))

    def test_reset_effective_choice_for_coverage(self) -> None:
        paths = [("g", 0, 1, 1), ("g", 1, 1, 1)]
        self.processor.reset_effective_choice(paths, 3, 4)

        self.assertEqual([("g", 0, 1, 1), ("g", 1, 1, 1)], paths)

    def test_process_elements_in_different_choice_blocks(self) -> None:
        """Test that elements in different choice blocks are merged.

        Different choice blocks are never alternatives of each other.
        """
        choice1_id = 12345
        choice2_id = 67890

        target = ClassFactory.create(
            attrs=[
                AttrFactory.element(
                    name="configOption",
                    namespace="",
                    restrictions=Restrictions(
                        min_occurs=0, max_occurs=1, choice=choice1_id
                    ),
                ),
                AttrFactory.element(
                    name="optionA",
                    namespace="",
                    restrictions=Restrictions(
                        min_occurs=0, max_occurs=1, choice=choice1_id
                    ),
                ),
                AttrFactory.element(
                    name="configOption",
                    namespace="",
                    restrictions=Restrictions(
                        min_occurs=0, max_occurs=1, choice=choice2_id
                    ),
                ),
                AttrFactory.element(
                    name="optionB",
                    namespace="",
                    restrictions=Restrictions(
                        min_occurs=0, max_occurs=1, choice=choice2_id
                    ),
                ),
            ]
        )

        self.processor.process(target)

        self.assertEqual(
            [("configOption", -1, 2), ("optionA", -1, 1), ("optionB", choice2_id, 1)],
            [
                (x.name, x.restrictions.choice, x.restrictions.max_occurs)
                for x in target.attrs
            ],
        )

    def test_process_repeated_choices_in_a_sequence(self) -> None:
        """Test that (a|b),(a|b) is still a choice after the merge."""
        target = ClassFactory.create(
            attrs=[
                AttrFactory.element(
                    name=name,
                    restrictions=Restrictions(
                        min_occurs=0,
                        max_occurs=1,
                        choice=choice,
                        sequence=1,
                        path=[("s", 1, 1, 1), ("c", choice, 1, 1)],
                    ),
                )
                for choice in (2, 3)
                for name in ("a", "b")
            ]
        )

        self.processor.process(target)

        self.assertEqual(
            [("a", -1, 2), ("b", -1, 2)],
            [
                (x.name, x.restrictions.choice, x.restrictions.max_occurs)
                for x in target.attrs
            ],
        )

    def test_process_elements_in_same_choice_different_branches(self) -> None:
        """Test that elements in same choice but different branches are not merged.

        This tests the case where an element appears in multiple branches of the
        same choice, but at different nesting levels (different path lengths).
        Example XSD pattern:
            <xs:choice>
                <xs:sequence>
                    <xs:element name="a"/>
                    <xs:element name="b" minOccurs="0"/>
                </xs:sequence>
                <xs:element name="b"/>
            </xs:choice>
        The two 'b' elements are mutually exclusive (different branches of the
        same choice) and should not be grouped as repeating elements.
        """
        choice_id = 12345
        outer_seq_id = 11111
        inner_seq_id = 22222

        target = ClassFactory.create(
            attrs=[
                AttrFactory.element(
                    name="a",
                    namespace="ns",
                    restrictions=Restrictions(
                        min_occurs=1,
                        max_occurs=1,
                        choice=choice_id,
                        sequence=outer_seq_id,
                        path=[
                            ("s", outer_seq_id, 0, 1),
                            ("c", choice_id, 1, 1),
                            ("s", inner_seq_id, 1, 1),
                        ],
                    ),
                ),
                AttrFactory.element(
                    name="b",
                    namespace="ns",
                    restrictions=Restrictions(
                        min_occurs=0,
                        max_occurs=1,
                        choice=choice_id,
                        sequence=outer_seq_id,
                        path=[
                            ("s", outer_seq_id, 0, 1),
                            ("c", choice_id, 1, 1),
                            ("s", inner_seq_id, 1, 1),
                        ],
                    ),
                ),
                AttrFactory.element(
                    name="b",
                    namespace="ns",
                    restrictions=Restrictions(
                        min_occurs=1,
                        max_occurs=1,
                        choice=choice_id,
                        sequence=outer_seq_id,
                        path=[
                            ("s", outer_seq_id, 0, 1),
                            ("c", choice_id, 1, 1),
                        ],
                    ),
                ),
            ]
        )

        self.processor.process(target)

        # Should not merge 'b' elements since they have different path lengths
        # (different nesting levels within the same choice)
        self.assertEqual(3, len(target.attrs))
        self.assertEqual(["a", "b", "b"], [x.name for x in target.attrs])
        # Both 'b' elements should retain their original max_occurs=1
        self.assertEqual(1, target.attrs[1].restrictions.max_occurs)
        self.assertEqual(1, target.attrs[2].restrictions.max_occurs)

    def test_process_elements_in_same_choice_sibling_branches(self) -> None:
        """Test that elements in sibling branches of a choice are not merged.

        Example XSD pattern:
            <xs:choice>
                <xs:sequence>
                    <xs:element name="a"/>
                    <xs:element name="b" minOccurs="0"/>
                </xs:sequence>
                <xs:sequence>
                    <xs:element name="b"/>
                    <xs:element name="a" minOccurs="0"/>
                </xs:sequence>
            </xs:choice>
        Both branches nest at the same level, but only one of them can occur.
        """
        first = [("c", 1, 1, 1), ("s", 2, 1, 1)]
        second = [("c", 1, 1, 1), ("s", 3, 1, 1)]
        target = ClassFactory.create(
            attrs=[
                AttrFactory.element(
                    name="a",
                    restrictions=Restrictions(
                        min_occurs=1, max_occurs=1, choice=1, path=first.copy()
                    ),
                ),
                AttrFactory.element(
                    name="b",
                    restrictions=Restrictions(
                        min_occurs=0, max_occurs=1, choice=1, path=first.copy()
                    ),
                ),
                AttrFactory.element(
                    name="b",
                    restrictions=Restrictions(
                        min_occurs=1, max_occurs=1, choice=1, path=second.copy()
                    ),
                ),
                AttrFactory.element(
                    name="a",
                    restrictions=Restrictions(
                        min_occurs=0, max_occurs=1, choice=1, path=second.copy()
                    ),
                ),
            ]
        )

        self.processor.process(target)

        self.assertEqual(["a", "b", "b", "a"], [x.name for x in target.attrs])
        self.assertEqual(
            [1, 1, 1, 1], [x.restrictions.max_occurs for x in target.attrs]
        )

    def test_process_elements_in_same_choice_same_level(self) -> None:
        """Test that elements in the same choice at the same nesting level are merged.

        This tests the repeating pattern where an element appears multiple times
        within the same choice at the same nesting level.
        Example XSD pattern:
            <xs:choice maxOccurs="unbounded">
                <xs:element name="a"/>
                <xs:element name="b"/>
                <xs:element name="a"/>
                <xs:element name="c"/>
            </xs:choice>
        The two 'a' elements are in the same choice at the same level and
        should be grouped as a repeating element, next to the other options.
        """
        choice_id = 12345
        path = [("c", choice_id, 1, 1)]

        target = ClassFactory.create(
            attrs=[
                AttrFactory.element(
                    name="a",
                    namespace="ns",
                    restrictions=Restrictions(
                        min_occurs=1,
                        max_occurs=1,
                        choice=choice_id,
                        path=path.copy(),
                    ),
                ),
                AttrFactory.element(
                    name="b",
                    namespace="ns",
                    restrictions=Restrictions(
                        min_occurs=1,
                        max_occurs=1,
                        choice=choice_id,
                        path=path.copy(),
                    ),
                ),
                AttrFactory.element(
                    name="a",
                    namespace="ns",
                    restrictions=Restrictions(
                        min_occurs=1,
                        max_occurs=1,
                        choice=choice_id,
                        path=path.copy(),
                    ),
                ),
                AttrFactory.element(
                    name="c",
                    namespace="ns",
                    restrictions=Restrictions(
                        min_occurs=1,
                        max_occurs=1,
                        choice=choice_id,
                        path=path.copy(),
                    ),
                ),
            ]
        )

        self.processor.process(target)

        # Should merge 'a' elements since they're in the same choice at the same level
        self.assertEqual(["a", "b", "c"], [x.name for x in target.attrs])
        # 'a' should have merged occurrences
        self.assertEqual(2, target.attrs[0].restrictions.min_occurs)
        self.assertEqual(2, target.attrs[0].restrictions.max_occurs)
        # All of them should still belong in the same choice
        self.assertEqual({choice_id}, {x.restrictions.choice for x in target.attrs})

    def test_process_elements_in_same_choice_through_group_refs(self) -> None:
        """Test that elements of a choice reached through two group refs are merged.

        Example XSD pattern:
            <xs:sequence>
                <xs:group ref="expr"/>
                <xs:group ref="expr"/>
            </xs:sequence>
        Both refs share the group's choice, and an element can occur once
        through each ref, in any order.
        """
        target = ClassFactory.create(
            attrs=[
                AttrFactory.element(
                    name=name,
                    restrictions=Restrictions(
                        min_occurs=0,
                        max_occurs=1,
                        sequence=1,
                        choice=3,
                        path=[("s", 1, 1, 1), ("g", ref, 1, 1), ("c", 3, 1, 1)],
                    ),
                )
                for ref in (2, 4)
                for name in ("a", "b")
            ]
        )

        self.processor.process(target)

        self.assertEqual(
            [("a", 3, 2), ("b", 3, 2)],
            [
                (x.name, x.restrictions.choice, x.restrictions.max_occurs)
                for x in target.attrs
            ],
        )

    def test_is_exclusive(self) -> None:
        def attr(*path: tuple[str, int, int, int]) -> Attr:
            return AttrFactory.element(restrictions=Restrictions(path=list(path)))

        seq = ("s", 1, 1, 1)
        choice = ("c", 2, 1, 1)
        first = ("s", 3, 1, 1)
        second = ("s", 4, 1, 1)

        self.assertFalse(self.processor.is_exclusive(attr(), attr()))
        self.assertFalse(
            self.processor.is_exclusive(attr(choice, first), attr(choice, first))
        )
        self.assertTrue(
            self.processor.is_exclusive(attr(choice, first), attr(choice, second))
        )
        self.assertTrue(self.processor.is_exclusive(attr(choice, first), attr(choice)))
        self.assertFalse(
            self.processor.is_exclusive(attr(seq, first, choice), attr(seq, choice))
        )
        self.assertFalse(self.processor.is_exclusive(attr(first), attr(second)))

    def test_is_choice_below_sequence(self) -> None:
        attr = AttrFactory.element(
            restrictions=Restrictions(
                sequence=1, path=[("s", 1, 1, 1), ("g", 2, 1, 1), ("c", 3, 1, 1)]
            )
        )
        self.assertTrue(self.processor.is_choice_below_sequence(attr))

        attr.restrictions.path = [("c", 3, 1, 1), ("s", 1, 1, 1)]
        self.assertFalse(self.processor.is_choice_below_sequence(attr))
