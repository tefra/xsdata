from xsdata.codegen.mixins import HandlerInterface
from xsdata.codegen.models import Class
from xsdata.codegen.paths import occurrences


class CalculateAttributeOccurrences(HandlerInterface):
    """Calculate the min/max occurs of the attrs from the content of the class."""

    __slots__ = ()

    def process(self, target: Class) -> None:
        """Process entrypoint for classes.

        Args:
            target: The target class instance
        """
        attrs = [attr for attr in target.attrs if attr.restrictions.places]
        target.content = [x for attr in attrs for x in attr.restrictions.places]
        for attr in attrs:
            min_occurs, max_occurs = occurrences(
                target.content, attr.restrictions.places
            )
            attr.restrictions.min_occurs = min_occurs
            attr.restrictions.max_occurs = max_occurs
