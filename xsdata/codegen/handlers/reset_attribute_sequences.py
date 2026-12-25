from xsdata.codegen.mixins import HandlerInterface
from xsdata.codegen.models import Attr, Class, get_restriction_sequence
from xsdata.codegen.paths import steps_until
from xsdata.utils import collections


class ResetAttributeSequences(HandlerInterface):
    """Inspect a class for non-repeatable choices and unset the sequence number."""

    __slots__ = ()

    def process(self, target: Class) -> None:
        """Process entrypoint for classes.

        Reset Cases:
            - A sequence only contains one attr
            - The sequence includes attrs with max_occurs==1

        Args:
            target: The target class instance
        """
        groups = collections.group_by(target.attrs, get_restriction_sequence)
        for sequence, attrs in groups.items():
            if not sequence:
                continue

            repeatable = []
            for attr in attrs:
                if self.is_repeatable_sequence(attr):
                    repeatable.append(attr)
                else:
                    attr.restrictions.sequence = None

            if len(repeatable) == 1:
                repeatable[0].restrictions.sequence = None

    @classmethod
    def is_repeatable_sequence(cls, attr: Attr) -> bool:
        """Determine if the given attr is repeatable.

        Repeatable means max_occurs > 1

        Args:
            attr: The attr instance

        Returns:
            The bool result
        """
        sequence = attr.restrictions.sequence
        return any(
            step[3] > 1
            for place in attr.restrictions.places
            for step in steps_until(place, sequence)
        )
