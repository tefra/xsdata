from collections import Counter
from itertools import product
from typing import TYPE_CHECKING

from xsdata.codegen.mixins import RelativeHandlerInterface
from xsdata.codegen.models import (
    Attr,
    Class,
    Restrictions,
    get_restriction_choice,
    get_restriction_sequence,
)
from xsdata.codegen.paths import (
    Tree,
    build_tree,
    is_mixed,
    is_open,
    occurrences,
    repetitions,
    steps_below,
    steps_until,
)
from xsdata.codegen.utils import ClassUtils
from xsdata.formats.dataclass.models.elements import XmlType
from xsdata.logger import logger
from xsdata.models.enums import Tag
from xsdata.utils import collections
from xsdata.utils.collections import group_by
from xsdata.utils.ids import unique_id

if TYPE_CHECKING:
    from xsdata.codegen.container import ClassContainer


class CreateCompoundFields(RelativeHandlerInterface):
    """Process attrs that belong in the same choice.

    Args:
        container: The class container instance

    Attributes:
        config: The compound fields configuration
        has_warned: Whether the warning about the element order is logged
    """

    __slots__ = ("config", "has_warned")

    def __init__(self, container: "ClassContainer"):
        """Initialize the class."""
        super().__init__(container)
        self.config = container.config.output.compound_fields
        self.has_warned = False

    def process(self, target: Class) -> None:
        """Process the attrs of class that belong in the same choice.

        If the compound fields configuration is enabled replace the
        attrs with a compound attr, otherwise warn once if the order
        of the elements can get lost.

        Args:
            target: The target class instance
        """
        if not self.config.enabled:
            if not self.has_warned and self.is_unordered(target):
                self.has_warned = True
                logger.warning(
                    "Some classes can lose the order of their elements, e.g. %s\n"
                    "Use --compound-fields to keep it.",
                    target.name,
                )
            return

        narrowed = self.pop_narrowed_options(target)
        self.connect_choices(target)
        self.group_sequences(target)
        groups = group_by(target.attrs, get_restriction_choice)
        for choice, attrs in groups.items():
            if choice and len(attrs) > 1:
                self.group_fields(target, attrs)

        if target.is_restricted:
            self.restrict_parent_fields(target, narrowed)
            self.remove_leftover_fields(target)

    def pop_narrowed_options(self, target: Class) -> dict[str, Attr]:
        """Remove the attrs that narrow the type of a parent compound option.

        A required attr that is the only option left keeps its own field.
        Options with inner classes can't be narrowed, the class inherits them.

        Args:
            target: The target class instance

        Returns:
            A mapping of attr keys to the narrower options.
        """
        result: dict[str, Attr] = {}
        if not target.is_restricted or not self.is_covariant:
            return result

        attrs = {attr.key: attr for attr in target.attrs}
        for parent_attr in self.base_attrs(target):
            if parent_attr.tag != Tag.CHOICE:
                continue

            options = [
                option
                for option in parent_attr.choices
                if option.key not in attrs or not attrs[option.key].is_prohibited
            ]
            for option in options:
                attr = attrs.get(option.key)
                if not attr or (len(options) == 1 and not attr.is_optional):
                    continue

                if self.narrows(attr, option):
                    ClassUtils.remove_attribute(target, attr)
                    result[option.key] = self.build_attr_choice(attr)
                elif self.narrows_inner(attr, option, parent_attr):
                    ClassUtils.remove_attribute(target, attr)

        return result

    def narrows_inner(self, attr: Attr, option: Attr, parent_attr: Attr) -> bool:
        """Return whether the attr narrows the base type of an inner class option.

        The options with the same type have inner classes that extend it.

        Args:
            attr: The attr of the restricted class
            option: The option of the parent compound attr
            parent_attr: The parent compound attr

        Returns:
            The bool result.
        """
        if not any(tp.forward for tp in option.types):
            return False

        assert parent_attr.parent is not None
        parent = self.container.first(parent_attr.parent)
        inner = self.container.find_inner(parent, option.types[0])
        return any(
            self.narrows(attr, option.clone(types=[extension.type]))
            for extension in inner.extensions
        )

    def restrict_parent_fields(self, target: Class, narrowed: dict[str, Attr]) -> None:
        """Override the parent compound fields the class has restricted.

        The options that are prohibited, or have their own attr in the
        restricted class are removed. If there are no options left the
        parent field is prohibited. The rest are required as often as in
        the restricted class, with the narrower types.

        Skip the parent fields that can't be overridden:
            - Lists, mypy only accepts fewer types for tuples and sequences
            - Options with inner classes, the child would need its own copies

        Args:
            target: The target class instance
            narrowed: The options with a narrower type in the restricted class
        """
        names = {attr.slug for attr in target.attrs}
        own = {x.key for attr in target.attrs for x in (attr, *attr.choices)}
        for attr in self.base_attrs(target):
            if attr.slug in names:
                continue

            names.add(attr.slug)
            if attr.tag != Tag.CHOICE or attr.is_prohibited:
                continue

            clone = attr.clone()
            clone.choices = [
                narrowed.get(x.key, x) for x in clone.choices if x.key not in own
            ]
            places = [p for x in clone.choices for p in target.content.get(x.key, ())]
            if places:
                min_occurs, _ = occurrences(self.build_tree(target), places)
                clone.restrictions.min_occurs = min_occurs
                clone.accepts_none = (
                    target.accepts_nil
                    and min_occurs == attr.restrictions.max_occurs == 1
                )

            is_unchanged = (
                len(clone.choices) == len(attr.choices)
                and clone.is_optional == attr.is_optional
                and not any(x.key in narrowed for x in clone.choices)
            )
            if not clone.choices:
                clone.restrictions.max_occurs = 0
            elif (
                is_unchanged
                or (attr.is_list and not self.is_covariant)
                or any(tp.forward for x in clone.choices for tp in x.types)
            ):
                continue

            target.attrs.insert(0, clone)

    def remove_leftover_fields(self, target: Class) -> None:
        """Remove the prohibited attrs the parent only has as compound options.

        Args:
            target: The target class instance
        """
        names = {attr.slug for attr in self.base_attrs(target)}
        target.attrs = [
            attr
            for attr in target.attrs
            if not attr.is_prohibited or attr.slug in names
        ]

    @classmethod
    def is_unordered(cls, target: Class) -> bool:
        """Return whether the fields lose the order without a compound field."""
        repeated = [
            x for x in target.attrs if x.is_list or len(x.restrictions.places) > 1
        ]
        return any(
            attr is not other
            and is_mixed(attr.restrictions.places, other.restrictions.places)
            for attr, other in product(repeated, target.attrs)
        )

    @classmethod
    def connect_choices(cls, target: Class) -> None:
        """Move the attrs that can come before and after each other to one choice.

        e.g. (a,(a|b)*), where a is also outside the choice.

        Args:
            target: The target class instance
        """
        repeated = [
            x
            for x in target.attrs
            if len(x.restrictions.places) > 1 or is_open(x.restrictions.places)
        ]
        for attr, other in product(repeated, target.attrs):
            first, second = attr.restrictions, other.restrictions
            is_connected = first.choice and first.choice == second.choice
            if not is_connected and is_mixed(first.places, second.places):
                first.choice = second.choice = first.choice or unique_id()

    def group_sequences(self, target: Class) -> None:
        """Group the attrs of the repeating sequences with complex repetitions.

        Args:
            target: The target class instance
        """
        choices = group_by(target.attrs, get_restriction_choice)
        sequences = group_by(target.attrs, get_restriction_sequence)
        for sequence, attrs in sequences.items():
            if (
                sequence
                and len(attrs) > 1
                and self.is_complex_sequence(target, attrs, choices)
            ):
                for attr in attrs:
                    attr.restrictions.choice = -sequence

                self.group_fields(target, attrs)

    def is_complex_sequence(
        self, target: Class, attrs: list[Attr], choices: dict
    ) -> bool:
        """Return whether a repetition can have more than one value per field.

        The fields are rendered in parallel, one value per repetition,
        e.g. (a{2},b){1,3} or (a,(b|(c,b))){1,3} would lose their order.
        So would (a,b?){1,3}, any repetition can skip some of the fields.

        Args:
            target: The target class instance
            attrs: The attrs that belong in the same repeating sequence
            choices: All the class attrs grouped by their choice

        Returns:
            The bool result.
        """
        first = attrs[0].restrictions
        repeats = repetitions(steps_until(first.places[0], first.sequence))
        result = repeats > 1 and self.has_optional_parts(attrs)
        for choice, group in group_by(attrs, get_restriction_choice).items():
            if choice and len(group) < len(choices[choice]):
                # The choice includes more than the sequence
                return False

            parts = [group] if choice else [[attr] for attr in group]
            result = result or any(
                self.calculate_occurs(target, part)[1] > repeats for part in parts
            )

        return result

    @classmethod
    def has_optional_parts(cls, attrs: list[Attr]) -> bool:
        """Return whether a repetition can skip some of its parts.

        The attrs that can only be skipped together are a single part,
        e.g. ((a,b)?){1,3} doesn't lose its order, but (a,b?){1,3} does.

        Args:
            attrs: The attrs that belong in the same repeating sequence

        Returns:
            The bool result.
        """
        optional_parts = [cls.find_optional_part(attr) for attr in attrs]
        parts = {
            attr.restrictions.choice or part
            for attr, part in zip(attrs, optional_parts, strict=True)
        }
        return len(parts) > 1 and any(optional_parts)

    @classmethod
    def find_optional_part(cls, attr: Attr) -> int | None:
        """Find the innermost optional part of the sequence with the attr.

        The attr min occurs can't tell, it's also zero when the sequence
        itself is optional or the attr has substitutions.

        Args:
            attr: An attr that belongs in a repeating sequence

        Returns:
            A number for the optional part, None if the attr is required.
        """
        *_, own = attr.restrictions.places[0]
        if own[2] == 0:
            return unique_id()

        inner = steps_below(attr.restrictions.places[0], attr.restrictions.sequence)
        return next((index for _, index, mi, _ in reversed(inner) if mi == 0), None)

    def group_fields(self, target: Class, attrs: list[Attr]) -> None:
        """Group attributes into a new compound field.

        Args:
            target: The target class instance
            attrs: A list of attrs that belong to the same choice
        """
        pos = target.attrs.index(attrs[0])
        choice = attrs[0].restrictions.choice

        assert choice is not None

        names = []
        substitutions = []
        choices = []

        for attr in attrs:
            ClassUtils.remove_attribute(target, attr)
            names.append(attr.local_name)
            substitutions.append(attr.substitution)

            choices.append(self.build_attr_choice(attr))

        min_occurs, max_occurs = self.calculate_occurs(target, attrs)
        name = self.choose_name(target, names, list(filter(None, substitutions)))

        sequence = self.find_shared_sequence(target, attrs) if choice > 0 else None

        compound_attr = Attr(
            name=name,
            index=0,
            types=[],
            tag=Tag.CHOICE,
            restrictions=Restrictions(
                min_occurs=min_occurs,
                max_occurs=max_occurs,
                sequence=sequence,
            ),
            choices=choices,
            accepts_none=target.accepts_nil and min_occurs == max_occurs == 1,
        )
        target.attrs.insert(pos, compound_attr)

    @classmethod
    def find_shared_sequence(cls, target: Class, attrs: list[Attr]) -> int | None:
        """Find the repeating sequence the choice shares with the other attrs.

        Args:
            target: The target class instance, without the choice attrs
            attrs: A list of attrs that belong to the same choice

        Returns:
            The sequence number or None if the choice doesn't have to be
            rendered in parallel with the other attrs.
        """
        sequences = {attr.restrictions.sequence for attr in attrs}
        siblings = {attr.restrictions.sequence for attr in target.attrs}
        shared = sequences & siblings
        return shared.pop() if len(sequences) == len(shared) == 1 else None

    @classmethod
    def calculate_occurs(cls, target: Class, attrs: list[Attr]) -> tuple[int, int]:
        """Calculate the min/max occurrences for the compound attr.

        Args:
            target: The target class instance
            attrs: A list of attrs that belong to the same choice

        Returns:
            The min and max occurrences.
        """
        places = [place for attr in attrs for place in attr.restrictions.places]
        if places:
            return occurrences(cls.build_tree(target), places)

        # The mapper didn't provide any places
        return (
            sum(attr.restrictions.min_occurs or 0 for attr in attrs),
            max(attr.restrictions.max_occurs or 0 for attr in attrs),
        )

    @classmethod
    def build_tree(cls, target: Class) -> Tree:
        """Return the tree with all the elements in the class content."""
        return build_tree([x for places in target.content.values() for x in places])

    def choose_name(
        self,
        target: Class,
        names: list[str],
        substitutions: list[str],
    ) -> str:
        """Choose a name for the compound attr.

        If the attrs were placed in the same choice because of a single
        substitution group and the configuration `use_substitution_groups`
        is enabled, the group name will be used for the compound attr.

        Otherwise, the name will be the concatenation of the names of the
        attrs, if the length of the attrs is less than the `max_name_parts`
        config and the `force_default_name` is false,
        e.g. `hat_Or_bat_Or_bar`

        Otherwise, the name will the default from the config,
        e.g. `choice`

        If there are any name collisions with other class attrs, the system
        will add an integer suffix till the name is unique in the class
        e.g. `choice_1`, `choice_2`, `choice_3`

        Args:
            target: The target class
            names: The list of the attr names
            substitutions: The list of the substitution group names of the attrs
        """
        if self.config.use_substitution_groups and len(names) == len(substitutions):
            names = substitutions

        names = collections.unique_sequence(names)
        if self.config.force_default_name or len(names) > self.config.max_name_parts:
            name = self.config.default_name
        else:
            name = "_Or_".join(names)

        reserved = self.build_reserved_names(target, names)
        return ClassUtils.unique_name(name, reserved)

    def build_reserved_names(self, target: Class, names: list[str]) -> set[str]:
        """Build a set of reserved attr names.

        The method will also check parent attrs.

        Args:
            target: The target class instance
            names: The potential names for the compound attr
        """
        names_counter = Counter(names)
        all_attrs = self.base_attrs(target)
        all_attrs.extend(target.attrs)

        return {
            attr.slug
            for attr in all_attrs
            if attr.xml_type != XmlType.ELEMENTS
            or Counter([x.local_name for x in attr.choices]) != names_counter
        }

    @classmethod
    def build_attr_choice(cls, attr: Attr) -> Attr:
        """Build the choice attr from a normal attr.

        Steps:
            - Clone the original attr restrictions
            - Reset the min/max occurs
            - Remove the sequence reference
            - Build the new attr and maintain the basic attributes

        Args:
            attr: The source attr instance to use

        Returns:
            The new choice attr for the compound attr.
        """
        restrictions = attr.restrictions.clone(min_occurs=0, sequence=None)

        return Attr(
            name=attr.name,
            local_name=attr.local_name,
            namespace=attr.namespace,
            default=attr.default,
            types=[x.clone() for x in attr.types],
            tag=attr.tag,
            help=attr.help,
            restrictions=restrictions,
        )
