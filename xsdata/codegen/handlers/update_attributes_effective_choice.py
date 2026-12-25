import itertools
from collections import defaultdict

from xsdata.codegen.mixins import HandlerInterface
from xsdata.codegen.models import Attr, Class
from xsdata.codegen.paths import (
    is_exclusive,
    steps_below,
    steps_until,
)
from xsdata.utils import collections


class UpdateAttributesEffectiveChoice(HandlerInterface):
    """Detect implied repeated choices and update them.

    valid eg: <a/><b/><a/><c/>
    symmetrical sequence: <a/><b/><a/><b/>
    """

    __slots__ = ()

    def process(self, target: Class) -> None:
        """Process entrypoint for classes.

        Ignore enumerations, for performance reasons.

        Args:
            target: The target class instance
        """
        if target.is_enumeration:
            return

        groups = list(
            collections.connected_components(self.group_repeating_attrs(target))
        )
        if groups:
            for number, indices in enumerate(groups, start=1):
                self.update_choice([target.attrs[i] for i in indices], -number)

            target.attrs = self.merge_attrs(target, groups)

    @classmethod
    def update_choice(cls, attrs: list[Attr], choice: int) -> None:
        """Group attrs that repeat in a new choice, unless they are symmetrical.

        Args:
            attrs: The attrs from the first to the last repeated one
            choice: The id of the new choice
        """
        choices = {attr.restrictions.choice for attr in attrs}
        if len(choices) == 1 and None not in choices:
            # Attrs of a single choice stay next to the rest of its options
            return

        if cls.is_symmetrical(attrs):
            cls.repeat_sequence(attrs)
        else:
            for attr in attrs:
                attr.restrictions.choice = choice

    @classmethod
    def is_symmetrical(cls, attrs: list[Attr]) -> bool:
        """Return whether the attrs repeat in the same order and as many times.

        Args:
            attrs: The attrs from the first to the last repeated one

        Returns:
            The bool result.
        """
        keys = [attr.key for attr in attrs]
        size = len(set(keys))
        sequence = attrs[0].restrictions.sequence
        places = [place for attr in attrs for place in attr.restrictions.places]
        inner = {
            tuple((name, mi, ma) for name, _, mi, ma in steps_below(place, sequence))
            for place in places
        }
        return (
            size > 1
            and sequence is not None
            and all(attr.restrictions.sequence == sequence for attr in attrs)
            and all(attr.restrictions.choice is None for attr in attrs)
            and keys == keys[:size] * (len(keys) // size)
            and len(places) == len(attrs)
            and len(inner) == 1
        )

    @classmethod
    def repeat_sequence(cls, attrs: list[Attr]) -> None:
        """Convert symmetrical attrs to a sequence that repeats.

        e.g. (a,b,a,b) is the same as (a,b){2,2}

        Args:
            attrs: The symmetrical attrs
        """
        size = len({attr.key for attr in attrs})
        copies = len(attrs) // size
        for index, attr in enumerate(attrs):
            place, sequence = attr.restrictions.places[0], attr.restrictions.sequence
            *outer, (name, uid, mi, ma) = steps_until(place, sequence)
            repeated = (name, uid, mi * copies, ma * copies)
            inner = steps_below(place, sequence)
            attr.restrictions.places = (
                [(*outer, repeated, *inner)] if index < size else []
            )

    @classmethod
    def merge_attrs(cls, target: Class, groups: list[list[int]]) -> list[Attr]:
        """Merge same name/tag/namespace attrs.

        Args:
            target: The target class
            groups: The list of connected attr indexes

        Returns:
            The final list of target class attrs
        """
        attrs: list[Attr] = []
        for index, attr in enumerate(target.attrs):
            pos = -1
            if collections.find_connected_component(groups, index) > -1:
                pos = collections.find(attrs, attr)

            if pos == -1:
                attrs.append(attr)
                continue

            existing = attrs[pos].restrictions
            assert existing.min_occurs is not None
            assert existing.max_occurs is not None

            existing.min_occurs += attr.restrictions.min_occurs or 0
            existing.max_occurs += attr.restrictions.max_occurs or 0
            existing.places = existing.places + attr.restrictions.places

        return attrs

    @classmethod
    def group_repeating_attrs(cls, target: Class) -> list[list[int]]:
        """Create a list of indexes of the same attrs.

        Example: [
            [0, 1 ,2],
            [3, 4, 6],
            [5,]
        ]

        Args:
            target: The target class instance

        Returns:
            The list of indexes

        """
        counters = defaultdict(list)
        for index, attr in enumerate(target.attrs):
            if not attr.is_attribute:
                counters[attr.key].append(index)

        result = []
        for indices in counters.values():
            if len(indices) > 1:
                restrictions = [target.attrs[i].restrictions for i in indices]
                choice_ids = {x.choice for x in restrictions}
                places = [place for x in restrictions for place in x.places]
                if None in choice_ids or not any(
                    is_exclusive(a, b) for a, b in itertools.combinations(places, 2)
                ):
                    # Either one of them is outside a choice or they can all
                    # occur together, this is a repeating pattern, group them
                    result.append(list(range(indices[0], indices[-1] + 1)))
                # else: different branches of the same choice, don't group

        return result
