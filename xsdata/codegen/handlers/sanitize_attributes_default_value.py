from xsdata.codegen.mixins import RelativeHandlerInterface
from xsdata.codegen.models import Attr, AttrType, Class
from xsdata.exceptions import ConverterError
from xsdata.formats.converter import converter
from xsdata.logger import logger
from xsdata.models.enums import DataType
from xsdata.utils import collections


class SanitizeAttributesDefaultValue(RelativeHandlerInterface):
    """Sanitize attributes default values.

    Cases:
        1. Ignore enumerations.
        2. List fields can not have a default value
        3. Optional choice/sequence fields can not have a default value
        4. xsi:type fields are ignored, mark them as optional
        5. Convert string literal default value for enum fields.
    """

    __slots__ = ()

    def process(self, target: Class) -> None:
        """Process entrypoint for classes.

        Inspect all attrs and attr choices.

        Args:
            target: The target class instance.
        """
        for attr in target.attrs:
            self.process_attribute(target, attr)

            for choice in attr.choices:
                self.process_attribute(target, choice)

    def process_attribute(self, target: Class, attr: Attr) -> None:
        """Process entrypoint for attrs.

        Cases:
            - Reset min_occurs
            - Reset default value, elements keep it for empty content
            - Validate default value against types

        Args:
            target: The target class instance
            attr: The attr instance
        """
        if self.should_reset_required(attr):
            attr.restrictions.min_occurs = 0

        if self.should_reset_default(attr):
            if attr.is_element:
                attr.empty_value = attr.default

            attr.fixed = False
            attr.default = None

        if attr.default is not None:
            self.process_types(target, attr)

    def process_types(self, target: Class, attr: Attr) -> None:
        """Reset attr types if default value doesn't pass validation.

        Args:
            target: The target class instance
            attr: The attr instance
        """
        if self.is_valid_external_value(target, attr):
            return

        if self.is_valid_native_value(target, attr):
            return

        if attr.is_element and self.has_complex_type(target, attr):
            attr.empty_value = attr.default
            attr.default = None
            attr.fixed = False
            return

        logger.warning(
            "Failed to match %s.%s value `%s` to one of %s, will use a string",
            target.name,
            attr.local_name,
            attr.default,
            [tp.qname for tp in attr.types],
        )

        self.reset_attribute_types(attr)

    def is_valid_external_value(self, target: Class, attr: Attr) -> bool:
        """Validate user defined types.

        Only enumerations and complex content inner types are supported.

        Args:
            target: The target class instance
            attr: The attr instance
        .
        """
        for tp in attr.user_types:
            source = self.find_source(target, tp)
            if self.is_valid_inner_type(source, attr, tp):
                return True

            if not attr.is_tokens and self.is_valid_enum_type(source, attr):
                return True

        return attr.is_tokens and self.is_valid_enum_tokens(target, attr)

    def has_complex_type(self, target: Class, attr: Attr) -> bool:
        """Return whether any of the attr types is a complex type."""
        return any(
            self.find_source(target, tp).is_complex_type for tp in attr.user_types
        )

    @classmethod
    def is_valid_inner_type(
        cls,
        source: Class,
        attr: Attr,
        attr_type: AttrType,
    ) -> bool:
        """Return whether the inner class can inherit the attr default value.

        If it does, then swap the default/fixed values.

        Args:
            source: The inner source class instance
            attr: The attr instance
            attr_type: The attr type instance

        Returns:
            The bool result.
        """
        if attr_type.forward:
            for src_attr in source.attrs:
                if src_attr.xml_type is None:
                    src_attr.default = attr.default
                    src_attr.fixed = attr.fixed
                    attr.default = None
                    attr.fixed = False
                    return True
        return False

    @classmethod
    def is_valid_enum_type(cls, source: Class, attr: Attr) -> bool:
        """Return whether the default value matches an enum member.

        If it does convert the string literal default value to an
        enumeration member placeholder. The placeholder will be
        converted to a proper reference from the generator filters,
        because we don't know yet the enumeration class name.

        Placeholder example: @enum@qname::member_name

        Args:
            source: The source class instance
            attr: The attr instance

        Returns:
            The bool result.
        """
        assert attr.default is not None

        member = cls.find_member(source, attr.default)
        if member:
            attr.default = member
            return True

        return False

    @classmethod
    def find_member(cls, source: Class, value: str) -> str | None:
        """Find the enum member with the same text, or else the same value.

        Placeholder example: @enum@qname::member_name

        Args:
            source: The source class instance
            value: The text to look up, 2 finds the xs:byte member 02

        Returns:
            The member placeholder or None if there is no match.
        """
        members = {x.default: x for x in source.attrs if x.is_enumeration}
        member = (
            members.get(value)
            or members.get(value.strip())
            or collections.first(
                x for x in members.values() if cls.is_same_value(x, value)
            )
        )
        return f"@enum@{source.qname}::{member.name}" if member else None

    @classmethod
    def is_same_value(cls, member: Attr, value: str) -> bool:
        """Return whether the value is another spelling of the enum member."""
        types = member.native_types
        if len(types) > 1:
            return False

        try:
            return converter.deserialize(value, types) == converter.deserialize(
                member.default, types
            )
        except ConverterError:
            return False

    def is_valid_enum_tokens(self, target: Class, attr: Attr) -> bool:
        """Return whether the default tokens match enum members or native types.

        If they do convert the tokens that match enumeration members to
        placeholders, and leave the rest as they are. The members can
        come from more than one enumeration.

        Placeholder example: @enum@qname::member_name 1 @enum@other::member_name

        Args:
            target: The target class instance
            attr: The attr instance

        Returns:
            The bool result, false if none of the tokens is an enum member.
        """
        assert attr.default is not None

        tokens = attr.default.split()
        members: dict[str, str] = {}
        for tp in attr.user_types:
            source = self.find_source(target, tp)
            for token in tokens:
                member = self.find_member(source, token)
                if member:
                    members.setdefault(token, member)

        natives = [token for token in tokens if token not in members]
        if tokens and len(natives) == len(tokens):
            return False

        if not self.is_valid_native_tokens(target, attr, natives):
            return False

        attr.default = " ".join(members.get(token, token) for token in tokens)
        return True

    @classmethod
    def is_valid_native_value(cls, target: Class, attr: Attr) -> bool:
        """Return whether the default value can be converted successfully.

        The values of enumerations and fixed fields with more than one
        type also need to match the original text, it decides the type.

        Args:
            target: The target class instance
            attr: The attr instance

        Returns:
            The bool result.
        """
        assert attr.default is not None

        if not attr.native_types:
            return False

        tokens = attr.default.split() if attr.restrictions.tokens else [attr.default]

        if len(tokens) == 1 and attr.is_enumeration and attr.restrictions.tokens:
            attr.restrictions.tokens = False

        return cls.is_valid_native_tokens(target, attr, tokens)

    @classmethod
    def is_valid_native_tokens(
        cls, target: Class, attr: Attr, tokens: list[str]
    ) -> bool:
        """Return whether all tokens can be converted to the attr native types.

        Args:
            target: The target class instance
            attr: The attr instance
            tokens: The tokens to convert

        Returns:
            The bool result.
        """
        types = converter.sort_types(attr.native_types)
        # Enumerations are also fixed!!!
        strict = attr.fixed and len(types) > 1

        return all(
            converter.test(
                token,
                types,
                strict=strict,
                ns_map=target.ns_map,
                format=attr.restrictions.format,
            )
            for token in tokens
        )

    @classmethod
    def should_reset_required(cls, attr: Attr) -> bool:
        """Return whether the min_occurs needs to be reset.

        Condition:
            - Attr not derived from xs:attribute
            - It has no default value
            - It's derived from xs:anyType
            - It has max_occurs==1

        Args:
            attr: The attr instance

        Returns:
            The bool result.
        """
        return (
            not attr.is_attribute
            and attr.default is None
            and object in attr.native_types
            and not attr.is_list
        )

    @classmethod
    def should_reset_default(cls, attr: Attr) -> bool:
        """Return whether the default value needs to be reset.

        Cases:
            - Attr is xsi:type (ignorable)
            - Attr has max_occurs > 1
            - Attr is not derived from xs:attribute and has min_occurs=0

        Args:
            attr: The attr instance

        Returns:
            The bool result.
        """
        return attr.default is not None and (
            attr.is_xsi_type
            or attr.is_list
            or (not attr.is_attribute and attr.is_optional)
        )

    @classmethod
    def reset_attribute_types(cls, attr: Attr):
        """Reset the attribute type to string.

        Args:
            attr: The attr instance
        """
        attr.types.clear()
        attr.types.append(AttrType(qname=str(DataType.STRING), native=True))
        attr.restrictions.format = None
