from collections import defaultdict
from typing import TYPE_CHECKING

from xsdata.codegen.mixins import ContainerHandlerInterface
from xsdata.codegen.models import (
    Class,
)

if TYPE_CHECKING:
    from xsdata.codegen.container import ClassContainer


class MergeDuplicateClasses(ContainerHandlerInterface):
    """Remove duplicate classes.

    Args:
        container: The class container instance

    Attributes:
        merges: The merge instructions applied at the end
    """

    __slots__ = ("merges",)

    def __init__(self, container: "ClassContainer"):
        """Initialize the rename duplicate class handler."""
        super().__init__(container)

        self.merges: dict[int, int] = {}

    def run(self) -> None:
        """Detect and merge duplicate classes conflicts."""
        for classes in self.group_duplicate_classes():
            if len(classes) > 1:
                self.merge_classes(classes)

        if self.merges:
            for target in self.container:
                self.update_references(target)

    def group_duplicate_classes(self) -> list[list[Class]]:
        """Group duplicate classes.

        Our gen models are unhashable, only compare the ones
        with the same qname and tag.
        """
        groups: list[list[Class]] = []
        candidates: dict[tuple[str, str], list[list[Class]]] = defaultdict(list)
        for cls in self.container:
            same_name = candidates[(cls.qname, cls.tag)]
            for group in same_name:
                if cls == group[0]:
                    group.append(cls)
                    break
            else:
                group = [cls]
                same_name.append(group)
                groups.append(group)
        return groups

    def merge_classes(self, classes: list[Class]) -> None:
        """Remove the duplicate classes and schedule updates.

        Args:
            classes: A list of duplicate classes
        """
        keep = classes.pop()
        replace = keep.ref
        self.container.remove(*classes)

        for item in classes:
            self.merges[item.ref] = replace

    def update_references(self, target: Class) -> None:
        """Search and update the target class for merged references.

        Args:
            target: The target class instance to inspect and update
        """
        for tp in target.types():
            if tp.reference in self.merges:
                tp.reference = self.merges[tp.reference]
