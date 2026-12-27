from collections import defaultdict
from typing import TYPE_CHECKING

from xsdata.codegen.mixins import RelativeHandlerInterface
from xsdata.codegen.models import Attr, AttrType, Class
from xsdata.codegen.paths import CHOICE, ELEMENT
from xsdata.codegen.utils import ClassUtils
from xsdata.models.enums import Tag
from xsdata.utils.ids import unique_id

if TYPE_CHECKING:
    from xsdata.codegen.container import ClassContainer


class AddAttributeSubstitutions(RelativeHandlerInterface):
    """Apply substitution attributes to the given class recursively.

    Args:
        container: The class container instance

    Attributes:
        substitutions: Mapping of type names to attr values
    """

    __slots__ = "substitutions"

    def __init__(self, container: "ClassContainer"):
        """Initialize the class."""
        super().__init__(container)
        self.substitutions: dict[str, list[Attr]] | None = None

    def process(self, target: Class) -> None:
        """Process the given class attrs for substitution groups.

        This method will ignore attrs in the class derived from
        a xs:enumeration, xs:anyType and xs:any. If this is the
        first time we call the method, build the substitution
        map.

        Args:
            target: The target class instance
        """
        if self.substitutions is None:
            self.create_substitutions()

        seen = set(target.attrs)
        for attr in target.attrs.copy():
            if not (attr.is_enumeration or attr.is_wildcard):
                self.process_attribute(target, attr, seen)

    def process_attribute(self, target: Class, attr: Attr, seen: set[Attr]) -> None:
        """Add substitution attrs that refer to the attr type.

        If the given attr is referenced in substitution groups
        clone all substitution attrs and place them bellow
        the original attr. Convert all the attrs of the group
        to repeatable choice elements.

        Guard against multiple substitutions in case of xs:groups.

        Args:
            target: The target class instance
            attr: The source attr instance to check and process
            seen: The attrs of the target class, for quick lookups
        """
        assert self.substitutions is not None

        for attr_type in attr.types:
            if attr_type.substituted:
                continue

            attr_type.substituted = True
            substitutions = self.substitutions.get(attr_type.qname, [])
            if substitutions:
                index = target.attrs.index(attr)
                self.prepare_substituted(attr)

            for option, substitution in enumerate(substitutions, start=1):
                clone = ClassUtils.clone_attribute(substitution, attr.restrictions)
                clone.restrictions.min_occurs = 0
                clone.restrictions.max_occurs = attr.restrictions.max_occurs
                clone.restrictions.places = [
                    (*place[:-1], (ELEMENT, option, 1, 1))
                    for place in attr.restrictions.places
                ]

                attr.substitution = clone.substitution = attr_type.name

                if clone in seen:
                    index = target.attrs.index(clone) + 1

                seen.add(clone)
                target.attrs.insert(index, clone)

                self.process_attribute(target, clone, seen)

    def create_substitutions(self) -> None:
        """Build the substitutions mapping of type names to attr values.

        The values are simple reference attrs that we can easily
        clone later on demand.
        """
        self.substitutions = defaultdict(list)
        for obj in self.container:
            for qname in obj.substitutions:
                attr = self.create_substitution(obj)
                self.substitutions[qname].append(attr)

    @classmethod
    def prepare_substituted(cls, attr: Attr):
        """Place the attr inside a choice, that occurs as often as the attr did."""
        attr.restrictions.min_occurs = 0
        attr.restrictions.choice = attr.restrictions.choice or unique_id()
        attr.restrictions.places = [
            (*outer, (CHOICE, -1 - index, mi, ma), (ELEMENT, 0, 1, 1))
            for *outer, (_name, index, mi, ma) in attr.restrictions.places
        ]

    @classmethod
    def create_substitution(cls, source: Class) -> Attr:
        """Create a reference attr to the source class qname.

        Args:
            source: The source class to reference

        Returns:
            The reference to the source class attr.
        """
        return Attr(
            name=source.name,
            types=[AttrType(qname=source.qname, declaration=True)],
            tag=Tag.ELEMENT,
            namespace=source.namespace,
        )
