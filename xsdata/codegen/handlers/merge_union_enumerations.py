from xsdata.codegen.mixins import HandlerInterface
from xsdata.codegen.models import Class
from xsdata.models.enums import Tag


class MergeUnionEnumerations(HandlerInterface):
    """Merge the anonymous enumerations of a union into one."""

    __slots__ = ()

    def process(self, target: Class) -> None:
        """Merge the union enumerations with the same name.

        Args:
            target: The target class instance to inspect and process
        """
        enumerations: dict[str, Class] = {}
        for inner in target.inner.copy():
            if inner.container not in (Tag.UNION, Tag.LIST) or not inner.is_enumeration:
                continue

            first = enumerations.setdefault(inner.qname, inner)
            if first is not inner:
                values = {attr.default for attr in first.attrs}
                first.attrs.extend(x for x in inner.attrs if x.default not in values)
                first.extensions.extend(inner.extensions)
                target.inner = [x for x in target.inner if x is not inner]
