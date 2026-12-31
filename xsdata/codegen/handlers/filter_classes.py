from xsdata.codegen.mixins import ContainerHandlerInterface
from xsdata.codegen.models import Class
from xsdata.logger import logger


class FilterClasses(ContainerHandlerInterface):
    """Filter classes for code generation based on the configuration strategy."""

    __slots__ = ()

    def run(self) -> None:
        """Main entrypoint to filter the class container.

        In order for a class to be considered global it has
        to be derived from an element, complexType, a binding
        operation or message

        If no global types exist, all classes will be generated.
        """
        classes = self.filter_all_globals()
        if classes:
            self.container.set(classes)
        else:
            logger.warning("No global types exist, will generate all types.")

    def filter_all_globals(self) -> list[Class]:
        """Filter all globals and any referenced types.

        This filter is trying to remove unused simple
        types, and the inner classes of unused groups.

        Returns:
            The list of classes for generation.
        """
        unused = {obj.ref: obj for obj in self.container}
        pending = [
            obj.ref
            for obj in self.container
            if obj.is_complex_type and not obj.local_type
        ]
        while pending:
            obj = unused.pop(pending.pop(), None)
            if obj:
                pending.extend(obj.references)

        return [obj for obj in self.container if obj.ref not in unused]
