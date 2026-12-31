from collections.abc import Iterable
from typing import TYPE_CHECKING

from xsdata.codegen.mixins import RelativeHandlerInterface
from xsdata.codegen.models import AttrType, Class
from xsdata.codegen.utils import ClassUtils
from xsdata.models.enums import DataType
from xsdata.utils import collections
from xsdata.utils.namespaces import build_qname

if TYPE_CHECKING:
    from xsdata.codegen.container import ClassContainer


class VacuumInnerClasses(RelativeHandlerInterface):
    """Cleanup nested classes.

    Search and vacuum inner classes with no attributes or a single extension or
    rename inner classes that have the same name as the outer/parent class
    or one of its fields.

    Cases:
        1. Filter duplicate inner classes
        2. Removing identical overriding fields can sometimes leave a class
           bare with just an extension. For inner classes we can safely
           replace the forward reference with the inner extension reference.
        3. Empty nested complexContent with no restrictions or extensions,
           we can replace these references with xs:anySimpleType
        4. The same for the root classes that were nested once

    Args:
        container: The class container instance

    Attributes:
        types: A map of class refs to the types that refer to them
    """

    __slots__ = "types"

    def __init__(self, container: "ClassContainer"):
        """Initialize the class."""
        super().__init__(container)
        self.types: dict[int, list[AttrType]] = {}

    def process(self, target: Class) -> None:
        """Process entrypoint for classes.

        Args:
            target: The target class instance
        """
        if target.local_type and self.is_bare(target):
            self.container.remove(target)
            self.replace_types(self.find_types(target), target)

        if not target.inner:
            return

        conventions = self.container.config.conventions
        class_case = conventions.class_name.case
        field_case = conventions.field_name.case
        names = {field_case(x.name, class_name=target.name) for x in target.attrs}

        target.inner = collections.unique_sequence(target.inner, key="qname")
        for inner in target.inner.copy():
            if self.is_bare(inner):
                self.remove_inner(target, inner)
            elif inner.qname == target.qname or class_case(inner.name) in names:
                self.rename_inner(target, inner)

    @classmethod
    def remove_inner(cls, target: Class, inner: Class):
        """Remove inner class and update the target class attrs.

        Args:
            target: The target class instance
            inner: The nested class instance
        """
        target.inner.remove(inner)

        types = ClassUtils.find_forward_types(target, inner.qname)
        cls.replace_types(types, inner)

    def find_types(self, target: Class) -> list[AttrType]:
        """Find all the types that refer to a root class."""
        if not self.types:
            types = (tp for obj in self.container for tp in obj.types())
            self.types = collections.group_by(types, lambda tp: tp.reference)

        return self.types.get(target.ref, [])

    @classmethod
    def is_bare(cls, source: Class) -> bool:
        """Return whether the class adds nothing to its base type, if any."""
        return not source.attrs and len(source.extensions) < 2

    @classmethod
    def replace_types(cls, types: Iterable[AttrType], source: Class) -> None:
        """Replace the types that refer to a bare class with its base type.

        Args:
            types: The types that refer to the class
            source: The bare class instance
        """
        for attr_type in types:
            attr_type.circular = False
            attr_type.forward = False

            if source.extensions:
                ext = source.extensions[0]
                attr_type.reference = ext.type.reference
                attr_type.qname = ext.type.qname
                attr_type.native = False
            else:
                attr_type.native = True
                attr_type.qname = str(DataType.ANY_SIMPLE_TYPE)
                attr_type.reference = 0

    @classmethod
    def rename_inner(cls, target: Class, inner: Class):
        """Rename the inner class and update the target class attrs.

        The inner class will get the `Inner suffix`.

        Args:
            target: The target class instance
            inner: The nested class instance
        """
        namespace = inner.target_namespace
        inner.qname = build_qname(namespace, f"{inner.name}_Inner")

        for tp in target.types():
            if tp.reference == inner.ref:
                tp.qname = inner.qname
