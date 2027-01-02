from __future__ import annotations

import inspect
import itertools
import operator
import sys
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from enum import Enum
from typing import Any

from xsdata.formats.converter import converter
from xsdata.models.enums import NamespaceType
from xsdata.utils import collections
from xsdata.utils.namespaces import build_qname, target_uri


class XmlType:
    """Xml node types."""

    TEXT = sys.intern("Text")
    ELEMENT = sys.intern("Element")
    ELEMENTS = sys.intern("Elements")
    WILDCARD = sys.intern("Wildcard")
    ATTRIBUTE = sys.intern("Attribute")
    ATTRIBUTES = sys.intern("Attributes")
    IGNORE = sys.intern("Ignore")


class MetaMixin:
    """Use this mixin for unit tests only!!!"""

    __slots__: tuple[str, ...] = ()

    def __eq__(self, other: Any) -> bool:
        """Implement equality operator."""
        return tuple(self) == tuple(other)

    def __iter__(self) -> Iterator:
        """Implement iteration."""
        for name in self.__slots__:
            if not name.startswith("_"):
                yield getattr(self, name)

    def __repr__(self) -> str:
        """Implement representation."""
        params = (
            f"{name}={getattr(self, name)!r}"
            for name in self.__slots__
            if not name.startswith("_")
        )
        return f"{self.__class__.__qualname__}({', '.join(params)})"


def default_namespace(namespaces: Sequence[str]) -> str | None:
    """Return the first valid namespace uri or None.

    Args:
        namespaces: A list of namespace options which may include
            valid uri(s) or a placeholder e.g. ##any, ##other,
            ##targetNamespace, ##local

    Returns:
        A namespace uri or None if there isn't any.
    """
    for namespace in namespaces:
        if namespace and not namespace.startswith("#"):
            return namespace

    return None


class XmlVar(MetaMixin):
    """Class field binding metadata.

    Args:
        index: Position index of the variable
        name: Name of the variable
        local_name: Local name of the variable
        wrapper: The element wrapper name
        types: Supported types for the variable
        clazz: Target class type
        init: Indicates if the field should be included in the constructor
        mixed: Indicates if the field supports mixed content type values.
        factory: Callable factory for lists
        tokens_factory: Callable factory for tokens
        format: Information about the value format
        any_type: Indicates if the field supports dynamic value types
        process_contents: Information about processing contents
        required: Indicates if the field is mandatory
        nillable: Indicates if the field supports nillable content
        sequence: Specifies rendering values in sequential mode
        default: Default value or factory for the field
        empty_value: The text value of an element with empty content
        xml_type: Type of the XML field (element, attribute, etc.)
        namespaces: List of supported namespaces
        elements: Mapping of qualified name-repeatable elements
        wildcards: List of repeatable wildcards
        id: Indicates if the value, or the text of a compound field, is an xs:ID
        idref: Same as id, for xs:IDREF and xs:IDREFS

    Attributes:
        qname: Namespace-qualified name of the variable
        wrapper_qname: Namespace-qualified name of the variable wrapper
        tokens: Indicates if the field has associated tokens
        list_element: Indicates if the field is a list or tuple element
        namespace_matches: Matching namespaces information
        is_clazz_union: Indicates if the field is a union of multiple types
        is_text: Indicates if the field represents text content
        is_element: Indicates if the field represents an XML element
        is_elements: Indicates if the field represents a sequence of XML elements
        is_wildcard: Indicates if the field represents a wildcard
        is_attribute: Indicates if the field represents an XML attribute
        is_attributes: Indicates if the field represents a sequence of XML attributes
    """

    __slots__ = (
        # Lazy caches
        "_choices_by_type",
        "any_type",
        "clazz",
        "default",
        "elements",
        "empty_value",
        "factory",
        "format",
        "id",
        "idref",
        "index",
        "init",
        "is_attribute",
        "is_attributes",
        "is_clazz_union",
        "is_element",
        "is_elements",
        "is_text",
        "is_wildcard",
        "list_element",
        "local_name",
        "mixed",
        "name",
        "namespace_matches",
        "namespaces",
        "nillable",
        "process_contents",
        # Calculated
        "qname",
        "required",
        "sequence",
        "tokens",
        "tokens_factory",
        "types",
        "wildcards",
        "wrapper",
        "wrapper_qname",
    )

    _choices_by_type: dict[type, XmlVar]

    def __init__(
        self,
        index: int,
        name: str,
        local_name: str,
        wrapper: str | None,
        types: Sequence[type],
        clazz: type | None,
        init: bool,
        mixed: bool,
        factory: Callable | None,
        tokens_factory: Callable | None,
        format: str | None,
        any_type: bool,
        process_contents: str,
        required: bool,
        nillable: bool,
        sequence: int | None,
        default: Any,
        empty_value: str | None,
        xml_type: str,
        namespaces: Sequence[str],
        elements: Mapping[str, XmlVar],
        wildcards: Sequence[XmlVar],
        id: bool,
        idref: bool,
    ):
        """Initialize the xml var."""
        self.index = index
        self.name = name
        self.local_name = local_name
        self.wrapper = wrapper
        self.types = types
        self.clazz = clazz
        self.init = init
        self.mixed = mixed
        self.tokens = tokens_factory is not None
        self.format = format
        self.any_type = any_type
        self.process_contents = process_contents
        self.required = required
        self.nillable = nillable
        self.sequence = sequence
        self.list_element = factory in (list, tuple)
        self.default = default
        self.empty_value = empty_value
        self.namespaces = namespaces
        self.elements = elements
        self.wildcards = wildcards
        self.factory = factory
        self.tokens_factory = tokens_factory

        self.namespace_matches: dict[str, bool] | None = None
        self.is_clazz_union = self.clazz and len(types) > 1

        namespace = default_namespace(namespaces)

        self.qname = build_qname(namespace, local_name)
        self.wrapper_qname = None
        if wrapper:
            self.wrapper_qname = build_qname(namespace, wrapper)

        self.is_text = False
        self.is_element = False
        self.is_elements = False
        self.is_wildcard = False
        self.is_attribute = False
        self.is_attributes = False

        self.id = id
        self.idref = idref

        if xml_type == XmlType.ELEMENTS:
            self.is_elements = True
            # Only one of the choices can be plain text
            self.id = any(choice.id for choice in elements.values())
            self.idref = any(choice.idref for choice in elements.values())
        elif xml_type == XmlType.ELEMENT or self.clazz:
            self.is_element = True
        elif xml_type == XmlType.ATTRIBUTE:
            self.is_attribute = True
        elif xml_type == XmlType.ATTRIBUTES:
            self.is_attributes = True
        elif xml_type == XmlType.WILDCARD:
            self.is_wildcard = True
        elif xml_type != XmlType.IGNORE:
            self.is_text = True

    @property
    def element_types(self) -> tuple[type, ...]:
        """Return the unique element types, in declaration order."""
        return tuple(
            dict.fromkeys(
                tp for element in self.elements.values() for tp in element.types
            )
        )

    def find_choice(self, qname: str) -> XmlVar | None:
        """Match and return a choice field by its qualified name.

        Args:
            qname: The qualified name to lookup

        Returns:
            The choice xml var instance or None if there are no matches.
        """
        match = self.elements.get(qname)
        return match or find_by_namespace(self.wildcards, qname)

    def find_value_choice(self, value: Any, is_class: bool) -> XmlVar | None:
        """Match and return a choice field that matches the given value.

        Cases:
            - value is none: look for a nillable choice
            - value is an empty tokens list: look for a nillable tokens choice,
              or the only tokens choice, the list doesn't tell which one it is
            - value is a dataclass: look for exact type or a subclass
            - value is primitive: look for exact type, test value against
              the converter, or look for a base type

        Args:
            value: The value to match its type to one of the choices
            is_class: Whether the value is a binding class

        Returns:
            The choice xml var instance or None if there are no matches.
        """
        is_tokens = collections.is_array(value)
        if value is None or (not value and is_tokens):
            choice = self.find_nillable_choice(is_tokens)
            if choice or not is_tokens:
                return choice

            tokens = [x for x in self.elements.values() if x.tokens]
            return tokens[0] if len(tokens) == 1 else None

        if is_class:
            return self.find_clazz_choice(type(value))

        return self.find_primitive_choice(value, is_tokens)

    def find_type_choice(self, value: Any) -> XmlVar | None:
        """Match and return the choice field with the type of the value.

        The exact type or the base class of a model is first, a choice that
        supports any type is next, before any type conversions.

        Args:
            value: A primitive value, a list of tokens or a model instance

        Returns:
            The choice xml var instance or None if there are no matches.
        """
        is_tokens = collections.is_array(value)
        if is_tokens and not value:
            return None

        tp = type(value[0]) if is_tokens else type(value)
        fallback = None
        for element in self.elements.values():
            if element.tokens == is_tokens:
                if tp in element.types:
                    return element

                if element.any_type and value is not None:
                    fallback = element

        return self.find_clazz_choice(tp) or fallback

    def find_nillable_choice(self, is_tokens: bool) -> XmlVar | None:
        """Find the first nillable choice.

        Args:
            is_tokens: Specify if the choice must support token values

        Returns:
            The choice xml var instance or None if there are no matches.
        """
        return collections.first(
            element
            for element in self.elements.values()
            if element.nillable and is_tokens == element.tokens
        )

    def find_clazz_choice(self, clazz: type) -> XmlVar | None:
        """Find the best matching choice for the given class.

        Best Matches:
            1. The class is explicitly defined in a choice types
            2. The class is a subclass of one of the choice types

        Args:
            clazz: The class type to match

        Returns:
            The choice xml var instance or None if there are no matches.
        """
        try:
            choices_by_type = self._choices_by_type
        except AttributeError:
            choices_by_type = {}
            for element in self.elements.values():
                if element.clazz:
                    for tp in element.types:
                        choices_by_type.setdefault(tp, element)

            self._choices_by_type = choices_by_type

        exact = choices_by_type.get(clazz)
        if exact is not None:
            return exact

        for element in self.elements.values():
            if element.clazz and any(issubclass(clazz, t) for t in element.types):
                return element

        return None

    def find_primitive_choice(self, value: Any, is_tokens: bool) -> XmlVar | None:
        """Match and return a choice field that matches the given primitive value.

        Args:
            value: A primitive value, e.g. str, int, float, enum
            is_tokens: Specify whether it's a tokens value

        Returns:
            The choice xml var instance or None if there are no matches.
        """
        tp = type(value) if not is_tokens else type(value[0])
        fallback = None
        for element in self.elements.values():
            if (element.any_type or element.clazz) or element.tokens != is_tokens:
                continue

            if tp in element.types:
                return element

            # Enum members, e.g. StrEnum, only match their own type
            if issubclass(tp, Enum):
                continue

            if is_tokens and all(converter.test(val, element.types) for val in value):
                return element

            if converter.test(value, element.types):
                return element

            # A subclass, e.g. of XmlDateTime, matches its base type when
            # nothing else does. A bool is an int, but isn't written as one.
            if (
                fallback is None
                and tp is not bool
                and any(issubclass(tp, t) for t in element.types)
            ):
                fallback = element

            # Almost any text is also valid base64, a choice with a format
            # matches a string when nothing else does.
            if (
                fallback is None
                and element.format
                and all(
                    converter.test(val, element.types, format=element.format)
                    for val in (value if is_tokens else (value,))
                )
            ):
                fallback = element

        return fallback

    def is_optional(self, value: Any) -> bool:
        """Verify this var is optional and the value matches the default one.

        Args:
            value: The value to compare against the default one

        Returns:
            The bool result.
        """
        if self.required:
            return False

        if callable(self.default):
            return self.default() == value
        return self.default == value

    def match_namespace(self, qname: str) -> bool:
        """Match the given qname to the wildcard allowed namespaces.

        Args:
            qname: The namespace qualified name of an element

        Returns:
            The bool result.
        """
        if self.namespace_matches is None:
            self.namespace_matches = {}

        matches = self.namespace_matches.get(qname)
        if matches is None:
            matches = self._match_namespace(qname)
            self.namespace_matches[qname] = matches

        return matches

    def _match_namespace(self, qname: str) -> bool:
        uri = target_uri(qname)
        if not self.namespaces and uri is None:
            return True

        for check in self.namespaces:
            if (
                (not check and uri is None)
                or check in (uri, NamespaceType.ANY_NS)
                or (uri and check.startswith("!") and check[1:] != uri)
            ):
                return True

        return False


get_index = operator.attrgetter("index")


class XmlMeta(MetaMixin):
    """Class binding metadata.

    Args:
        clazz: The binding model
        qname: The namespace-qualified name
        target_qname: The target namespace-qualified name
        nillable: Specifies whether this class supports nillable content
        text: A text variable
        choices: A list of compound variables
        elements: A mapping of qualified name to sequence of element variables
        wildcards: A list of wildcard variables
        attributes: A mapping of qualified name to attribute variable
        any_attributes: A list of wildcard variables
        wrappers: a mapping of wrapper names to sequences of wrapped variables
        ignored: The qualified names of the elements the parser skips

    Attributes:
        namespace: The target namespace extracted from the qualified name
        mixed_content: Specifies if the class supports mixed content
    """

    __slots__ = (
        # Lazy caches
        "_all_vars",
        "_attribute_vars",
        "_children",
        "_element_vars",
        "_field_names",
        "_field_owners",
        "_vars_by_name",
        "any_attributes",
        "attributes",
        "choices",
        "clazz",
        "elements",
        "ignored",
        "mixed_content",
        # Calculated
        "namespace",
        "nillable",
        "qname",
        "target_qname",
        "text",
        "wildcards",
        "wrappers",
    )

    _all_vars: tuple[XmlVar, ...]
    _attribute_vars: tuple[XmlVar, ...]
    _children: dict[str, tuple[XmlVar, ...]]
    _element_vars: tuple[XmlVar, ...]
    _field_names: frozenset[str]
    _field_owners: tuple[type, ...]
    _vars_by_name: dict[str, tuple[XmlVar, ...]]

    def __init__(
        self,
        clazz: type,
        qname: str,
        target_qname: str | None,
        nillable: bool,
        text: XmlVar | None,
        choices: Sequence[XmlVar],
        elements: Mapping[str, Sequence[XmlVar]],
        wildcards: Sequence[XmlVar],
        attributes: Mapping[str, XmlVar],
        any_attributes: Sequence[XmlVar],
        wrappers: Mapping[str, str],
        ignored: Collection[str],
    ):
        """Initialize the xml meta."""
        self.clazz = clazz
        self.qname = qname
        self.namespace = target_uri(qname)
        self.target_qname = target_qname
        self.nillable = nillable
        self.text = text
        self.choices = choices
        self.elements = elements
        self.wildcards = wildcards
        self.attributes = attributes
        self.any_attributes = any_attributes
        self.mixed_content = any(wildcard.mixed for wildcard in self.wildcards)
        self.wrappers = wrappers
        self.ignored = ignored

    @property
    def element_types(self) -> tuple[type, ...]:
        """Return the unique types of all elements, in declaration order."""
        return tuple(
            dict.fromkeys(
                tp
                for elements in self.elements.values()
                for element in elements
                for tp in element.types
            )
        )

    def get_element_vars(self) -> tuple[XmlVar, ...]:
        """Return a sorted tuple of the class element variables."""
        try:
            return self._element_vars
        except AttributeError:
            text_vars = (self.text,) if self.text else ()
            result = itertools.chain(
                self.wildcards, self.choices, *self.elements.values(), text_vars
            )
            self._element_vars = tuple(sorted(result, key=get_index))
            return self._element_vars

    def get_attribute_vars(self) -> tuple[XmlVar, ...]:
        """Return a sorted tuple of the class attribute variables."""
        try:
            return self._attribute_vars
        except AttributeError:
            result = itertools.chain(self.any_attributes, self.attributes.values())
            self._attribute_vars = tuple(sorted(result, key=get_index))
            return self._attribute_vars

    def get_all_vars(self) -> tuple[XmlVar, ...]:
        """Return a sorted tuple of all the class variables."""
        try:
            return self._all_vars
        except AttributeError:
            result = itertools.chain(self.get_element_vars(), self.get_attribute_vars())
            self._all_vars = tuple(sorted(result, key=get_index))
            return self._all_vars

    def get_field_names(self) -> frozenset[str]:
        """Return the names of the class fields in the json/dict documents."""
        try:
            return self._field_names
        except AttributeError:
            self._field_names = frozenset(
                var.wrapper or var.local_name for var in self.get_all_vars()
            )
            return self._field_names

    def get_field_owners(self) -> tuple[type, ...]:
        """Return the classes of the mro that declare fields.

        Classes with the same owners have the same fields.
        """
        try:
            return self._field_owners
        except AttributeError:
            self._field_owners = tuple(
                filter(inspect.get_annotations, self.clazz.__mro__)
            )
            return self._field_owners

    def find_vars(self, name: str) -> tuple[XmlVar, ...]:
        """Find all class vars with the given local or wrapper name.

        Args:
            name: The local or wrapper name

        Returns:
            A sorted tuple of the matching class vars.
        """
        try:
            return self._vars_by_name.get(name, ())
        except AttributeError:
            vars_by_name: dict[str, list[XmlVar]] = {}
            for var in self.get_all_vars():
                for key in dict.fromkeys((var.local_name, var.wrapper)):
                    if key:
                        vars_by_name.setdefault(key, []).append(var)

            self._vars_by_name = {
                key: tuple(named_vars) for key, named_vars in vars_by_name.items()
            }
            return self._vars_by_name.get(name, ())

    def find_attribute(self, qname: str) -> XmlVar | None:
        """Find an attribute var with the given qname.

        Args:
            qname: The namespace qualified name

        Returns:
            The xml var instance or None if there is no match.
        """
        return self.attributes.get(qname)

    def find_any_attributes(self, qname: str) -> XmlVar | None:
        """Find a wildcard attribute var that matches the given qname.

        Args:
            qname: The namespace qualified name

        Returns:
            The xml var instance or None if there is no match.
        """
        return find_by_namespace(self.any_attributes, qname)

    def find_wildcard(self, qname: str) -> XmlVar | None:
        """Find a wildcard var that matches the given qname.

        If the wildcard has choices, attempt to match and return
        one of them as well.

        Args:
            qname: The namespace qualified name

        Returns:
            The xml var instance or None if there is no match.
        """
        wildcard = find_by_namespace(self.wildcards, qname)

        if wildcard and wildcard.elements:
            choice = wildcard.find_choice(qname)
            if choice:
                return choice

        return wildcard

    def find_any_wildcard(self) -> XmlVar | None:
        """Return the first declared wildcard var.

        Returns:
            The xml var instance or None if there are no wildcard vars.
        """
        return self.wildcards[0] if self.wildcards else None

    def find_children(self, qname: str) -> Iterator[XmlVar]:
        """Find all class vars that match the given qname.

        Declared element qnames are resolved once, when the meta
        is built. Any other qname can only match a wildcard.

        Args:
            qname: The namespace qualified name

        Returns:
            An iterator of all the class vars that match the given qname.
        """
        try:
            children = self._children.get(qname)
        except AttributeError:
            qnames = itertools.chain(
                self.elements, *(choice.elements for choice in self.choices)
            )
            self._children = {name: tuple(self.match_children(name)) for name in qnames}
            for name in self.ignored:
                matches = self._children.get(name, ())
                self._children[name] = tuple(x for x in matches if not x.is_wildcard)
            children = self._children.get(qname)
        if children is None:
            return self.match_children(qname)

        return iter(children)

    def match_children(self, qname: str) -> Iterator[XmlVar]:
        """Match all class vars to the given qname.

        Go through the elements, choices and wildcards. Sometimes
        a class might contain more than one var with the same
        qualified name. The binding process has to check all
        of them and see which one to use.

        Args:
            qname: The namespace qualified name

        Yields:
            An iterator of all the class vars that match the given qname.
        """
        elements = self.elements.get(qname)
        if elements:
            yield from elements

        for choice in self.choices:
            match = choice.find_choice(qname)
            if match:
                yield match

        chd = self.find_wildcard(qname)
        if chd:
            yield chd


def find_by_namespace(vars: Sequence[XmlVar], qname: str) -> XmlVar | None:
    """Match the given qname to one of the given vars.

    Args:
        vars: The list of vars to match
        qname: The namespace qualified name to lookup

    Returns:
        The first matching xml var instance or None if there are no matches.
    """
    for xml_var in vars:
        if xml_var.match_namespace(qname):
            return xml_var

    return None
