import itertools
import sys
from collections.abc import Iterator
from dataclasses import replace

from xsdata.codegen.models import Attr, AttrType, Class, Restrictions, Status
from xsdata.formats.dataclass.models.generics import AnyElement
from xsdata.logger import logger
from xsdata.models.enums import DataType, Namespace, NamespaceType, Tag
from xsdata.models.wsdl import (
    Binding,
    BindingMessage,
    BindingOperation,
    Definitions,
    Part,
    PortType,
    PortTypeMessage,
    PortTypeOperation,
    ServicePort,
)
from xsdata.utils import collections, namespaces, text


class DefinitionsMapper:
    """Map a definitions instance to message and service classes.

    Currently, only SOAP 1.1 and 1.2 bindings with rpc/document style
    are supported.
    """

    @classmethod
    def map(cls, definitions: Definitions) -> list[Class]:
        """Main entrypoint for this mapper.

        Iterates over their services and their ports and build
        the binding and service classes.

        Args:
            definitions: The definitions instance to map.

        Returns:
            The generated class instances
        """
        classes: list[Class] = []
        for service in definitions.services:
            # Merged definitions keep only the first target namespace
            namespace = service.target_namespace or definitions.target_namespace
            scope = replace(definitions, target_namespace=namespace)
            for port in service.ports:
                classes.extend(cls.map_port(scope, port))

        return classes

    @classmethod
    def map_port(cls, definitions: Definitions, port: ServicePort) -> Iterator[Class]:
        """Map a service port into binding and service classes.

        Match a ServicePort to a Binding and PortType object and
        delegate the process to the next entry point. Ports with
        a plain http binding are skipped.

        Args:
            definitions: The definitions instance
            port: The service port instance

        Yields:
            An iterator of class instances.
        """
        binding = definitions.find_binding(*port.resolve(port.binding))
        # Plain http bindings have no envelope, https://www.w3.org/TR/wsdl#_http
        if cls.has_extension(binding, "http://schemas.xmlsoap.org/wsdl/http/"):
            return

        port_type = definitions.find_port_type(*binding.resolve(binding.type))

        elements = itertools.chain(binding.extended_elements, port.extended_elements)
        config = cls.attributes(elements)

        yield from cls.map_binding(definitions, binding, port_type, config)

    @classmethod
    def binding_name(
        cls, definitions: Definitions, binding: Binding, port_type: PortType
    ) -> str:
        """Return the prefix for the binding class names.

        A SOAP 1.2 binding takes the binding name when a SOAP 1.1
        binding shares its port type, so their classes don't collide.

        Args:
            definitions: The definitions instance
            binding: The binding instance
            port_type: The port type instance

        Returns:
            The binding or port type name.
        """
        if cls.is_soap12(binding) and any(
            text.suffix(other.type) == port_type.name and not cls.is_soap12(other)
            for other in definitions.bindings
        ):
            return binding.name

        return port_type.name

    @classmethod
    def is_soap12(cls, binding: Binding) -> bool:
        """Return whether the binding is a SOAP 1.2 binding."""
        return cls.has_extension(binding, Namespace.SOAP12.uri)

    @classmethod
    def has_extension(cls, binding: Binding, uri: str) -> bool:
        """Return whether the binding has an extended element from the namespace."""
        return any(
            isinstance(element, AnyElement)
            and element.qname is not None
            and namespaces.target_uri(element.qname) == uri
            for element in binding.extended_elements
        )

    @classmethod
    def map_binding(
        cls,
        definitions: Definitions,
        binding: Binding,
        port_type: PortType,
        config: dict,
    ) -> Iterator[Class]:
        """Map binding operations into binding and service classes.

        Match every BindingOperation to a PortTypeOperation and
        delegate the process for each operation to the next entry point.

        Args:
            definitions: The definitions instance
            binding: The binding instance
            port_type: The port type instance
            config: Configuration dictionary

        Yields:
            An iterator of class instances.
        """
        name = cls.binding_name(definitions, binding, port_type)
        namespace = cls.envelope_namespace(binding)
        for operation in binding.unique_operations():
            cfg = config.copy()
            cfg.update(cls.attributes(operation.extended_elements))
            port_operation = port_type.find_operation(operation.name)

            yield from cls.map_binding_operation(
                definitions, operation, port_operation, cfg, name, namespace
            )

    @classmethod
    def map_binding_operation(
        cls,
        definitions: Definitions,
        binding_operation: BindingOperation,
        port_type_operation: PortTypeOperation,
        config: dict,
        name: str,
        namespace: str | None,
    ) -> Iterator[Class]:
        """Map a binding operation to a service and binding classes.

        Convert a BindingOperation to a service class and delegate
        the process of all the message classes to the next entry point.

        Args:
            definitions: The definitions instance
            binding_operation: The binding operation instance
            port_type_operation: The port type operation instance
            config: Configuration dictionary
            name: The binding class names prefix
            namespace: The envelope namespace

        Yields:
            An iterator of class instances.
        """
        attrs = [
            cls.build_attr(key, str(DataType.STRING), native=True, default=config[key])
            for key in sorted(config.keys(), key=len)
            if config[key]
        ]

        style = config.get("style", "document")
        name = f"{name}_{binding_operation.name}"
        operation_messages = cls.map_binding_operation_messages(
            definitions,
            binding_operation,
            port_type_operation,
            name,
            style,
            namespace,
        )
        for message_class in operation_messages:
            yield message_class
            # Only Envelope classes need to be added in service input/output
            if message_class.meta_name:
                message_type = message_class.name.split("_")[-1]
                attrs.append(
                    cls.build_attr(
                        message_type, message_class.qname, reference=message_class.ref
                    )
                )

        assert binding_operation.location is not None

        yield Class(
            qname=namespaces.build_qname(definitions.target_namespace, name),
            status=Status.FLATTENED,
            tag=type(binding_operation).__name__,
            location=binding_operation.location,
            ns_map=binding_operation.ns_map,
            attrs=attrs,
        )

    @classmethod
    def map_binding_operation_messages(
        cls,
        definitions: Definitions,
        binding_operation: BindingOperation,
        port_type_operation: PortTypeOperation,
        name: str,
        style: str,
        namespace: str | None,
    ) -> Iterator[Class]:
        """Map the binding operation messages to binding classes.

        Args:
            definitions: The definitions instance
            binding_operation: The binding operation instance
            port_type_operation: The port type operation instance
            name: The operation name
            style: The operation style
            namespace: The operation namespace

        Yields:
            An iterator of class instances.
        """
        messages: list[tuple[str, BindingMessage, PortTypeMessage, str]] = []

        if binding_operation.input:
            messages.append(
                (
                    "input",
                    binding_operation.input,
                    port_type_operation.input,
                    binding_operation.name,
                )
            )

        if binding_operation.output:
            messages.append(
                (
                    "output",
                    binding_operation.output,
                    port_type_operation.output,
                    f"{binding_operation.name}Response",
                )
            )

        for suffix, binding_message, port_type_message, operation_name in messages:
            if style == "rpc":
                yield cls.build_message_class(
                    definitions, binding_message, port_type_message
                )

            target = cls.build_envelope_class(
                definitions,
                binding_message,
                port_type_message,
                f"{name}_{suffix}",
                style,
                namespace,
                operation_name,
            )

            if suffix == "output":
                cls.build_envelope_fault(definitions, port_type_operation, target)

            yield target

    @classmethod
    def build_envelope_fault(
        cls,
        definitions: Definitions,
        port_type_operation: PortTypeOperation,
        target: Class,
    ):
        """Add an inner message fault class with default fields.

        Args:
            definitions: The definitions instance
            port_type_operation: The port type operation instance
            target: The target class instance
        """
        ns_map: dict = {}
        body = next(inner for inner in target.inner if inner.name == "Body")
        fault_class = cls.build_inner_class(body, "Fault", target.namespace)

        detail_attrs: list[Attr] = []
        for fault in port_type_operation.faults:
            message = definitions.find_message(*fault.resolve(fault.message))
            detail_attrs.extend(cls.build_parts_attributes(message.parts, ns_map))

        if target.namespace == Namespace.SOAP12_ENV.uri:
            cls.build_soap12_fault(fault_class, detail_attrs)
        else:
            cls.build_soap11_fault(fault_class, detail_attrs)

        # A fault replaces the content of the body, and can leave out the header
        headers = (attr for attr in target.attrs if attr.name == "Header")
        for attr in itertools.chain(body.attrs, headers):
            attr.restrictions.min_occurs = 0

    @classmethod
    def build_soap11_fault(cls, fault_class: Class, detail_attrs: list[Attr]):
        """Add the SOAP 1.1 fault fields.

        Args:
            fault_class: The fault class instance
            detail_attrs: The fault detail attrs from the operation fault messages
        """
        # faultcode and faultstring are required, faultactor and detail are optional
        faultactor = cls.build_attr("faultactor", str(DataType.STRING), native=True)
        faultactor.restrictions.min_occurs = 0
        fault_class.attrs.extend(
            [
                cls.build_attr("faultcode", str(DataType.QNAME), native=True),
                cls.build_attr("faultstring", str(DataType.STRING), native=True),
                faultactor,
            ]
        )
        cls.build_fault_detail(fault_class, "detail", "", detail_attrs)

    @classmethod
    def build_soap12_fault(cls, fault_class: Class, detail_attrs: list[Attr]):
        """Add the SOAP 1.2 fault fields.

        Unlike SOAP 1.1, the fault children are qualified with the
        envelope namespace.

        Args:
            fault_class: The fault class instance
            detail_attrs: The fault detail attrs from the operation fault messages
        """
        code = cls.build_inner_class(fault_class, "Code")
        code.attrs.append(cls.build_soap12_attr("Value", DataType.QNAME))
        subcode = cls.build_inner_class(code, "Subcode")
        subcode.attrs.append(cls.build_soap12_attr("Value", DataType.QNAME))
        code.attrs[-1].restrictions.min_occurs = 0

        reason = cls.build_inner_class(fault_class, "Reason")
        reason_text = cls.build_soap12_attr("Text")
        reason_text.restrictions.max_occurs = sys.maxsize
        reason.attrs.append(reason_text)

        for name in ("Node", "Role"):
            fault_class.attrs.append(cls.build_soap12_attr(name, optional=True))

        cls.build_fault_detail(fault_class, "Detail", None, detail_attrs)

    @classmethod
    def build_fault_detail(
        cls,
        fault_class: Class,
        name: str,
        namespace: str | None,
        detail_attrs: list[Attr],
    ) -> None:
        """Add the optional fault detail, it can have any content.

        Args:
            fault_class: The fault class instance
            name: The detail element name
            namespace: The detail element namespace
            detail_attrs: The fault detail attrs from the operation fault messages
        """
        if detail_attrs:
            detail = cls.build_inner_class(fault_class, name, namespace)
            detail.attrs.extend(detail_attrs)
            cls.add_wildcard(detail)
            # SOAP faults contain one fault type
            for attr in detail_attrs:
                attr.restrictions.min_occurs = 0
        else:
            detail_attr = cls.build_attr(name, str(DataType.ANY_TYPE), native=True)
            detail_attr.namespace = namespace
            fault_class.attrs.append(detail_attr)

        fault_class.attrs[-1].restrictions.min_occurs = 0

    @classmethod
    def build_soap12_attr(
        cls,
        name: str,
        data_type: DataType = DataType.STRING,
        optional: bool = False,
    ) -> Attr:
        """Build a native attr qualified with the parent namespace.

        Args:
            name: The attr name
            data_type: The attr data type
            optional: Whether the attr is optional

        Returns:
            The new attr instance.
        """
        attr = cls.build_attr(name, str(data_type), native=True)
        attr.namespace = None
        if optional:
            attr.restrictions.min_occurs = 0

        return attr

    @classmethod
    def build_envelope_class(
        cls,
        definitions: Definitions,
        binding_message: BindingMessage,
        port_type_message: PortTypeMessage,
        name: str,
        style: str,
        namespace: str | None,
        operation: str,
    ) -> Class:
        """Map the binding message to an envelope class.

        Args:
            definitions: The definitions instance
            binding_message: The port type message instance
            port_type_message: The port type message instance
            name: The class name
            style: The operation style e.g. rpc
            namespace: The operation namespace
            operation: The name of the rpc style wrapper element

        Returns:
            The class instance.
        """
        assert binding_message.location is not None

        target = Class(
            qname=namespaces.build_qname(definitions.target_namespace, name),
            meta_name="Envelope",
            tag=Tag.BINDING_MESSAGE,
            location=binding_message.location,
            ns_map=binding_message.ns_map,
            namespace=namespace,
        )
        message_name, message_ns = port_type_message.resolve(port_type_message.message)
        message = namespaces.build_qname(message_ns, message_name)

        # The soap envelope Header must precede the Body
        extended = sorted(
            cls.soap_elements(binding_message.extended),
            key=lambda x: namespaces.local_name(x.qname or "") != "header",
        )
        for ext in extended:
            assert ext.qname is not None
            class_name = namespaces.local_name(ext.qname).title()
            inner = cls.build_inner_class(target, class_name)

            if style == "rpc" and class_name == "Body":
                namespace = ext.attributes.get("namespace")
                attrs = cls.map_port_type_message(
                    operation, port_type_message, namespace
                )
            else:
                attrs = cls.map_binding_message_parts(
                    definitions, message, ext, inner.ns_map
                )

            inner.attrs.extend(attrs)

        if target.namespace:
            header = collections.first(x for x in target.inner if x.name == "Header")
            cls.add_wildcard(header or cls.build_optional_header(target))

        return target

    @classmethod
    def soap_elements(cls, elements: list[object]) -> Iterator[AnyElement]:
        """Yield the soap headers and bodies, also inside a multipart message.

        Args:
            elements: The extended elements of a binding message
        """
        for element in elements:
            if not isinstance(element, AnyElement):
                continue

            if namespaces.local_name(element.qname or "") in ("header", "body"):
                yield element
            else:
                yield from cls.soap_elements(element.children)

    @classmethod
    def build_optional_header(cls, target: Class) -> Class:
        """Add an optional header to an envelope class.

        The soap envelope Header is optional, even when the binding
        doesn't describe it.

        Args:
            target: The envelope class instance

        Returns:
            The header class instance.
        """
        header = cls.build_inner_class(target, "Header")
        target.attrs[-1].restrictions.min_occurs = 0
        target.attrs.insert(0, target.attrs.pop())

        return header

    @classmethod
    def add_wildcard(cls, target: Class) -> None:
        """Add a wildcard for the content the definitions don't describe.

        Messages can have more headers and fault details than their binding,
        https://www.ws-i.org/Profiles/BasicProfile-1.1.html R2739 and R2742.

        Args:
            target: The header or fault detail class instance
        """
        wildcard = cls.build_attr("any_element", str(DataType.ANY_TYPE), native=True)
        wildcard.tag = Tag.ANY
        wildcard.namespace = NamespaceType.ANY_NS
        wildcard.restrictions = Restrictions(min_occurs=0, max_occurs=sys.maxsize)
        target.attrs.append(wildcard)

    @classmethod
    def build_message_class(
        cls,
        definitions: Definitions,
        binding_message: BindingMessage,
        port_type_message: PortTypeMessage,
    ) -> Class:
        """Map the input/output message of a rpc style operation.

        The body can list the parts it has, the rest are headers.

        Args:
            definitions: The definitions instance
            binding_message: The binding message instance
            port_type_message: The port type message instance

        Returns:
            The class instance.
        """
        name, source_namespace = port_type_message.resolve(port_type_message.message)
        definition_message = definitions.find_message(name, source_namespace)
        ns_map = definition_message.ns_map.copy()
        parts = definition_message.parts
        for element in cls.soap_elements(binding_message.extended):
            if "parts" in element.attributes:
                names = element.attributes["parts"].split()
                parts = [part for part in parts if part.name in names]

        assert port_type_message.location is not None

        return Class(
            qname=namespaces.build_qname(source_namespace, name),
            namespace=source_namespace,
            status=Status.RAW,
            tag=Tag.ELEMENT,
            location=port_type_message.location,
            ns_map=ns_map,
            attrs=list(cls.build_parts_attributes(parts, ns_map)),
        )

    @classmethod
    def build_inner_class(
        cls, target: Class, name: str, namespace: str | None = None
    ) -> Class:
        """Build or retrieve an inner class.

        This helper will also create a forward reference attribute for
        the parent class.

        Args:
            target: The parent class instance
            name: The inner class name
            namespace: The inner class namespace

        Returns:
            The inner class instance.
        """
        inner = collections.first(inner for inner in target.inner if inner.name == name)
        if not inner:
            inner = Class(
                qname=namespaces.build_qname(target.target_namespace, name),
                tag=Tag.BINDING_MESSAGE,
                location=target.location,
                ns_map=target.ns_map.copy(),
            )
            attr = cls.build_attr(name, inner.qname, forward=True, namespace=namespace)

            inner.parent = target
            target.inner.append(inner)
            target.attrs.append(attr)

        return inner

    @classmethod
    def map_port_type_message(
        cls,
        operation: str,
        message: PortTypeMessage,
        namespace: str | None,
    ) -> Iterator[Attr]:
        """Build an attribute for the given port type message.

        Args:
            operation: The name of the rpc style wrapper element
            message: The port type message instance
            namespace: The operation namespace

        Yields:
            An iterator of class attrs.
        """
        prefix, name = text.split(message.message)
        source_namespace = message.ns_map.get(prefix)

        yield cls.build_attr(
            operation,
            qname=namespaces.build_qname(source_namespace, name),
            namespace=namespace,
        )

    @classmethod
    def map_binding_message_parts(
        cls, definitions: Definitions, message: str, extended: AnyElement, ns_map: dict
    ) -> Iterator[Attr]:
        """Find a Message instance and map its parts to attrs.

        Args:
            definitions: The definitions instance
            message: The message qualified name
            extended: The related extended element
            ns_map: The namespace prefix-URI map

        Yields:
            An iterator of class attrs.
        """
        parts = []
        if "part" in extended.attributes:
            parts.append(extended.attributes["part"])
        elif "parts" in extended.attributes:
            parts.extend(extended.attributes["parts"].split())

        qname = extended.attributes.get("message", message)
        namespace, name = namespaces.split_qname(qname)
        definition_message = definitions.find_message(name, namespace)
        message_parts = definition_message.parts

        if parts:
            message_parts = [part for part in message_parts if part.name in parts]

        yield from cls.build_parts_attributes(message_parts, ns_map)

    @classmethod
    def build_parts_attributes(cls, parts: list[Part], ns_map: dict) -> Iterator[Attr]:
        """Build attributes for the given list of parts.

        Args:
            parts: A list of part instances
            ns_map: The namespace prefix-URI map

        Yields:
            An iterator of class attrs.
        """
        for part in parts:
            if part.element:
                prefix, type_name = text.split(part.element)
                name = type_name
            elif part.type:
                prefix, type_name = text.split(part.type)
                name = part.name
            else:
                logger.warning("Skip untyped message part %s", part.name)
                continue

            ns_map.update(part.ns_map)
            namespace = part.ns_map.get(prefix)
            type_qname = namespaces.build_qname(namespace, type_name)
            native = namespace == Namespace.XS.uri
            # If part has a type it could reference an element or a complex type or
            # a simple type, we can't make that detection yet, postpone it till the
            # classes processing.
            namespace = "##lazy" if part.type else namespace
            yield cls.build_attr(name, type_qname, namespace=namespace, native=native)

    @classmethod
    def envelope_namespace(cls, binding: Binding) -> str | None:
        """Return the envelope namespace by the soap version of the binding.

        Args:
            binding: The binding instance

        Returns:
            The envelope namespace string or None if the binding is not soap.
        """
        if cls.is_soap12(binding):
            return Namespace.SOAP12_ENV.uri

        if cls.has_extension(binding, Namespace.SOAP11.uri):
            return Namespace.SOAP_ENV.uri

        return None

    @classmethod
    def attributes(cls, elements: Iterator[AnyElement]) -> dict:
        """Return all attributes from all extended elements as a dictionary.

        Args:
            elements: An iterator of generic elements

        Returns:
            A key-value mapping of the xml attributes.
        """
        return {
            namespaces.local_name(qname): value
            for element in elements
            if isinstance(element, AnyElement)
            for qname, value in element.attributes.items()
        }

    @classmethod
    def build_attr(
        cls,
        name: str,
        qname: str,
        native: bool = False,
        forward: bool = False,
        namespace: str | None = None,
        default: str | None = None,
        reference: int = 0,
    ) -> Attr:
        """Helper method to build an attr instance.

        Args:
            name: The attr name
            qname: The attr qualified name
            native: Whether the type is native
            forward: Whether the type is a forward reference
            namespace: The attr namespace
            default: The attr default value
            reference: The class id reference, if any

        Returns:
            The new attr instance.
        """
        occurs = 1 if default is not None else None
        if native:
            namespace = ""

        return Attr(
            tag=Tag.ELEMENT,
            name=name,
            namespace=namespace,
            default=default,
            types=[
                AttrType(
                    qname=qname, forward=forward, native=native, reference=reference
                )
            ],
            restrictions=Restrictions(min_occurs=occurs, max_occurs=occurs),
        )
