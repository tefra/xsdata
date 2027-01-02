from xsdata.codegen.mixins import HandlerInterface
from xsdata.codegen.models import Class, Restrictions
from xsdata.codegen.paths import build_tree, occurrences


class CalculateAttributeOccurrences(HandlerInterface):
    """Calculate the min/max occurs of the attrs from the content of the class."""

    __slots__ = ()

    def process(self, target: Class) -> None:
        """Process entrypoint for classes.

        The ignored attrs also take part, otherwise the other option of their
        choice looks required. Their own fields are always optional.

        Args:
            target: The target class instance
        """
        attrs = [attr for attr in target.attrs if attr.restrictions.places]
        tree = build_tree([x for attr in attrs for x in attr.restrictions.places])
        target.content = {}
        for attr in attrs:
            places = attr.restrictions.places
            target.content.setdefault(attr.key, []).extend(places)
            min_occurs, max_occurs = occurrences(tree, places)
            attr.restrictions.min_occurs = min_occurs
            attr.restrictions.max_occurs = max_occurs
            if attr.is_ignored:
                attr.restrictions = Restrictions(min_occurs=0, max_occurs=1)
