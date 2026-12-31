import math
import warnings
from collections.abc import Callable, Iterable, Sequence
from typing import Any

from xsdata.exceptions import ConverterError, ConverterWarning, ParserError
from xsdata.formats.converter import QNameConverter, converter
from xsdata.formats.dataclass.compat import ClassType
from xsdata.formats.dataclass.models.elements import XmlMeta, XmlVar
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.models.enums import QNames
from xsdata.utils import collections, text
from xsdata.utils.namespaces import build_qname, is_ncname


class _MissingType: ...


MISSING = _MissingType()


class PendingCollection(list):
    """An iterable implementation of parsed values.

    The values are parsed individually in the end we
    need to convert it to a tuple or a list based on
    the mutability setting of the data class.

    Args:
        initlist: An initial list of values or None
        factory: A callable factory for the values
            when the node parse has finished.

    """

    def __init__(self, initlist: Iterable | None, factory: Callable | None):
        """Initialize the pending collection."""
        super().__init__(initlist or ())
        self.factory = factory or list

    def evaluate(self) -> Iterable[Any]:
        """Evaluate the values factory and return the result.

        Returns:
            A list or tuple or set of values
        """
        return self.factory(self)


class ParserUtils:
    """Random parser util functions."""

    @classmethod
    def xsi_type(cls, attrs: dict, ns_map: dict) -> str | None:
        """Parse the xsi:type attribute value if present.

        Args:
            attrs: The element attributes
            ns_map: The element namespace prefix-URI map

        Returns:
            The xsi:type attribute value or None
        """
        xsi_type = attrs.get(QNames.XSI_TYPE)
        if not xsi_type:
            return None

        namespace, name = QNameConverter.resolve(xsi_type, ns_map)
        return build_qname(namespace, name)

    @classmethod
    def xsi_nil(cls, attrs: dict) -> bool | None:
        """Return whether xsi:nil attribute value.

        Args:
            attrs: The element attributes

        Returns:
            The bool value or None if it doesn't exist.
        """
        xsi_nil = attrs.get(QNames.XSI_NIL)
        return xsi_nil.strip() in ("true", "1") if xsi_nil else None

    @classmethod
    def parse_var(
        cls,
        meta: XmlMeta,
        var: XmlVar,
        config: ParserConfig,
        value: Any,
        ns_map: dict | None = None,
        types: Sequence[type] | None = None,
        format: str | None = None,
    ) -> Any:
        """Convert a value to a python primitive type.

        Args:
            meta: The xml meta instance
            var: The xml var instance
            config: The parser config instance
            value: A primitive value or a list of primitive values
            ns_map: The element namespace prefix-URI map
            types: Override the var types
            format: Override the var format

        Returns:
            The converted value or values.
        """
        types = types or var.types
        try:
            # Most values have a single type, skip the calls in between
            if value is not None and not var.tokens_factory and len(types) == 1:
                tp = types[0]
                try:
                    return converter.type_converter(tp).deserialize(
                        value, data_type=tp, ns_map=ns_map, format=format or var.format
                    )
                except ConverterError:
                    # The message of the converter factory, without a second try
                    raise ConverterError(f"`{value}` is not a valid `{tp.__name__}`")

            value = cls.parse_value(
                value=value,
                types=types,
                default=var.default,
                ns_map=ns_map,
                tokens_factory=var.tokens_factory,
                format=format or var.format,
            )
        except ConverterError as ex:
            message = (
                "Failed to convert value for "
                f"`{meta.clazz.__qualname__}.{var.name}`\n  {ex}"
            )
            if config.fail_on_converter_warnings:
                raise ParserError(message)

            warnings.warn(message, ConverterWarning)

        return value

    @classmethod
    def parse_value(
        cls,
        value: Any,
        types: Sequence[type],
        default: Any | None = None,
        ns_map: dict | None = None,
        tokens_factory: Callable | None = None,
        format: str | None = None,
    ) -> Any:
        """Convert a value to a python primitive type.

        Args:
            value: A primitive value or a list of primitive values
            types: An iterable of types to try to convert the value
            default: The default value/factory if the given is None
            ns_map: The element namespace prefix-URI map
            tokens_factory: A callable factory for the converted values
                if the element is derived from xs:NMTOKENS
            format: The format argument for base64/hex values or dates.

        Returns:
            The converted value or values.
        """
        if value is None:
            if callable(default):
                return default() if tokens_factory else None

            return default

        if tokens_factory:
            value = value if collections.is_array(value) else value.split()
            return tokens_factory(
                converter.deserialize(val, types, ns_map=ns_map, format=format)
                for val in value
            )

        return converter.deserialize(value, types, ns_map=ns_map, format=format)

    @classmethod
    def normalize_content(cls, value: str | None, mixed: bool = False) -> str | None:
        """Normalize element text or tail content.

        If content is just whitespace return None, otherwise preserve
        the original content. In mixed content the whitespace is part of
        the text, unless it includes a newline, which is most likely
        the indentation of the document.

        Args:
            value: The element content
            mixed: Specifies whether the content is mixed

        Returns:
            The normalized content
        """
        if value and (value.strip() or (mixed and "\n" not in value)):
            return value

        return None

    @classmethod
    def parse_any_attributes(
        cls, attrs: dict[str, str], ns_map: dict[str | None, str]
    ) -> dict[str, str]:
        """Parse attributes with qname support.

        Example:
            {"foo": "bar", "xsi:type": "my:type"} ->
            {"foo": "bar", "xsi:type" "{http://someuri.com}type"}

        Args:
            attrs: The element attributes
            ns_map: The element namespace prefix-URI map

        Returns:
            The parsed attributes with expanded namespace prefixes
        """
        return {
            key: cls.parse_any_attribute(key, value, ns_map)
            for key, value in attrs.items()
        }

    @classmethod
    def parse_any_attribute(cls, qname: str, value: str, ns_map: dict) -> str:
        """Expand the value with the full namespace if it's a prefixed name.

        The xsi:type value is always a qualified name, without a prefix
        it belongs to the default namespace.

        Args:
            qname: The attr qualified name
            value: The attr value
            ns_map: The element namespace prefix-URI map

        Returns:
            The expanded value.
        """
        prefix, suffix = text.split(value)
        is_qname = prefix or qname == QNames.XSI_TYPE
        if is_qname and prefix in ns_map and is_ncname(suffix):
            value = build_qname(ns_map[prefix], suffix)

        return value

    @classmethod
    def accepts_empty_text(cls, var: XmlVar) -> bool:
        """Return whether missing text content should bind as empty.

        Only required or nillable fields without a default qualify, if their types
        accept an empty value, e.g. str, bytes or an enum with an empty
        member, every other field keeps its default or stays unset.

        Args:
            var: The xml var instance

        Returns:
            The boolean result.
        """
        if not (var.required or var.nillable):
            return False

        if var.default is not None and not var.list_element:
            return False

        return bytes in var.types or converter.test("", var.types)

    @classmethod
    def empty_value(cls, var: XmlVar) -> Any:
        """Return the value of an element without content.

        Args:
            var: The xml var instance

        Returns:
            The converted empty string or the empty string itself,
            if the var types don't accept it.
        """
        if bytes in var.types:
            return b""

        try:
            return converter.deserialize("", var.types)
        except ConverterError:
            return ""

    @classmethod
    def validate_fixed_value(cls, meta: XmlMeta, var: XmlVar, value: Any):
        """Validate if the parsed value matches the fixed value.

        Special cases
            - float nans are never equal in python
            - strings with whitespaces, need trimming
            - comparing raw str values
        """
        default_value = var.default() if callable(var.default) else var.default
        if (
            isinstance(default_value, float)
            and isinstance(value, float)
            and math.isnan(default_value)
            and math.isnan(value)
        ) or (
            isinstance(default_value, str)
            and isinstance(value, str)
            and default_value.strip() == value.strip()
        ):
            return

        if isinstance(value, str) and not isinstance(default_value, str):
            default_value = converter.serialize(default_value, format=var.format)

        if default_value != value:
            raise ParserError(
                f"Fixed value mismatch {meta.qname}:{var.qname}, "
                f"`{default_value} != {value}`"
            )

    @classmethod
    def reject_child(
        cls, config: ParserConfig, clazz: type, parent: str, qname: str
    ) -> None:
        """Report an unknown element in a simple one, or fail if the config is strict.

        Args:
            config: The parser config instance
            clazz: The class with the field of the simple element
            parent: The qualified name of the simple element
            qname: The qualified name of the unknown element

        Raises:
            ParserError: If the config is strict
        """
        if config.fail_on_unknown_properties:
            raise ParserError(f"Unknown property {parent}:{qname}")

        if config.on_skip:
            config.on_skip(clazz, f"{parent}/{qname}")

    @classmethod
    def reject_missing(cls, meta: XmlMeta, params: dict, class_type: ClassType) -> None:
        """Explain a failure to create an object, if required fields are missing.

        Args:
            meta: The class metadata
            params: The parsed values of the fields
            class_type: The class type

        Raises:
            ParserError: With the names of the missing fields in the document
        """
        missing = {
            field.name
            for field in class_type.get_fields(meta.clazz)
            if field.init
            and field.name not in params
            and class_type.default_value(field, MISSING) is MISSING
        }
        names = []
        for var in meta.get_all_vars():
            if var.name not in missing:
                continue

            if var.is_text:
                names.append("text")
            elif var.is_attribute:
                names.append(f"attribute {var.local_name}")
            else:
                options = var.elements.values() or [var]
                name = " or ".join(x.wrapper or x.local_name for x in options)
                names.append(f"element {name}")

        if names:
            clazz = meta.clazz.__qualname__
            raise ParserError(f"Missing {', '.join(names)} in {clazz}")
