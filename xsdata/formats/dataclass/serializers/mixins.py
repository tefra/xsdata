from __future__ import annotations

import abc
import copy
import re
from abc import ABC
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from enum import Enum
from io import TextIOBase
from typing import (
    Any,
    TypeAlias,
)
from xml.etree.ElementTree import QName
from xml.sax.handler import ContentHandler

from xsdata.exceptions import SerializerError, XmlWriterError
from xsdata.formats.converter import converter
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.elements import XmlMeta, XmlVar
from xsdata.formats.dataclass.serializers.config import SerializerConfig
from xsdata.models.enums import DataType, Namespace, QNames
from xsdata.utils import collections, namespaces
from xsdata.utils.constants import EMPTY_MAP
from xsdata.utils.namespaces import (
    generate_prefix,
    is_ncname,
    is_uri,
    prefix_exists,
    split_qname,
)

XSI_NIL = (Namespace.XSI.uri, "nil")

# Local name per XML 1.0 (fifth edition) NCName character classes.
_NCNAME_START = (
    r"A-Z_a-z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u02FF\u0370-\u037D\u037F-\u1FFF"
    r"\u200C-\u200D\u2070-\u218F\u2C00-\u2FEF\u3001-\uD7FF\uF900-\uFDCF\uFDF0-\uFFFD"
    r"\U00010000-\U000EFFFF"
)
_NCNAME_CHARS = _NCNAME_START + r"\-.0-9\u00B7\u0300-\u036F\u203F-\u2040"
NCNAME = re.compile(rf"[{_NCNAME_START}][{_NCNAME_CHARS}]*")


class PrefixedName(QName):
    """A qualified name that can't depend on the default namespace.

    The value of a wildcard attribute has no type, without a prefix
    it's plain text and the namespace is lost.
    """


# A nested object that is still to be written, it yields its own nested objects
PendingObject: TypeAlias = Iterator["PendingObject | None"]


class EventHandler(abc.ABC):
    """A consistency wrapper for sax events.

    Args:
        config: The serializer config instance
        ns_map: A user defined namespace prefix-URI map

    Attributes:
        in_tail: Specifies whether the text content has been written
        tail: The current element tail content
        attrs: The current element attributes
        ns_context: The namespace context queue
        pending_tag: The pending element namespace, name tuple
        pending_prefixes: The pending element namespace prefixes
    """

    __slots__ = (
        "attrs",
        "config",
        # Instance attributes
        "in_tail",
        "ns_context",
        "ns_map",
        "pending_prefixes",
        "pending_tag",
        "tail",
    )

    def __init__(self, config: SerializerConfig, ns_map: dict):
        """Initialize the event handler."""
        self.config = config
        self.ns_map = ns_map

        self.in_tail = False
        self.tail: str | None = None
        self.attrs: dict = {}
        self.ns_context: list[dict] = []
        self.pending_tag: tuple | None = None
        self.pending_prefixes: list[list] = []

    def write(self, obj: Any, generator: EventGenerator) -> None:
        """Write the whole document of the model instance.

        The receiver will also add additional root attributes
        like xsi or no namespace location.

        Args:
            obj: A user model, or derived element instance
            generator: The generator that sends the events of the instance
        """
        self.start_document()

        if self.config.schema_location:
            self.add_attribute(
                QNames.XSI_SCHEMA_LOCATION,
                self.config.schema_location,
                root=True,
            )

        if self.config.no_namespace_schema_location:
            self.add_attribute(
                QNames.XSI_NO_NAMESPACE_SCHEMA_LOCATION,
                self.config.no_namespace_schema_location,
                root=True,
            )

        generator.generate(self, obj)
        self.end_document()

    def start_tag(self, qname: str) -> None:
        """Start tag notification receiver.

        The receiver will flush the start of any pending element, create
        new namespaces context and queue the current tag for generation.

        Args:
            qname: The qualified name of the starting element
        """
        self.flush_start(False)

        self.ns_context.append(self.ns_map.copy())
        self.ns_map = self.ns_context[-1]

        self.pending_tag = split_qname(qname)
        if self.pending_tag[0]:
            self.add_namespace(self.pending_tag[0])
        else:
            # QName values are encoded before flush_start, including xsi:type.
            self.reset_default_namespace()

    def add_attribute(self, qname: str, value: Any, root: bool = False) -> None:
        """Add attribute notification receiver.

        The receiver will convert the key to a namespace, name tuple and
        convert the value to string. Internally the converter will also
        generate any missing namespace prefixes.

        Args:
            qname: The qualified name of the attribute
            value: The value of the attribute
            root: Specifies if attribute is for the root element

        Raises:
            XmlWriterError: If it's not a root element attribute
                and not no element is pending to start.
        """
        if not self.pending_tag and not root:
            raise XmlWriterError("Empty pending tag.")

        if isinstance(value, PrefixedName):
            if qname == QNames.XSI_TYPE:
                value = QName(value.text)
            else:
                value = self.encode_prefixed_name(value)
        elif self.is_xsi_type(qname, value):
            value = QName(value)

        name_tuple = split_qname(qname)
        if not NCNAME.fullmatch(name_tuple[1]):
            raise XmlWriterError(f"Invalid attribute name: {qname!r}")

        self.attrs[name_tuple] = self.encode_data(value)

    def add_namespace(self, uri: str | None) -> None:
        """Add the given uri to the current namespace context.

         If the uri empty or a prefix already exists, skip silently.

        Args:
            uri: The namespace URI
        """
        if uri and not prefix_exists(uri, self.ns_map):
            generate_prefix(uri, self.ns_map)

    def set_data(self, data: Any) -> None:
        """Set data notification receiver.

        The receiver will convert the data to string, flush any previous
        pending start element and send it to the handler for generation.

        If the text content of the tag has already been generated then
        treat the current data as element tail content and queue it to
        be generated when the tag ends.

        Args:
            data: The element text or tail content
        """
        value = self.encode_data(data)
        self.flush_start(is_nil=value is None)

        if value:
            if not self.in_tail:
                self.set_characters(value)
            else:
                self.tail = value

        self.in_tail = True

    def end_tag(self, qname: str) -> None:
        """End tag notification receiver.

        The receiver will flush if pending the start of the element, end
        the element, its tail content and its namespaces prefix mapping
        and current context.

        Args:
            qname: The qualified name of the element
        """
        self.flush_start(True)
        self.end_element(split_qname(qname), qname)

        if self.tail:
            self.set_characters(self.tail)

        self.tail = None
        self.in_tail = False
        self.ns_context.pop()
        if self.ns_context:
            self.ns_map = self.ns_context[-1]

        for prefix in self.pending_prefixes.pop():
            self.end_prefix_mapping(prefix)

    def flush_start(self, is_nil: bool = True) -> None:
        """Flush start notification receiver.

        The receiver will pop the xsi:nil attribute if the element is
        not empty, prepare and send the namespace prefix-URI map and
        the element with its attributes to the content handler for
        generation.

        Args:
            is_nil: Specify if the element requires `xsi:nil="true"`
                when content is empty
        """
        if not self.pending_tag:
            return

        if not is_nil:
            self.attrs.pop(XSI_NIL, None)

        for name in self.attrs:
            self.add_namespace(name[0])

        self.reset_default_namespace()
        self.start_namespaces()

        self.start_element(self.pending_tag, "", self.attrs)
        self.attrs = {}
        self.in_tail = False
        self.pending_tag = None

    def start_namespaces(self) -> None:
        """Send the current namespace prefix-URI map to the content handler.

        Save the list of prefixes to be removed at the end of the
        current pending tag.
        """
        prefixes: list[str] = []
        self.pending_prefixes.append(prefixes)

        try:
            parent_ns_map = self.ns_context[-2]
        except IndexError:
            parent_ns_map = EMPTY_MAP

        if self.ns_map == parent_ns_map:
            return

        for prefix, uri in self.ns_map.items():
            if parent_ns_map.get(prefix) != uri:
                prefixes.append(prefix)
                self.start_prefix_mapping(prefix, uri)

    def reset_default_namespace(self) -> None:
        """Reset the default namespace if the pending element is not qualified."""
        if self.pending_tag and not self.pending_tag[0] and None in self.ns_map:
            self.ns_map[None] = ""

    @classmethod
    def is_xsi_type(cls, qname: str, value: Any) -> bool:
        """Return whether the value is a xsi:type.

        Args:
            qname: The attribute qualified name
            value: The attribute value

        Returns:
            The bool result.
        """
        if isinstance(value, str) and value.startswith("{"):
            return qname == QNames.XSI_TYPE or DataType.from_qname(value) is not None

        return False

    def encode_prefixed_name(self, value: PrefixedName) -> str:
        """Encode the name with a prefix, even if its namespace is the default.

        Args:
            value: The prefixed name instance

        Returns:
            The prefixed name, e.g. xs:string
        """
        uri, name = split_qname(value.text)
        for prefix, ns in self.ns_map.items():
            if prefix and ns == uri:
                return f"{prefix}:{name}"

        return f"{generate_prefix(uri, self.ns_map)}:{name}"

    def encode_data(self, data: Any) -> str | None:
        """Encode data for xml rendering.

        Args:
            data: The content to encode/serialize

        Returns:
            The xml encoded data
        """
        if data is None or isinstance(data, str):
            return data

        if isinstance(data, list) and not data:
            return None

        return converter.serialize(data, ns_map=self.ns_map)

    @abc.abstractmethod
    def start_document(self) -> None:
        """Start document notification receiver."""

    @abc.abstractmethod
    def end_document(self) -> None:
        """End document notification receiver."""

    @abc.abstractmethod
    def start_element(self, name: tuple[str, str], qname: str, attrs: dict) -> None:
        """Start element notification receiver.

        Args:
            name: The qname as tuple
            qname: The qualified name
            attrs: The attributes mapping
        """

    @abc.abstractmethod
    def end_element(self, name: tuple[str, str], qname: str) -> None:
        """End element notification receiver.

        Args:
            name: The qname as tuple
            qname: The qualified name
        """

    @abc.abstractmethod
    def set_characters(self, data: str) -> None:
        """Characters notification receiver.

        Args:
            data: The characters data to write
        """

    @abc.abstractmethod
    def start_prefix_mapping(self, prefix: str | None, uri: str) -> None:
        """Start namespace prefix notification receiver.

        Args:
            prefix: The namespace prefix
            uri: The namespace URI
        """

    @abc.abstractmethod
    def end_prefix_mapping(self, prefix: str) -> None:
        """End namespace prefix notification receiver.

        Args:
            prefix: The namespace prefix
        """


class EventContentHandler(EventHandler):
    """A consistency wrapper for sax content handlers.

    Args:
        config: The serializer config instance
        ns_map: A user defined namespace prefix-URI map

    Attributes:
        handler: The content handler instance
        in_tail: Specifies whether the text content has been written
        tail: The current element tail content
        attrs: The current element attributes
        ns_context: The namespace context queue
        pending_tag: The pending element namespace, name tuple
        pending_prefixes: The pending element namespace prefixes
    """

    def __init__(self, config: SerializerConfig, ns_map: dict):
        """Initialize the content handler."""
        super().__init__(config, ns_map)
        self.handler = self.build_handler()

    @abc.abstractmethod
    def build_handler(self) -> ContentHandler:
        """Build the content handler instance.

        Returns:
            A content handler instance.
        """

    def start_document(self) -> None:
        """Start document notification receiver.

        Write the xml version and encoding, if the
        configuration is enabled.
        """
        self.handler.startDocument()

    def end_document(self) -> None:
        """End document entrypoint."""
        self.handler.endDocument()

    def end_element(self, name: tuple[str, str], qname: str) -> None:
        """End element notification receiver.

        Args:
            name: The qname as tuple
            qname: The qualified name
        """
        self.handler.endElementNS(name, qname)

    def set_characters(self, data: str) -> None:
        """Characters notification receiver.

        Args:
            data: The characters data to write
        """
        self.handler.characters(data)

    def end_prefix_mapping(self, prefix: str) -> None:
        """End namespace prefix notification receiver.

        Args:
            prefix: The namespace prefix
        """
        self.handler.endPrefixMapping(prefix)

    def start_element(self, name: tuple[str, str], qname: str, attrs: dict) -> None:
        """Start element notification receiver.

        Args:
            name: The qname as tuple
            qname: The qualified name
            attrs: The attributes mapping
        """
        self.handler.startElementNS(name, qname, attrs)  # type: ignore

    def start_prefix_mapping(self, prefix: str | None, uri: str) -> None:
        """Start namespace prefix notification receiver.

        Args:
            prefix: The namespace prefix
            uri: The namespace URI
        """
        self.handler.startPrefixMapping(prefix, uri)


class XmlWriter(EventContentHandler, ABC):
    """A consistency wrapper for sax content writers.

    Args:
        config: The serializer config instance
        output: The writer output stream
        ns_map: A user defined namespace prefix-URI map

    Attributes:
        handler: The content handler instance
        in_tail: Specifies whether the text content has been written
        tail: The current element tail content
        attrs: The current element attributes
        ns_context: The namespace context queue
        pending_tag: The pending element namespace, name tuple
        pending_prefixes: The pending element namespace prefixes
    """

    def __init__(self, config: SerializerConfig, output: TextIOBase, ns_map: dict):
        """Initialize the writer."""
        self.output = output
        super().__init__(config, ns_map)

    def start_document(self) -> None:
        """Start document notification receiver.

        Write the xml version and encoding, if the
        configuration is enabled.
        """
        if self.config.xml_declaration:
            self.output.write(f'<?xml version="{self.config.xml_version}"')
            self.output.write(f' encoding="{self.config.encoding}"?>\n')


@dataclass
class EventGenerator:
    """Send the sax events of a model instance to an event handler.

    The `convert_*` methods write directly to the handler. They never write
    a nested object themselves, they return it as pending, so the depth of
    the document isn't limited by the python call stack.
    """

    context: XmlContext = field(default_factory=XmlContext)
    config: SerializerConfig = field(default_factory=SerializerConfig)

    def generate(self, writer: EventHandler, obj: Any) -> None:
        """Write a user model, or derived element instance.

        Args:
            writer: The event handler to write to
            obj: A user model, or derived element instance
        """
        qname = xsi_type = None
        if isinstance(obj, self.context.class_type.derived_element):
            meta = self.context.build(
                obj.value.__class__, globalns=self.config.globalns
            )
            qname = obj.qname
            obj = obj.value
            xsi_type = self.real_xsi_type(qname, meta.target_qname)

        self.write_pending(
            self.convert_dataclass(writer, obj, qname=qname, xsi_type=xsi_type)
        )

    @classmethod
    def write_pending(cls, pending: PendingObject | None) -> None:
        """Write a pending object and everything nested in it.

        Args:
            pending: The result of any of the `convert_*` methods
        """
        stack: list[PendingObject] = [iter((pending,))]
        while stack:
            for child in stack[-1]:
                if child is not None:
                    stack.append(child)
                    break
            else:
                stack.pop()

    def convert_dataclass(
        self,
        writer: EventHandler,
        obj: Any,
        namespace: str | None = None,
        qname: str | None = None,
        nillable: bool = False,
        xsi_type: str | None = None,
    ) -> PendingObject:
        """Write a model instance.

        Optionally override the qualified name and the
        xsi attributes type and nil.

        Args:
            writer: The event handler to write to
            obj: A model instance
            namespace: The field namespace URI
            qname: Override the field qualified name
            nillable: Specifies whether the field is nillable
            xsi_type: Override the field xsi type

        Yields:
            The nested objects that are still to be written.
        """
        meta = self.context.build(
            obj.__class__,
            namespace,
            globalns=self.config.globalns,
        )
        qname = qname or meta.qname
        # A type without text or child elements has no content to be nil,
        # so a present instance of it is not nil
        nillable = (meta.nillable or nillable) and bool(meta.get_element_vars())
        namespace, _tag = namespaces.split_qname(qname)

        writer.start_tag(qname)

        for key, value in self.next_attribute(
            obj, meta, nillable, xsi_type, self.config.ignore_default_attributes
        ):
            writer.add_attribute(key, value)

        for var, value in self.next_value(obj, meta):
            if var.wrapper_qname:
                writer.start_tag(var.wrapper_qname)

            if (
                var.list_element
                and not (var.mixed or var.is_text or var.tokens or var.is_elements)
                and collections.is_array(value)
            ):
                # Same as convert_list, without a generator for every list
                for val in value:
                    yield self.convert_value(writer, val, var, namespace)
            else:
                yield self.convert_value(writer, value, var, namespace)

            if var.wrapper_qname:
                writer.end_tag(var.wrapper_qname)

        writer.end_tag(qname)

    def convert_xsi_type(
        self,
        writer: EventHandler,
        value: Any,
        var: XmlVar,
        namespace: str | None,
    ) -> PendingObject | None:
        """Write a xsi:type value.

        The value can be assigned to wildcard, element or compound fields

        Args:
            writer: The event handler to write to
            value: A model instance
            var: The field metadata instance
            namespace: The field namespace URI

        Returns:
            The nested object that is still to be written, if any.
        """
        if var.is_wildcard:
            choice = var.find_value_choice(value, True)
            if choice:
                return self.convert_value(writer, value, choice, namespace)
            return self.convert_dataclass(writer, value, namespace)
        if var.is_element:
            xsi_type = self.xsi_type(var, value, namespace)
            return self.convert_dataclass(
                writer,
                value,
                namespace,
                var.qname,
                var.nillable,
                xsi_type,
            )
        # var elements/compound
        meta = self.context.fetch(value.__class__, namespace)
        return self.convert_dataclass(writer, value, qname=meta.target_qname)

    def convert_value(
        self, writer: EventHandler, value: Any, var: XmlVar, namespace: str | None
    ) -> PendingObject | None:
        """Write any value according to the var instance.

        The order of the checks is important as more than one condition
        can be true.

        Args:
            writer: The event handler to write to
            value: The input value
            var: The field metadata instance
            namespace: The class namespace URI

        Returns:
            The nested object that is still to be written, if any.
        """
        if var.mixed:
            return self.convert_mixed_content(writer, value, var, namespace)
        if var.is_text:
            self.convert_data(writer, value, var)
            return None
        if var.tokens:
            self.convert_tokens(writer, value, var, namespace)
            return None
        if var.is_elements:
            return self.convert_elements(writer, value, var, namespace)
        if var.list_element and collections.is_array(value):
            return self.convert_list(writer, value, var, namespace)
        return self.convert_any_type(writer, value, var, namespace)

    def convert_list(
        self,
        writer: EventHandler,
        values: Iterable,
        var: XmlVar,
        namespace: str | None,
    ) -> PendingObject:
        """Write an array of values.

        Args:
            writer: The event handler to write to
            values: A list, set, tuple instance
            var: The field metadata instance
            namespace: The class namespace

        Yields:
            The nested objects that are still to be written.
        """
        for value in values:
            yield self.convert_value(writer, value, var, namespace)

    def convert_tokens(
        self, writer: EventHandler, value: Any, var: XmlVar, namespace: str | None
    ) -> None:
        """Write an array of token values.

        Args:
            writer: The event handler to write to
            value: A list, set, tuple instance
            var: The field metadata instance
            namespace: The class namespace
        """
        # An empty item of a list is still an element of the document
        is_element = var.required or var.list_element
        if value or var.nillable or (is_element and value is not None):
            if value and (value[0] is None or collections.is_array(value[0])):
                for val in value:
                    self.convert_element(writer, val, var, namespace)
            else:
                self.convert_element(writer, value, var, namespace)

    def convert_mixed_content(
        self,
        writer: EventHandler,
        values: list,
        var: XmlVar,
        namespace: str | None,
    ) -> PendingObject:
        """Write mixed content values.

        Args:
            writer: The event handler to write to
            values: A list instance of mixed type values
            var: The field metadata instance
            namespace: The class namespace

        Yields:
            The nested objects that are still to be written.
        """
        items = values if var.is_element else self.join_text(values)
        for value in items:
            yield self.convert_any_type(writer, value, var, namespace)

    def join_text(self, values: Iterable) -> Iterator:
        """Join consecutive strings.

        The writer reads a second data event in a row as the element tail.
        When a string follows a generic element, it is appended to the tail
        of a copy of that element, otherwise it would be read as the tail of
        the parent.
        """
        any_element = self.context.class_type.any_element
        element = None
        text = None
        for value in values:
            if isinstance(value, str):
                text = value if text is None else text + value
                continue

            if element is not None:
                yield self.append_tail(element, text)
                element = None
            elif text is not None:
                yield text
            text = None

            if isinstance(value, any_element):
                element = value
            else:
                yield value

        if element is not None:
            yield self.append_tail(element, text)
        elif text is not None:
            yield text

    @staticmethod
    def append_tail(element: Any, text: str | None) -> Any:
        """Return the element with the text appended to its tail.

        The element is copied only when there is text to append.
        """
        if text is None:
            return element

        element = copy.copy(element)
        element.tail = (element.tail or "") + text
        return element

    def convert_any_type(
        self, writer: EventHandler, value: Any, var: XmlVar, namespace: str | None
    ) -> PendingObject | None:
        """Write a value assigned to a xs:anyType field.

        Args:
            writer: The event handler to write to
            value: A list instance of mixed type values
            var: The field metadata instance
            namespace: The class namespace

        Returns:
            The nested object that is still to be written, if any.
        """
        if isinstance(value, self.context.class_type.any_element):
            return self.convert_any_element(writer, value, var, namespace)
        if isinstance(value, self.context.class_type.derived_element):
            return self.convert_derived_element(writer, value, namespace)
        if self.context.class_type.is_model(value):
            return self.convert_xsi_type(writer, value, var, namespace)
        if var.is_element:
            self.convert_element(writer, value, var, namespace)
        else:
            self.convert_data(writer, value, var)
        return None

    def convert_derived_element(
        self, writer: EventHandler, value: Any, namespace: str | None
    ) -> PendingObject | None:
        """Write a derived element instance.

        Args:
            writer: The event handler to write to
            value: A derived element instance
            namespace: The class namespace

        Returns:
            The nested object that is still to be written, if any.
        """
        if self.context.class_type.is_model(value.value):
            meta = self.context.fetch(value.value.__class__)
            qname = value.qname
            xsi_type = self.real_xsi_type(qname, meta.target_qname)

            return self.convert_dataclass(
                writer, value.value, namespace, qname=qname, xsi_type=xsi_type
            )

        datatype = DataType.from_value(value.value)

        writer.start_tag(value.qname)
        writer.add_attribute(QNames.XSI_TYPE, QName(str(datatype)))
        writer.set_data(value.value)
        writer.end_tag(value.qname)
        return None

    def convert_any_element(
        self, writer: EventHandler, value: Any, var: XmlVar, namespace: str | None
    ) -> PendingObject:
        """Write a generic any element instance.

        Args:
            writer: The event handler to write to
            value: A list instance of mixed type values
            var: The field metadata instance
            namespace: The class namespace

        Yields:
            The nested objects that are still to be written.
        """
        if value.qname:
            namespace, _tag = namespaces.split_qname(value.qname)
            writer.start_tag(value.qname)

        for key, val in value.attributes.items():
            writer.add_attribute(key, self.encode_any_attribute(val))

        text = value.text
        children = value.children
        if not var.is_element and str in map(type, children):
            children = list(self.join_text(children))
            if isinstance(children[0], str):
                first = children.pop(0)
                text = first if text is None else text + first

        writer.set_data(text)

        for child in children:
            yield self.convert_any_type(writer, child, var, namespace)

        if value.qname:
            writer.end_tag(value.qname)

        if value.tail:
            writer.set_data(value.tail)

    def xsi_type(self, var: XmlVar, value: Any, namespace: str | None) -> str | None:
        """Return the xsi:type for the given value and field metadata instance.

        If the value type is either a child or parent for one of the var types,
        we need to declare it as n xsi:type.

        Args:
            value: A list instance of mixed type values
            var: The field metadata instance
            namespace: The class namespace

        Raises:
            SerializerError: If the value type is completely unrelated to
                the field types.
        """
        if not value or value.__class__ in var.types:
            return None

        clazz = var.clazz
        if clazz is None or self.context.is_derived(value, clazz):
            meta = self.context.fetch(value.__class__, namespace)
            return self.real_xsi_type(var.qname, meta.target_qname)

        raise SerializerError(
            f"{value.__class__.__name__} is not derived from {clazz.__name__}"
        )

    def convert_elements(
        self, writer: EventHandler, value: Any, var: XmlVar, namespace: str | None
    ) -> PendingObject:
        """Write the value assigned to a compound field.

        Args:
            writer: The event handler to write to
            value: A list instance of mixed type values
            var: The field metadata instance
            namespace: The class namespace

        Yields:
            The nested objects that are still to be written.
        """
        if var.list_element and collections.is_array(value):
            for val in value:
                yield self.convert_choice(writer, val, var, namespace)
        else:
            yield self.convert_choice(writer, value, var, namespace)

    def convert_choice(
        self, writer: EventHandler, value: Any, var: XmlVar, namespace: str | None
    ) -> PendingObject | None:
        """Write a single value assigned to a compound field.

        Args:
            writer: The event handler to write to
            value: A list instance of mixed type values
            var: The field metadata instance
            namespace: The class namespace

        Returns:
            The nested object that is still to be written, if any.

        Raises:
            SerializerError: If the value doesn't match any choice field.
        """
        if isinstance(value, self.context.class_type.derived_element):
            choice = var.find_choice(value.qname)
            value = value.value

            if self.context.class_type.is_model(value):
                func = self.convert_xsi_type
            else:
                func = self.convert_element

        elif isinstance(value, self.context.class_type.any_element) and value.qname:
            choice = var.find_choice(value.qname)
            func = self.convert_any_type
        else:
            check_subclass = self.context.class_type.is_model(value)
            choice = None if check_subclass else var.find_type_choice(value)
            choice = choice or var.find_value_choice(value, check_subclass)
            func = self.convert_value

            if choice and choice.tokens and not value:
                func = self.convert_element

            if not choice and check_subclass:
                func = self.convert_xsi_type
                choice = var

        if not choice:
            raise SerializerError(
                f"XmlElements undefined choice: `{var.name}` for `{type(value)}`"
            )

        return func(writer, value, choice, namespace)

    def convert_element(
        self,
        writer: EventHandler,
        value: Any,
        var: XmlVar,
        namespace: str | None,
    ) -> None:
        """Write a value assigned to an element field.

        Args:
            writer: The event handler to write to
            value: A list instance of mixed type values
            var: The field metadata instance
            namespace: The class namespace (unused)
        """
        writer.start_tag(var.qname)

        if var.nillable and not value:
            writer.add_attribute(QNames.XSI_NIL, "true")

        if value is not None and value != "" and var.any_type:
            datatype = DataType.from_value(value)
            if datatype != DataType.STRING:
                writer.add_attribute(QNames.XSI_TYPE, QName(str(datatype)))

        writer.set_data(self.encode_primitive(value, var))
        writer.end_tag(var.qname)

    @classmethod
    def convert_data(cls, writer: EventHandler, value: Any, var: XmlVar) -> None:
        """Write a value assigned to a text field.

        Args:
            writer: The event handler to write to
            value: A list instance of mixed type values
            var: The field metadata instance
        """
        writer.set_data(cls.encode_primitive(value, var))

    @classmethod
    def next_value(cls, obj: Any, meta: XmlMeta) -> Iterator[tuple[XmlVar, Any]]:
        """Produce the next non attribute value of a model instance to convert.

        The generator will produce the values in the order the fields
        are defined in the model or by their sequence number.

        Sequential fields need to be rendered together in parallel order
        eg: <a1/><a2/><a1/><a/2></a1>

        Args:
            obj: The input model instance
            meta: The model metadata instance

        Yields:
            An iterator of field metadata instance and value tuples.
        """
        index = 0
        attrs = meta.get_element_vars()
        stop = len(attrs)
        while index < stop:
            var = attrs[index]

            if var.sequence is None:
                value = getattr(obj, var.name)
                # No tokens lists at all, not to be confused with an empty one
                is_empty = var.tokens and var.list_element and value in ([], ())
                if not is_empty and (
                    value is not None or (var.nillable and var.required)
                ):
                    yield var, value
                index += 1
                continue

            indices = range(index, stop)
            end = next(
                i for i in indices[::-1] if attrs[i].sequence == var.sequence
            )  # pragma: no cover
            sequence = attrs[index : end + 1]
            index = end + 1
            j = 0

            rolling = True
            while rolling:
                rolling = False
                for var in sequence:
                    values = getattr(obj, var.name)
                    if collections.is_array(values):
                        if j < len(values):
                            rolling = True
                            value = values[j]
                            if var.is_elements:
                                # A choice value can also be nil or a list of tokens
                                yield var, values[j : j + 1]
                            elif value is not None or var.nillable:
                                yield var, value
                    elif j == 0:
                        rolling = True
                        if values is not None or (var.nillable and var.required):
                            yield var, values

                j += 1

    @classmethod
    def next_attribute(
        cls,
        obj: Any,
        meta: XmlMeta,
        nillable: bool,
        xsi_type: str | None,
        ignore_optionals: bool,
    ) -> Iterator[tuple[str, Any]]:
        """Produce the next attribute value to convert.

        Args:
            obj: The input model instance
            meta: The model metadata instance
            nillable: Specifies if the current element supports nillable content
            xsi_type: The real xsi:type of the object
            ignore_optionals: Specifies if optional attributes with default
                values should be ignored.

        Yields:
            An iterator of attribute name-value pairs.
        """
        for var in meta.get_attribute_vars():
            if var.is_attribute:
                value = getattr(obj, var.name)
                if (
                    value is None
                    or (not value and not var.required and collections.is_array(value))
                    or (ignore_optionals and var.is_optional(value))
                ):
                    continue

                # The writer skips empty lists, but not empty strings
                yield var.qname, cls.encode_primitive(value, var) or ""
            else:
                for key, val in getattr(obj, var.name, EMPTY_MAP).items():
                    yield key, cls.encode_any_attribute(val)

        if xsi_type:
            yield QNames.XSI_TYPE, QName(xsi_type)

        if nillable:
            yield QNames.XSI_NIL, "true"

    @classmethod
    def encode_any_attribute(cls, value: Any) -> Any:
        """Convert the expanded name of a wildcard attribute to a prefixed name.

        The parser expands the prefixed names and the writer assigns the prefixes
        again. The namespace has to be an absolute uri, otherwise it could be any
        text with curly braces, e.g. {foo}bar

        Args:
            value: The attribute value

        Returns:
            A prefixed name instance or the original value.
        """
        if isinstance(value, str) and value.startswith("{"):
            uri, name = split_qname(value)
            if uri and ":" in uri and is_uri(uri) and is_ncname(name):
                return PrefixedName(value)

        return value

    @classmethod
    def encode_primitive(cls, value: Any, var: XmlVar) -> Any:
        """Encode a value for xml serialization.

        Converts values to strings. QName instances is an exception,
        those values need to wait until the XmlWriter assigns prefixes
        to namespaces per element node. Enums and Tokens may contain
        QName(s) so they also get a special treatment.

        We can't do all the conversions in the writer because we would
        need to carry the xml vars inside the writer. Instead of that we
        do the easy encoding here and leave the qualified names for
        later.

        Args:
            value: The simple type vale to encode
            var: The field metadata instance

        Returns:
            The encoded value.
        """
        if isinstance(value, Enum):
            return cls.encode_primitive(value.value, var)

        if isinstance(value, (str, QName)) or var is None:
            return value

        if collections.is_array(value):
            return [cls.encode_primitive(v, var) for v in value]

        return converter.serialize(value, format=var.format)

    @classmethod
    def real_xsi_type(cls, qname: str, target_qname: str | None) -> str | None:
        """Compare the qname with the target qname and return the real xsi:type.

        Args:
            qname: The field type qualified name
            target_qname: The value type qualified name

        Returns:
            None if the qname and target qname match, otherwise
            return the target qname.
        """
        return target_qname if target_qname != qname else None
