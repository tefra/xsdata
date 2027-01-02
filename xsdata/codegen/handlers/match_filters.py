from collections import defaultdict

from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.mixins import ContainerHandlerInterface
from xsdata.codegen.models import Class
from xsdata.models.config import FilterAction, FilterType
from xsdata.utils import text


class MatchFilters(ContainerHandlerInterface):
    """Set the action of the classes that match the filters of the config.

    The names are from the schema, so this runs before any class is
    flattened, renamed or moved out of its outer class.
    """

    __slots__ = ()

    def run(self) -> None:
        """Match every filter, the other actions win over include in any order.

        Raises:
            CodegenError: If a filter matches nothing, or if a class is both
                excluded and ignored.
        """
        names: dict[str, list[Class]] = defaultdict(list)
        namespaces: dict[str, list[Class]] = defaultdict(list)
        for obj in self.container:
            namespaces[obj.target_namespace or ""].append(obj)
            if obj.is_complex_type:
                names[obj.name].append(obj)
                names[obj.qname].append(obj)

        for item in self.container.config.filters.filter:
            classes = names if item.type is FilterType.CLASS else namespaces
            if item.name not in classes:
                slug = text.alnum(item.name)
                similar = [name for name in classes if text.alnum(name) == slug]
                hint = f", did you mean {' or '.join(similar)}?" if similar else ""
                raise CodegenError(
                    f"Unknown {item.type.value} in the filters{hint}", name=item.name
                )

            for obj in classes[item.name]:
                if not obj.is_filtered:
                    obj.action = item.action
                elif item.action not in (FilterAction.INCLUDE, obj.action):
                    raise CodegenError(
                        "The filters exclude and ignore the same class", type=obj.qname
                    )
