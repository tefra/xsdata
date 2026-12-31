from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.handlers.unnest_inner_classes import UnnestInnerClasses
from xsdata.codegen.mixins import RelativeHandlerInterface
from xsdata.codegen.models import Attr, Class
from xsdata.codegen.utils import ClassUtils
from xsdata.models.enums import DataType


class FlattenAttributeGroups(RelativeHandlerInterface):
    """Replace groups and attGroups with the source class attributes."""

    __slots__ = ()

    def process(self, target: Class) -> None:
        """Iterate over all group attributes and apply handler logic.

        Group attributes can refer to attributes or other group
        attributes, repeat until there is no group attribute left.

        Args:
            target: The target class instance to inspect and process
        """
        if target.is_group:
            self.promote_inner_classes(target)

        repeat = False
        for attr in target.attrs.copy():
            if attr.is_group:
                repeat = True
                self.process_attribute(target, attr)

        if repeat:
            self.process(target)

    def promote_inner_classes(self, target: Class) -> None:
        """Promote the inner classes of a group to root classes.

        All the classes that use the group share them, instead of
        getting their own copies. The ones without any content of their
        own stay, their base type replaces them later.

        Args:
            target: The group class instance
        """
        for inner in target.inner.copy():
            if not (
                inner.attrs
                or inner.mixed
                or any(x.type.datatype == DataType.ANY_TYPE for x in inner.extensions)
            ):
                continue

            types = list(ClassUtils.find_forward_types(target, inner.qname))
            UnnestInnerClasses.update_inner_class(inner)
            UnnestInnerClasses.update_types(types, inner)
            self.container.add(inner)

    def process_attribute(self, target: Class, attr: Attr) -> None:
        """Process a group/attributeGroup attr.

        Steps:
            1. Find the source class by the attr type and tag
            2. If the attr is circular reference, remove the attr
            3. Otherwise, copy all source attrs to the target class

        Args:
            target: The target class instance
            attr: The group attr to flatten

        Raises:
            AnalyzerValueError: if source class is not found.
        """
        qname = attr.types[0].qname  # group attributes have one type only.
        source = self.container.find(qname, condition=lambda x: x.tag == attr.tag)

        if not source:
            raise CodegenError("Unknown group reference", tag=attr.tag, qname=qname)

        if source is target:
            ClassUtils.remove_attribute(target, attr)
        else:
            ClassUtils.copy_group_attributes(source, target, attr)
