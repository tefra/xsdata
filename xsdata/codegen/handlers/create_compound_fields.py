from collections import Counter
from itertools import takewhile

from xsdata.codegen.mixins import ContainerInterface, RelativeHandlerInterface
from xsdata.codegen.models import (
    Attr,
    Class,
    Restrictions,
    get_restriction_choice,
    get_restriction_sequence,
)
from xsdata.codegen.utils import ClassUtils
from xsdata.formats.dataclass.models.elements import XmlType
from xsdata.models.enums import Tag
from xsdata.utils import collections
from xsdata.utils.collections import group_by

ALL = "a"
GROUP = "g"
SEQUENCE = "s"
CHOICE = "c"


class CreateCompoundFields(RelativeHandlerInterface):
    """Process attrs that belong in the same choice.

    Args:
        container: The class container instance

    Attributes:
        config: The compound fields configuration
    """

    __slots__ = "config"

    def __init__(self, container: ContainerInterface):
        """Initialize the class."""
        super().__init__(container)
        self.config = container.config.output.compound_fields

    def process(self, target: Class) -> None:
        """Process the attrs of class that belong in the same choice.

        If the compound fields configuration is enabled replace the
        attrs with a compound attr, otherwise recalculate the min
        occurs restriction for each of them.

        Args:
            target: The target class instance
        """
        if self.config.enabled:
            self.group_sequences(target)

        groups = group_by(target.attrs, get_restriction_choice)
        for choice, attrs in groups.items():
            if choice and len(attrs) > 1:
                if self.config.enabled:
                    self.group_fields(target, attrs)
                else:
                    self.calculate_choice_min_occurs(attrs)

    def group_sequences(self, target: Class) -> None:
        """Group the attrs of the repeating sequences with complex repetitions.

        Args:
            target: The target class instance
        """
        choices = group_by(target.attrs, get_restriction_choice)
        sequences = group_by(target.attrs, get_restriction_sequence)
        for sequence, attrs in sequences.items():
            if sequence and len(attrs) > 1 and self.is_complex_sequence(attrs, choices):
                for attr in attrs:
                    attr.restrictions.choice = -sequence

                self.group_fields(target, attrs)

    def is_complex_sequence(self, attrs: list[Attr], choices: dict) -> bool:
        """Return whether a repetition can have more than one value per field.

        The fields are rendered in parallel, one value per repetition,
        e.g. (a{2},b){1,3} or (a,(b|(c,b))){1,3} would lose their order.
        So would (a?,b?){1,3}, any repetition can skip any of the fields.

        Args:
            attrs: The attrs that belong in the same repeating sequence
            choices: All the class attrs grouped by their choice

        Returns:
            The bool result.
        """
        repetitions = 1
        for _name, index, _mi, ma in attrs[0].restrictions.path:
            repetitions *= ma
            if index == attrs[0].restrictions.sequence:
                break

        result = repetitions > 1 and self.is_optional_sequence(attrs)
        for choice, group in group_by(attrs, get_restriction_choice).items():
            if choice and len(group) < len(choices[choice]):
                # The choice includes more than the sequence
                return False

            if choice and len(group) > 1:
                _, max_occurs = self.calculate_occurs(group)
            else:
                max_occurs = max(x.restrictions.max_occurs or 1 for x in group)

            result = result or max_occurs > repetitions

        return result

    @classmethod
    def is_optional_sequence(cls, attrs: list[Attr]) -> bool:
        """Return whether a repetition consists of many parts, all optional.

        The attrs that can only be skipped together are a single part,
        e.g. ((a,b)?){1,3} doesn't lose its order.

        Args:
            attrs: The attrs that belong in the same repeating sequence

        Returns:
            The bool result.
        """
        parts = set()
        for attr in attrs:
            part = cls.find_optional_part(attr)
            if part is None:
                return False

            parts.add(attr.restrictions.choice or part)

        return len(parts) > 1

    @classmethod
    def find_optional_part(cls, attr: Attr) -> int | None:
        """Find the innermost optional part of the sequence with the attr.

        The attr min occurs can't tell, it's also zero when the sequence
        itself is optional or the attr has substitutions.

        Args:
            attr: An attr that belongs in a repeating sequence

        Returns:
            The id of the attr or the container, None if it's required.
        """
        if attr.restrictions.own_min_occurs == 0:
            return id(attr)

        sequence = attr.restrictions.sequence
        inner = takewhile(lambda x: x[1] != sequence, reversed(attr.restrictions.path))
        return next((index for _name, index, mi, _ma in inner if mi == 0), None)

    @classmethod
    def calculate_choice_min_occurs(cls, attrs: list[Attr]):
        """Calculate the min occurs restriction of the attrs.

        If that attr has a path that includes a xs:choice
        with min occurs less than 1, update the attr min
        occurs restriction to zero, effectively marking
        it as optional.

        Args:
            attrs: A list of attrs that belong in the same xs:choice.
        """
        for attr in attrs:
            for path in attr.restrictions.path:
                name, _index, mi, _ma = path
                if name == CHOICE and mi <= 1:
                    attr.restrictions.min_occurs = 0

    @classmethod
    def update_counters(cls, attr: Attr, counters: dict):
        """Update the counters dictionary with the attr min/max restrictions.

        This method builds a nested counters mapping per path.

        Example:
            {
                "min": [0, 1, 2]
                "max": [3, 4, 5],
                ("c", 1, 0, 1): {
                    "min": [6, 7, 8],
                    "max": [9, 10, 11],
                    ("g", 2, 0, 1): { ... }
                }
            }

        Args:
            attr: The source attr instance
            counters: The nested counters instance to update
        """
        choice = attr.restrictions.choice
        for branch in attr.restrictions.branches or [attr.restrictions]:
            started = False
            current = counters
            for path in branch.path:
                name, index, mi, _ma = path
                if not started and name != CHOICE and index != choice:
                    continue

                started = True
                if path not in current:
                    current[path] = {"min": [], "max": []}
                current = current[path]

                if mi <= 1:
                    branch.min_occurs = 0

            current["min"].append(branch.min_occurs)
            current["max"].append(branch.max_occurs)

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

        min_occurs, max_occurs = self.calculate_occurs(attrs)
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

    def calculate_occurs(self, attrs: list[Attr]) -> tuple[int, int]:
        """Calculate the min/max occurrences for the compound attr.

        Args:
            attrs: A list of attrs that belong to the same choice

        Returns:
            The min and max occurrences.
        """
        counters: dict = {"min": [], "max": []}
        for attr in attrs:
            self.update_counters(attr, counters)

        choice = attrs[0].restrictions.choice
        assert choice is not None

        min_occurs, max_occurs = self.sum_counters(counters)
        return sum(min_occurs), max(max_occurs) if choice > 0 else sum(max_occurs)

    def sum_counters(self, counters: dict) -> tuple[list[int], list[int]]:
        """Sum the min/max occurrences for the compound attr.

        Args:
            counters: The counters map of all the choice attrs
        """
        min_occurs = counters.pop("min", [])
        max_occurs = counters.pop("max", [])

        for path, counter in counters.items():
            mi, ma = self.sum_counters(counter)

            if path[0] == "c":
                min_occurs.append(min(mi))
                max_occurs.append(max(ma))
            else:
                min_occurs.append(sum(mi))
                max_occurs.append(sum(ma))

        return min_occurs, max_occurs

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
