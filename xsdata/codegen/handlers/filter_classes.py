from collections import defaultdict

from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.mixins import ContainerHandlerInterface
from xsdata.codegen.models import Class
from xsdata.logger import logger
from xsdata.models.config import FilterAction
from xsdata.models.enums import Tag


class FilterClasses(ContainerHandlerInterface):
    """Filter classes for code generation based on the configuration strategy."""

    __slots__ = ()

    def run(self) -> None:
        """Main entrypoint to filter the class container.

        In order for a class to be considered global it has
        to be derived from an element, complexType, a binding
        operation or message

        If no global types exist, all classes will be generated.

        Raises:
            CodegenError: If the filters of the config leave no classes.
        """
        classes = self.filter_all_globals()
        if classes:
            self.container.set(classes)
        elif self.container.config.filters.filter:
            raise CodegenError("The filters leave no classes to generate")
        else:
            logger.warning("No global types exist, will generate all types.")

    def filter_all_globals(self) -> list[Class]:
        """Filter all globals and any referenced types.

        This filter is trying to remove unused simple
        types, and the inner classes of unused groups.

        If the config includes some classes, start from those. Their
        subclasses stay too, a document can name them in an xsi:type.

        Returns:
            The list of classes for generation.
        """
        unused = {obj.ref: obj for obj in self.container}
        kept = [
            obj
            for obj in self.container
            if obj.is_complex_type and not obj.local_type and not obj.is_filtered
        ]
        subclasses = defaultdict(list)
        for child in kept:
            sources = [child] if child.tag == Tag.COMPLEX_TYPE else []
            for source in sources:
                for extension in source.extensions:
                    ref = extension.type.reference
                    subclasses[ref].append(child.ref)
                    # Look for the next base, this one may not be generated
                    if ref in unused and unused[ref].is_filtered:
                        sources.append(unused[ref])

        filters = self.container.config.filters.filter
        everything = all(x.action is not FilterAction.INCLUDE for x in filters)
        pending = [
            obj.ref for obj in kept if everything or obj.action is FilterAction.INCLUDE
        ]
        while pending:
            obj = unused.pop(pending.pop(), None)
            if obj:
                pending.extend(obj.references)
                pending.extend(subclasses[obj.ref])

        return [obj for obj in self.container if obj.ref not in unused]
