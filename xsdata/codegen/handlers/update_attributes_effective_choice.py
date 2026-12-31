from collections import defaultdict

from xsdata.codegen.mixins import HandlerInterface
from xsdata.codegen.models import Attr, Class
from xsdata.codegen.paths import alternative_of, steps_below, steps_until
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

        groups = collections.connected_components(self.group_repeating_attrs(target))
        for number, indices in enumerate(groups, start=1):
            attrs = [target.attrs[i] for i in indices]
            if self.is_symmetrical(attrs):
                self.repeat_sequence(attrs)
            else:
                for attr in attrs:
                    attr.restrictions.choice = -number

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
    def group_repeating_attrs(cls, target: Class) -> list[list[int]]:
        """Create a list of indexes of the same attrs.

        Skip the attrs that are always in a choice, they already have a group.
        The same attr in another alternative type doesn't repeat.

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
        elements = [i for i, x in enumerate(target.attrs) if not x.is_attribute]
        for index in elements:
            attr = target.attrs[index]
            counters[attr.key, alternative_of(attr.restrictions.places)].append(index)

        return [
            [i for i in elements if indices[0] <= i <= indices[-1]]
            for indices in counters.values()
            if len(indices) > 1
            and any(target.attrs[i].restrictions.choice is None for i in indices)
        ]
