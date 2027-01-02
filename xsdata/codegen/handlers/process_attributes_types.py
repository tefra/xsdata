from collections.abc import Callable
from typing import Any

from xsdata.codegen.mixins import RelativeHandlerInterface
from xsdata.codegen.models import Attr, AttrType, Class
from xsdata.codegen.utils import ClassUtils
from xsdata.logger import logger
from xsdata.models.config import FilterAction
from xsdata.models.enums import DataType, NamespaceType, Tag
from xsdata.models.mixins import FACETS
from xsdata.utils import collections
from xsdata.utils.namespaces import clean_uri


class ProcessAttributeTypes(RelativeHandlerInterface):
    """Minimize class attrs complexity by filtering and flattening types.

    Args:
        container: The container instance
    """

    __slots__ = ()

    def process(self, target: Class) -> None:
        """Process the given class attrs and their types.

        Cascades class restrictions to class attrs.

        Args:
            target: The target class instance
        """
        self.add_default_text(target)
        for attr in target.attrs.copy():
            self.process_types(target, attr)
            self.cascade_properties(target, attr)

    def process_types(self, target: Class, attr: Attr) -> None:
        """Process every attr type and filter out duplicates.

        Args:
            target: The target class instance
            attr: The attr instance
        """
        if self.container.config.output.ignore_restrictions:
            self.set_facets(attr, {})
            for tp in attr.types:
                tp.facets = ()

        if len(attr.types) > 1 or any(tp.facets for tp in attr.types):
            self.process_union_types(target, attr)
        else:
            for attr_type in attr.types.copy():
                # Booleans are always written as true or false, keep their type
                words = (attr.restrictions.pattern or "").strip("()").split("|")
                is_boolean = attr_type.datatype is DataType.BOOLEAN
                if is_boolean and set(words) == {"true", "false"}:
                    attr.restrictions.pattern = None

                self.process_type(target, attr, attr_type)

        attr.types = ClassUtils.filter_types(attr.types)

    def process_union_types(self, target: Class, attr: Attr) -> None:
        """Process every member of a union on its own and merge their facets.

        Args:
            target: The target class instance
            attr: The attr instance
        """
        own = self.get_facets(attr)
        has_pattern = "pattern" in own or any(
            "pattern" in dict(tp.facets) for tp in attr.types
        )
        members = []
        for attr_type in attr.types.copy():
            self.set_facets(attr, {**dict(attr_type.facets), **own})
            self.process_type(target, attr, attr_type)
            facets = self.get_facets(attr)
            attr_type.facets = ()

            # The value can change when it's written again, 005 becomes 5, and
            # not match the pattern
            has_pattern = has_pattern or "pattern" in facets
            if attr_type.native and has_pattern:
                self.reset_attribute_type(attr_type)

            # Classes and enumerations validate their own values
            if not attr_type.reference:
                members.append(facets)

        if members:
            self.set_facets(attr, self.merge_facets(members))

    @classmethod
    def merge_facets(cls, members: list[dict[str, Any]]) -> dict[str, Any]:
        """Merge the facets of the members of a union.

        A value only has to be valid for one member, so a facet is dropped
        if a member doesn't have it. The patterns are joined, the lengths get
        the widest range and the other facets are kept if they are all the same.

        Args:
            members: The facets of every member

        Returns:
            The facets that apply to all the members.
        """
        result = {}
        for key in set(members[0]).intersection(*members):
            values = collections.unique_sequence(facets[key] for facets in members)
            if len(values) == 1:
                result[key] = values[0]
            elif key == "pattern":
                result[key] = "|".join(values)
            elif key == "min_length":
                result[key] = min(values)
            elif key == "max_length":
                result[key] = max(values)

        return result

    @classmethod
    def get_facets(cls, attr: Attr) -> dict[str, Any]:
        """Return the facets of the attr that have a value."""
        facets = {key: getattr(attr.restrictions, key) for key in (*FACETS, "pattern")}
        return {key: value for key, value in facets.items() if value is not None}

    @classmethod
    def set_facets(cls, attr: Attr, facets: dict[str, Any]) -> None:
        """Replace all the facets of the attr."""
        for key in (*FACETS, "pattern"):
            setattr(attr.restrictions, key, facets.get(key))

    def add_default_text(self, target: Class) -> None:
        """Override the inherited text attr, if the class has a default value.

        Args:
            target: The target class instance
        """
        if target.default is None or any(x.xml_type is None for x in target.attrs):
            return

        for attr in self.base_attrs(target):
            if attr.xml_type is None:
                clone = attr.clone()
                clone.default = None
                target.attrs.insert(0, clone)
                return

    @classmethod
    def cascade_properties(cls, target: Class, attr: Attr):
        """Cascade class properties to the attr if it's a text node.

        Properties:
            - Default value
            - Fixed flag
            - Nillable flag

        Args:
            target: The target class instance
            attr: The attr instance
        """
        if attr.xml_type is None:
            if target.default is not None and attr.default is None:
                attr.default = target.default
                attr.fixed = target.fixed

            if target.nillable:
                attr.restrictions.nillable = True

    def process_type(self, target: Class, attr: Attr, attr_type: AttrType) -> None:
        """Process attr type.

        Cases:
            - Attr type is a native xsd type
            - Attr type is a forward reference (inner class)
            - Attr type is a complex user defined type

        Args:
            target: The target class instance
            attr: The attr instance
            attr_type: The attr type instance
        """
        if attr_type.native:
            self.process_native_type(attr, attr_type)
        elif attr_type.forward:
            self.process_inner_type(target, attr, attr_type)
        else:
            self.process_dependency_type(target, attr, attr_type)

    @classmethod
    def process_native_type(cls, attr: Attr, attr_type: AttrType):
        """Process native xsd types.

        Cascade the datatype restrictions to the attr and also
        resets the type to a simple xsd:string if there is a pattern
        restriction.

        Args:
            attr: The attr instance
            attr_type: The attr type instance
        """
        datatype = attr_type.datatype

        assert datatype is not None

        cls.update_restrictions(attr, datatype)

        if attr.restrictions.pattern:
            cls.reset_attribute_type(attr_type)

    def find_dependency(
        self, target: Class, attr_type: AttrType, tag: str
    ) -> Class | None:
        """Find the source type from the attr type and tag.

        Avoid conflicts by selecting any matching type by qname and preferably:
            1. Match the attr type reference, if it's already set
            2. Match the candidate object tag, if it's a declaration reference
            3. Match element against complex or simple type with no self reference
            4. Match the candidate object tag
            5. Match non element and complexType
            6. Anything

        Args:
            target: The target class instance
            attr_type: The attr type instance
            tag: The xml tag name, e.g. Element, Attribute, ComplexType

        Returns:
            The source class or None if no match is found
        """
        conditions: tuple[Callable[[Class], bool], ...]

        if attr_type.reference:
            conditions = (lambda obj: obj.ref == attr_type.reference,)
        else:
            conditions = (
                lambda obj: (
                    tag == Tag.ELEMENT
                    and obj.tag in (Tag.COMPLEX_TYPE, Tag.SIMPLE_TYPE)
                    and obj is not target
                ),
                lambda obj: obj.tag == tag,
                lambda obj: not obj.is_complex_type,
                lambda x: True,
            )
            if attr_type.declaration:
                conditions = (lambda obj: obj.tag == tag, *conditions)

        for condition in conditions:
            result = self.container.find(attr_type.qname, condition=condition)
            if result:
                return result

        return None

    def process_inner_type(
        self, target: Class, attr: Attr, attr_type: AttrType
    ) -> None:
        """Process an attr type that depends on a simple inner type.

        Skip If the source class is not simple type, or it's a circular reference.

        Args:
            target: The target class instance
            attr: The attr instance
            attr_type: The attr type instance
        """
        if attr_type.circular:
            attr_type.reference = target.ref
            return

        inner = self.container.find_inner(target, attr_type)

        # If the inner class behaves as a simple type flatten it.
        if (
            len(inner.attrs) == 1
            and not inner.attrs[0].xml_type
            and not inner.extensions
        ):
            self.copy_attribute_properties(inner, target, attr, attr_type)
            target.inner.remove(inner)
        else:
            attr_type.reference = inner.ref

    def process_dependency_type(
        self, target: Class, attr: Attr, attr_type: AttrType
    ) -> None:
        """Process an attr type that depends on any global type.

        Strategies:
            1. Reset absent types with a warning
            3. Copy format restriction from an enumeration
            2. Copy attribute properties from a simple type
            4. Accept any content for the types the config filters leave out
            5. Set circular flag for the rest

        Args:
            target: The target class instance
            attr: The attr instance
            attr_type: The attr type instance
        """
        source = self.find_dependency(target, attr_type, attr.tag)
        self.detect_lazy_namespace(source, target, attr)
        if not source:
            logger.warning("Reset absent type: %s", attr_type.name)
            self.reset_attribute_type(attr_type)
        elif source.is_enumeration:
            attr.restrictions.min_length = None
            attr.restrictions.max_length = None
            attr.restrictions.format = collections.first(
                x.restrictions.format for x in source.attrs if x.restrictions.format
            )
            if source.tokens:
                attr.restrictions.tokens = True
            attr_type.reference = source.ref
        elif not source.is_complex_type:
            self.copy_attribute_properties(source, target, attr, attr_type)
        elif source.is_filtered:
            self.filter_type(source, attr, attr_type)
        elif source.is_element and source.abstract:
            # Substitution groups with abstract elements are used like
            # placeholders and shouldn't be added as standalone fields.
            ClassUtils.remove_attribute(target, attr)
        else:
            if source.nillable:
                attr.restrictions.nillable = True

            attr_type.reference = source.ref

    @classmethod
    def filter_type(cls, source: Class, attr: Attr, attr_type: AttrType) -> None:
        """Accept any content for a class the config filters leave out.

        If the class is ignored, the field only tells the parser what to skip,
        unless it has more types, from an xs:alternative.
        Otherwise, a reference to an element becomes a wildcard of its namespace,
        and a field with a complex type keeps its name.

        Args:
            source: The filtered class instance
            attr: The attr instance
            attr_type: The attr type instance
        """
        if source.action is FilterAction.IGNORE and len(attr.types) == 1:
            attr.tag = Tag.IGNORED
        elif attr_type.declaration or source.is_element:
            namespace = source.target_namespace or NamespaceType.LOCAL_NS
            attr.tag = Tag.ANY
            attr.name = attr.local_name = f"@{clean_uri(namespace)}_element"
            attr.namespace = namespace

        attr.default = None
        attr.fixed = False
        for tp in attr.types:
            cls.reset_attribute_type(tp)
            tp.qname = str(DataType.ANY_TYPE)

    @classmethod
    def copy_attribute_properties(
        cls,
        source: Class,
        target: Class,
        attr: Attr,
        attr_type: AttrType,
    ):
        """Replace the attr type with the types of the first attr in the source class.

        Ignore enumerations and gracefully handle dump types with no
        attrs.

        Args:
            source: The source class instance
            target: The target class instance
            attr: The attr instance
            attr_type: The attr type instance

        Raises:
            AnalyzerValueError: if the source class has more than one attributes
        """
        if not source.attrs:
            logger.warning("Reset absent simple type: %s", attr_type.name)
            cls.reset_attribute_type(attr_type)
            return

        source_attr = source.attrs[0]
        index = attr.types.index(attr_type)
        attr.types.pop(index)

        for source_attr_type in source_attr.types:
            clone_type = source_attr_type.clone()
            attr.types.insert(index, clone_type)
            index += 1

            ClassUtils.copy_inner_class(source, target, clone_type)

        restrictions = source_attr.restrictions.clone()
        restrictions.merge(attr.restrictions)

        # Maintain occurrences no matter what!
        restrictions.min_occurs = attr.restrictions.min_occurs
        restrictions.max_occurs = attr.restrictions.max_occurs

        if attr.is_nillable or source.nillable:
            restrictions.nillable = True

        attr.restrictions = restrictions
        attr.help = attr.help or source_attr.help
        attr.fixed = attr.fixed or source_attr.fixed
        attr.default = attr.default or source_attr.default

    @classmethod
    def reset_attribute_type(cls, attr_type: AttrType):
        """Reset the attribute type to string.

        The method will also unset the circular/forward flags, as native
        types only depend on python builtin types.

        Args:
            attr_type: The attr type instance to reset
        """
        attr_type.qname = str(DataType.STRING)
        attr_type.native = True
        attr_type.circular = False
        attr_type.forward = False

    @classmethod
    def update_restrictions(cls, attr: Attr, datatype: DataType):
        """Helper method to copy the native datatype restriction to the attr.

        Sets:
            - The format restriction, e.g. hexBinary, base64Binary
            - The tokens flag for xs:NMTOKENS and xs:IDREFS
            - The id flag for xs:ID
            - The idref flag for xs:IDREF and xs:IDREFS

        Args:
            attr: The attr to update
            datatype: The datatype to extract the restrictions.
        """
        attr.restrictions.format = datatype.format

        if datatype in (DataType.NMTOKENS, DataType.IDREFS):
            attr.restrictions.tokens = True

        if datatype is DataType.ID:
            attr.restrictions.id = True
        elif datatype in (DataType.IDREF, DataType.IDREFS):
            attr.restrictions.idref = True

    @classmethod
    def detect_lazy_namespace(cls, source: Class | None, target: Class, attr: Attr):
        """Set the attr namespace if the current is marked as lazy.

        Cases:
            WSDL message part type can be an element, complex or
            simple type, we can't do the detection during the initial
            mapping to class objects.

        Args:
            source: The source class instance or None if it's absent
            target: The target class instance
            attr: The target class attr instance
        """
        if attr.namespace != "##lazy":
            return

        if source and source.namespace:
            logger.warning(
                "Overriding field type namespace %s:%s (%s)",
                target.name,
                attr.name,
                source.namespace,
            )
            attr.namespace = source.namespace
        else:
            attr.namespace = "" if target.namespace else None
