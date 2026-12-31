from itertools import product

from xsdata.codegen.mixins import HandlerInterface
from xsdata.codegen.models import Attr, Class
from xsdata.codegen.paths import is_before, is_exclusive
from xsdata.codegen.utils import ClassUtils
from xsdata.utils import collections


class MergeAttributes(HandlerInterface):
    """Merge same type attr and their restrictions."""

    __slots__ = ()

    @classmethod
    def process(cls, target: Class):
        """Detect and process duplicate attributes.

        Cases:
            - Enumeration: remove duplicates
            - Otherwise: merge attrs and sort them to fit all their places

        Args:
            target: The target class instance
        """
        if target.is_enumeration:
            cls.filter_duplicate_attrs(target)
        else:
            cls.merge_duplicate_attrs(target)

    @classmethod
    def filter_duplicate_attrs(cls, target: Class):
        """Removes duplicate attrs.

        Args:
            target: The target class instance
        """
        attrs = collections.unique_sequence(target.attrs, key="default")
        target.attrs = attrs

    @classmethod
    def merge_duplicate_attrs(cls, target: Class):
        """Find duplicate attrs and merge them.

        In order for two attrs to be considered duplicates,
        they must have the same name, namespace and tag.

        Args:
            target: The target class instance
        """
        result: dict[Attr, Attr] = {}
        for attr in target.attrs:
            existing = result.setdefault(attr, attr)

            if existing is not attr and attr.is_attribute:
                existing.types.extend(attr.types)
                if existing.default != attr.default:
                    existing.default = None
                    existing.fixed = False
            elif existing is not attr:
                existing.help = existing.help or attr.help

                e_res = existing.restrictions
                a_res = attr.restrictions

                if a_res.sequence is not None and any(
                    is_exclusive(a, b) for a, b in product(e_res.places, a_res.places)
                ):
                    e_res.sequence = a_res.sequence
                e_res.places = e_res.places + a_res.places

                existing.fixed = False
                existing.types.extend(attr.types)

        target.attrs = list(result)
        if any(len(attr.restrictions.places) > 1 for attr in target.attrs):
            target.attrs = cls.sort_attrs(target.attrs)

        ClassUtils.cleanup_class(target)

    @classmethod
    def sort_attrs(cls, attrs: list[Attr]) -> list[Attr]:
        """Sort the attrs in an order that fits all their places.

        e.g. (a,b)|(c,b) needs the order a,c,b. Attrs that have to be both
        before and after each other, like (a,b)|(b,a), stay as they are.

        Args:
            attrs: The unique attrs of a class

        Returns:
            The attrs, moved only if another one has to be before them.
        """
        result = []
        left = attrs.copy()
        while left:
            ready = (x for x in left if not any(cls.is_before(y, x) for y in left))
            result.append(next(ready, left[0]))
            left.remove(result[-1])

        return result

    @classmethod
    def is_before(cls, first: Attr, second: Attr) -> bool:
        """Return whether the first attr is always before the second one."""
        # Start from the last place, it rules out most attrs right away
        places = reversed(first.restrictions.places)
        pairs = list(product(places, second.restrictions.places))
        if any(is_before(b, a) for a, b in pairs):
            return False

        return any(is_before(a, b) for a, b in pairs)
