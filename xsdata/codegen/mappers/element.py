from collections import defaultdict

from xsdata.codegen.mappers.mixins import RawDocumentMapper
from xsdata.codegen.models import AttrType, Class
from xsdata.codegen.utils import ClassUtils
from xsdata.formats.dataclass.models.generics import AnyElement
from xsdata.models.enums import DataType, QNames, Tag
from xsdata.utils import collections
from xsdata.utils.namespaces import build_qname, split_qname


class ElementMapper(RawDocumentMapper):
    """Map a generic element to classes.

    This mapper is used to build classes from raw xml documents.
    """

    @classmethod
    def map(cls, element: AnyElement, location: str) -> list[Class]:
        """Map schema children elements to classes.

        Args:
            element: The root element to be mapped
            location: The location of the xml document

        Returns:
            The list of mapped class instances.
        """
        assert element.qname is not None

        uri, name = split_qname(element.qname)
        target = cls.build_class(element, uri)

        return list(ClassUtils.flatten(target, f"{location}/{name}"))

    @classmethod
    def build_simple_classes(cls, classes: list[Class]) -> list[Class]:
        """Build classes for the simple elements that are classes elsewhere.

        The simple types of these fields are removed, a field is never a union
        of a class and a simple type. Fields that are always empty also use the
        class of the same element in another parent, the parser does too.

        Fields without a class, that are only sometimes empty, are strings. The
        parser reads them as an empty string.

        Args:
            classes: The flat classes of all the documents

        Returns:
            The list of new classes, with the text value or without any attrs.
        """
        fields = defaultdict(list)
        for target in classes:
            for attr in target.attrs:
                qname = build_qname(attr.namespace, attr.name)
                fields[target.qname, attr.tag, qname].append(attr)

        known = {target.qname for target in classes}
        result = []
        for (_, tag, qname), attrs in fields.items():
            types = [tp for attr in attrs for tp in attr.types]
            reference = collections.first(tp for tp in types if not tp.native)
            empty = [tp for tp in types if tp.datatype == DataType.ANY_SIMPLE_TYPE]
            if tag == Tag.ELEMENT and qname in known and len(empty) == len(types):
                reference = AttrType(qname=qname)
            elif not reference and len(empty) < len(types):
                for tp in empty:
                    tp.qname = str(DataType.STRING)

            if not reference:
                continue

            for attr in attrs:
                attr.types = [reference.clone()]

            simple_types = [tp for tp in types if tp.native]
            for tp in collections.unique_sequence(simple_types, key="qname"):
                target = Class(qname=reference.qname, tag=Tag.ELEMENT, location="")
                if tp.datatype != DataType.ANY_SIMPLE_TYPE:
                    cls.build_attr(target, "value", tp, None, Tag.SIMPLE_TYPE)
                result.append(target)

        return result

    @classmethod
    def build_nil_values(cls, classes: list[Class]) -> None:
        """Add a value to the nil and empty classes without any content.

        An object is only written as nil, if it has a content field without a value.
        The value of the empty ones is a string, unless the class has elements.

        Args:
            classes: The flat classes of all the documents
        """
        tags: dict[str, set[str]] = defaultdict(set)
        for obj in classes:
            tags[obj.qname].update(attr.tag for attr in obj.attrs)

        for obj in classes:
            if obj.nillable and tags[obj.qname] <= {Tag.ATTRIBUTE}:
                tp = cls.build_attr_type("value", None)
                cls.build_attr(obj, "value", tp, None, Tag.SIMPLE_TYPE, value=None)
            elif (
                not obj.nillable
                and tags[obj.qname] - {Tag.ATTRIBUTE} == {Tag.SIMPLE_TYPE}
                and all(attr.tag == Tag.ATTRIBUTE for attr in obj.attrs)
            ):
                tp = cls.build_attr_type("value", "")
                cls.build_attr(obj, "value", tp, None, Tag.SIMPLE_TYPE)

    @classmethod
    def build_class(cls, element: AnyElement, parent_namespace: str | None) -> Class:
        """Build a Class instance for the given generic element.

        Args:
            element: The generic element to be mapped
            parent_namespace: The parent element namespace

        Returns:
            The mapped class instance.
        """
        assert element.qname is not None

        namespace, name = split_qname(element.qname)
        namespace = cls.select_namespace(namespace, parent_namespace)
        target = Class(
            qname=build_qname(namespace, name),
            namespace=namespace,
            tag=Tag.ELEMENT,
            location="",
        )

        cls.build_attributes(target, element, namespace)
        cls.build_elements(target, element, namespace)
        cls.build_text(target, element)

        return target

    @classmethod
    def build_attributes(
        cls,
        target: Class,
        element: AnyElement,
        namespace: str | None,
    ):
        """Build attributes for the given Class instance based on AnyElement attributes.

        Args:
            target: The target class instance
            element: The AnyElement containing attributes.
            namespace: The namespace.

        """
        for key, value in element.attributes.items():
            if key == QNames.XSI_NIL:
                target.nillable = value.strip() in ("true", "1")
            else:
                attr_type = cls.build_attr_type(key, value or None)
                cls.build_attr(target, key, attr_type, namespace, Tag.ATTRIBUTE)

    @classmethod
    def build_elements(
        cls,
        target: Class,
        element: AnyElement,
        namespace: str | None,
    ):
        """Build elements for the given Class instance based on AnyElement children.

        Args:
            target: The target class instance
            element: The AnyElement containing children.
            namespace: The namespace.
        """
        sequences = {
            index: number
            for number, group in enumerate(cls.sequential_groups(element), start=1)
            for index in group
        }
        for index, child in enumerate(element.children):
            if isinstance(child, AnyElement) and child.qname:
                if child.tail:
                    target.mixed = True

                if child.attributes or child.children:
                    inner = cls.build_class(child, namespace)
                    inner.parent = target
                    attr_type = AttrType(qname=inner.qname, forward=True)
                    target.inner.append(inner)
                else:
                    attr_type = cls.build_attr_type(child.qname, child.text or None)

                cls.build_attr(
                    target,
                    child.qname,
                    attr_type,
                    namespace,
                    Tag.ELEMENT,
                    sequences.get(index, 0),
                )

    @classmethod
    def build_text(cls, target: Class, element: AnyElement):
        """Build a text attr from the generic element text value.

        Args:
            target: The target class instance
            element: The AnyElement containing text content.
        """
        if element.text:
            attr_type = cls.build_attr_type("value", element.text)
            cls.build_attr(target, "value", attr_type, None, Tag.SIMPLE_TYPE)

            if any(attr.tag == Tag.ELEMENT for attr in target.attrs):
                target.mixed = True

    @classmethod
    def sequential_groups(cls, element: AnyElement) -> list[list[int]]:
        """Identify sequential groups of repeating attributes.

        Args:
            element: The generic element instance

        Returns:
            A list of lists of strongly connected children indexes.
        """
        groups = cls.group_repeating_attrs(element)
        return list(collections.connected_components(groups))

    @classmethod
    def group_repeating_attrs(cls, element: AnyElement) -> list[list[int]]:
        """Group repeating children in the given generic element.

        Args:
            element: The generic element instance

        Returns:
            A list of lists of children indexes.
        """
        counters = defaultdict(list)
        for index, child in enumerate(element.children):
            if isinstance(child, AnyElement) and child.qname:
                counters[child.qname].append(index)

        groups: list[list[int]] = []
        if len(counters) > 1:
            groups.extend(
                list(range(x[0], x[-1] + 1)) for x in counters.values() if len(x) > 1
            )
        return groups
