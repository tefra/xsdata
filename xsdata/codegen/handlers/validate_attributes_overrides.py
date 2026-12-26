import sys

from xsdata.codegen.mixins import RelativeHandlerInterface
from xsdata.codegen.models import Attr, Class, get_slug
from xsdata.codegen.utils import ClassUtils
from xsdata.logger import logger
from xsdata.utils import collections


class ValidateAttributesOverrides(RelativeHandlerInterface):
    """Validate override and restricted attributes."""

    __slots__ = ()

    def process(self, target: Class) -> None:
        """Process entrypoint for classes.

        - Validate override attrs
        - Add restricted attrs

        Args:
            target: The target class instance
        """
        base_attrs_map = self.base_attrs_map(target)
        # We need the original class attrs before validation, in order to
        # prohibit the rest of the parent attrs later...
        explicit_attrs = {
            attr.slug for attr in target.attrs if attr.can_be_restricted()
        }
        self.merge_mixed_choices(target, base_attrs_map)
        self.validate_attrs(target, base_attrs_map)
        if target.is_restricted:
            self.prohibit_parent_attrs(target, explicit_attrs, base_attrs_map)

    def merge_mixed_choices(
        self, target: Class, base_attrs_map: dict[str, list[Attr]]
    ) -> None:
        """Prepend the parent choices to the mixed attrs with additional choices.

        Args:
            target: The target class instance
            base_attrs_map: A mapping of qualified names to lists of parent attrs
        """
        for attr in target.attrs:
            base_attrs = base_attrs_map.get(attr.slug)
            if not attr.mixed or not base_attrs:
                continue

            base_attr = base_attrs[0]
            if not base_attr.mixed or not self.adds_choices(attr, base_attr):
                continue

            assert base_attr.parent is not None
            source = self.container.find(base_attr.parent)
            assert source is not None

            keys = {choice.key for choice in attr.choices}
            choices = []
            for choice in base_attr.choices:
                if choice.key not in keys:
                    clone = choice.clone()
                    ClassUtils.copy_inner_classes(source, target, clone)
                    choices.append(clone)

            attr.choices = choices + attr.choices

    @classmethod
    def adds_choices(cls, child_attr: Attr, parent_attr: Attr) -> bool:
        """Return whether the child attr has choices the parent attr doesn't."""
        parent_keys = {choice.key for choice in parent_attr.choices}
        return any(choice.key not in parent_keys for choice in child_attr.choices)

    @classmethod
    def prohibit_parent_attrs(
        cls,
        target: Class,
        explicit_attrs: set[str],
        base_attrs_map: dict[str, list[Attr]],
    ):
        """Prepend prohibited parent attrs to the target class.

        Prepend the parent prohibited attrs and reset their
        types and default values in order to avoid conflicts
        later.

        Args:
            target: The target class instance
            explicit_attrs: The list of explicit attrs in the class
            base_attrs_map: A mapping of qualified names to lists of parent attrs

        """
        for slug, attrs in reversed(base_attrs_map.items()):
            attr = attrs[0]
            if attr.can_be_restricted() and slug not in explicit_attrs:
                attr_restricted = attr.clone()
                attr_restricted.restrictions.max_occurs = 0
                attr_restricted.default = None
                attr_restricted.types.clear()
                target.attrs.insert(0, attr_restricted)

    def validate_attrs(
        self, target: Class, base_attrs_map: dict[str, list[Attr]]
    ) -> None:
        """Validate overriding attrs.

        Cases:
            - Overriding attr, either remove it or update parent attr
            - Duplicate names, resolve conflicts
            - Remove prohibited attrs.


        Args:
            target: The target class instance
            base_attrs_map: A mapping of qualified names to lists of parent attrs
        """
        for attr in target.attrs.copy():
            base_attrs = base_attrs_map.get(attr.slug)

            if base_attrs:
                base_attr = base_attrs[0]
                if self.overrides(attr, base_attr):
                    if self.breaks_order(target, attr, base_attrs_map):
                        attr.restrictions.min_occurs = base_attr.restrictions.min_occurs

                    self.validate_override(target, attr, base_attr)
                else:
                    self.resolve_conflict(attr, base_attr)
            elif attr.is_prohibited:
                self.remove_attribute(target, attr)

    def breaks_order(
        self,
        target: Class,
        attr: Attr,
        base_attrs_map: dict[str, list[Attr]],
    ) -> bool:
        """Return whether overriding a choice of a compound field breaks the order.

        The fields of the parent come first, the override would move after
        the elements that follow the compound field.

        Args:
            target: The target class instance
            attr: The attr that overrides one of the parent choices
            base_attrs_map: A mapping of qualified names to lists of parent attrs

        Returns:
            The bool result.
        """
        choice = base_attrs_map[attr.slug][0].restrictions.choice
        if (
            choice is None
            or not target.is_restricted
            or not self.container.config.output.compound_fields.enabled
        ):
            return False

        choices = {
            slug: attrs[0].restrictions.choice
            for slug, attrs in base_attrs_map.items()
            if not attrs[0].is_attribute
        }
        if list(choices.values()).count(choice) == 1:
            return False

        pos = target.attrs.index(attr)
        return any(
            choices.get(sibling.slug, choice) != choice
            for sibling in target.attrs[pos + 1 :]
        )

    @classmethod
    def overrides(cls, a: Attr, b: Attr) -> bool:
        """Override attrs must belong to the same xml type and namespace.

        Args:
            a: The first attr
            b: The second attr

        Returns:
            The bool result.
        """
        return a.xml_type == b.xml_type and a.namespace == b.namespace

    def base_attrs_map(self, target: Class) -> dict[str, list[Attr]]:
        """Create a mapping of qualified names to lists of parent attrs.

        Args:
            target: The target class instance

        Returns:
            A mapping of qualified names to lists of parent attrs.
        """
        base_attrs = self.base_attrs(target)
        return collections.group_by(base_attrs, key=get_slug)

    def validate_override(
        self, target: Class, child_attr: Attr, parent_attr: Attr
    ) -> None:
        """Validate the override will not break mypy type checking.

        - Ignore wildcard attrs.
        - If child is a list and parent isn't convert parent to list
        - If restrictions are the same we can safely remove override attr,
          unless its type is narrower

        Args:
            target: The target class instance
            child_attr: The child attr
            parent_attr: The parent attr
        """
        if parent_attr.is_any_type and not child_attr.is_any_type:
            return

        if (
            child_attr.is_list
            and not parent_attr.is_list
            and not parent_attr.is_prohibited
        ) or (
            not child_attr.is_list
            and not child_attr.is_prohibited
            and parent_attr.is_list
        ):
            # Hack much??? idk but Optional[str] can't override List[str]
            msg = "Converting {} field `{}::{}` to a list to match {} class `{}`"
            assert parent_attr.parent is not None

            if child_attr.is_list:
                parent_attr.restrictions.max_occurs = sys.maxsize
                log_message = msg.format(
                    "parent",
                    parent_attr.parent,
                    parent_attr.name,
                    "child",
                    target.qname,
                )
            else:
                child_attr.restrictions.max_occurs = parent_attr.restrictions.max_occurs
                log_message = msg.format(
                    "child",
                    target.name,
                    child_attr.name,
                    "parent",
                    parent_attr.parent,
                )
            logger.warning(log_message)

        if (
            child_attr.default == parent_attr.default
            and _bool_eq(child_attr.fixed, parent_attr.fixed)
            and _bool_eq(child_attr.mixed, parent_attr.mixed)
            and _bool_eq(child_attr.is_tokens, parent_attr.is_tokens)
            and _bool_eq(child_attr.is_nillable, parent_attr.is_nillable)
            and _bool_eq(child_attr.accepts_none, parent_attr.accepts_none)
            and _bool_eq(child_attr.is_prohibited, parent_attr.is_prohibited)
            and _bool_eq(child_attr.is_optional, parent_attr.is_optional)
            and not (child_attr.mixed and self.adds_choices(child_attr, parent_attr))
            and not self.narrows_override(child_attr, parent_attr)
        ):
            self.remove_attribute(target, child_attr)

    def narrows_override(self, child_attr: Attr, parent_attr: Attr) -> bool:
        """Return whether the child attr can override the parent with a narrower type.

        Lists can't, and neither can the attrs that may end up in a compound list.
        The parent may also become a wrapper field, but never the narrower attr.

        Args:
            child_attr: The child attr
            parent_attr: The parent attr

        Returns:
            The bool result.
        """
        output = self.container.config.output
        may_be_list = parent_attr.is_list or (
            output.compound_fields.enabled
            and parent_attr.restrictions.choice is not None
        )
        return (
            not output.wrapper_fields
            and (self.is_covariant or not may_be_list)
            and self.narrows(child_attr, parent_attr)
        )

    @classmethod
    def remove_attribute(cls, target: Class, attr: Attr):
        """Safely remove attr.

        The search is done with the reference id for safety,
        of removing attrs with same name. If the attr has
        a forward reference, the inner class will also be removed
        if it's unused!

        Args:
            target: The target class instance
            attr: The attr to remove

        """
        ClassUtils.remove_attribute(target, attr)
        ClassUtils.clean_inner_classes(target)

    @classmethod
    def resolve_conflict(cls, child_attr: Attr, parent_attr: Attr):
        """Rename the child or parent attr.

        Args:
            child_attr: The child attr instance
            parent_attr: The  parent attr instance
        """
        ClassUtils.rename_attribute_by_preference(child_attr, parent_attr)


def _bool_eq(a: bool | None, b: bool | None) -> bool:
    return bool(a) is bool(b)
