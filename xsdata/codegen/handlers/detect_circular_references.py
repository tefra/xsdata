from typing import TYPE_CHECKING

from xsdata.codegen.mixins import (
    RelativeHandlerInterface,
)
from xsdata.codegen.models import AttrType, Class

if TYPE_CHECKING:
    from xsdata.codegen.container import ClassContainer


class DetectCircularReferences(RelativeHandlerInterface):
    """Accurately detect circular dependencies between classes.

    Args:
        container: The class container instance

    Attributes:
        referrers: A map of class refs to the classes and types that refer to them
    """

    __slots__ = "referrers"

    def __init__(self, container: "ClassContainer"):
        """Initialize the class."""
        super().__init__(container)
        self.referrers: dict[int, list[tuple[int, AttrType]]] = {}

    def process(self, target: Class) -> None:
        """Go through all the attr types and find circular references.

        Args:
            target: The class to inspect and update
        """
        types = [
            tp
            for attr in target.attrs
            for owner in (attr, *attr.choices)
            for tp in owner.types
            if not tp.forward and not tp.native and not tp.circular
        ]
        if not types:
            return

        if not self.referrers:
            self.build_referrers()

        dependents = self.find_dependents(target.ref)
        for tp in types:
            tp.circular = tp.reference in dependents

    def find_dependents(self, reference: int) -> set[int]:
        """Find all the classes that lead to the given class reference.

        A path that leads to the class never needs the types of the class
        itself, one search is enough for all of them.

        Args:
            reference: The class reference

        Returns:
            The set of class references, including the given one.
        """
        dependents = {reference}
        stack = [reference]
        while stack:
            for ref, tp in self.referrers.get(stack.pop(), ()):
                if ref not in dependents and not tp.circular:
                    dependents.add(ref)
                    stack.append(ref)

        return dependents

    def build_referrers(self) -> None:
        """Build the referrers mapping."""

        def build(target: Class) -> None:
            for tp in target.types():
                if tp.reference:
                    referrers = self.referrers.setdefault(tp.reference, [])
                    referrers.append((target.ref, tp))

            for inner in target.inner:
                build(inner)

        for item in self.container:
            build(item)
