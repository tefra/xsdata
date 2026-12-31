from xsdata.codegen.mixins import HandlerInterface
from xsdata.codegen.models import Attr, Class
from xsdata.codegen.paths import (
    CHOICE,
    ELEMENT,
    GROUP,
    SEQUENCE,
    repetitions,
    steps_until,
)


class CalculateAttributePaths(HandlerInterface):
    """Calculate min/max occurs and sequence/choice/group from the schema path."""

    __slots__ = ()

    @classmethod
    def process(cls, target: Class):
        """Calculating the class attrs restrictions by their schema path.

        For each attr calculate the min/max occurs and set the
        sequence/choice/group reference id. Ignore attrs derived
        from xs:enumeration as these are not affected by the parent
        element. The ones from xs:attribute are only affected by an
        xs:alternative, that makes them optional.

        Args:
            target: The target class instance
        """
        for index, attr in enumerate(target.attrs):
            if not attr.restrictions.path or attr.is_enumeration:
                continue

            if attr.is_attribute:
                attr.restrictions.min_occurs = 0
            else:
                cls.process_attr_path(attr, index)

    @classmethod
    def process_attr_path(cls, attr: Attr, position: int):
        """Convert the path of an attr to its first place in the content.

        Example path:
            ("s", 1, 1, 1), ("s", 2, 1, 2), ("c", 3, 0, 10)

        The attr belongs to the first sequence that repeats or the outermost
        one, the outermost choice and the innermost group.

        Args:
            attr: The attr of the class to check and process
            position: The position of the attr in the class
        """
        restrictions = attr.restrictions

        assert restrictions.min_occurs is not None
        assert restrictions.max_occurs is not None

        own = (ELEMENT, position, restrictions.min_occurs, restrictions.max_occurs)
        place = (*restrictions.path, own)
        sequences = []
        for name, index, _mi, _ma in restrictions.path:
            if name == SEQUENCE:
                sequences.append(index)
            elif name == CHOICE:
                restrictions.choice = restrictions.choice or index
            elif name == GROUP:
                restrictions.group = index

        if sequences:
            repeating = (x for x in sequences if repetitions(steps_until(place, x)) > 1)
            restrictions.sequence = next(repeating, sequences[0])

        restrictions.path = []
        restrictions.places = [place]
        restrictions.max_occurs = repetitions(place)
