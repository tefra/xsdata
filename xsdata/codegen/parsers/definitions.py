import itertools
from dataclasses import dataclass
from typing import Any

from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.parsers.schema import SchemaParser
from xsdata.formats.dataclass.parsers.bases import Parsed
from xsdata.formats.dataclass.parsers.mixins import XmlNode
from xsdata.formats.types import T
from xsdata.models import wsdl
from xsdata.utils.namespaces import build_qname


@dataclass
class DefinitionsParser(SchemaParser):
    """Parse a wsdl document into data models."""

    def start(
        self,
        clazz: type[T] | None,
        queue: list[XmlNode],
        objects: list[Parsed],
        qname: str,
        attrs: dict,
        ns_map: dict,
    ) -> None:
        """Build and queue the XmlNode for the starting element.

        Override to reject documents that are not wsdl 1.1 definitions.

        Args:
            clazz: The target class type, auto locate if omitted
            queue: The XmlNode queue list
            objects: The list of all intermediate parsed objects
            qname: The element qualified name
            attrs: The element attributes
            ns_map: The element namespace prefix-URI map

        Raises:
            CodegenError: If the root element is not a wsdl 1.1 definitions.
        """
        meta = wsdl.Definitions.Meta
        if not queue and qname != build_qname(meta.namespace, meta.name):
            raise CodegenError(
                "Unsupported WSDL document",
                location=self.location,
                root=qname,
                help="Only WSDL 1.1 definitions are supported",
            )

        super().start(clazz, queue, objects, qname, attrs, ns_map)

    def end(
        self,
        queue: list[XmlNode],
        objects: list[Parsed],
        qname: str,
        text: str | None,
        tail: str | None,
    ) -> Any:
        """Parse the last xml node and bind any intermediate objects.

        Override parent method to set source location in every
        wsdl element, and the target namespace in the top level ones.

        Args:
            queue: The XmlNode queue list
            objects: The list of all intermediate parsed objects
            qname: The element qualified name
            text: The element text content
            tail: The element tail content

        Returns:
            Whether the binding process was successful.
        """
        obj = super().end(queue, objects, qname, text, tail)
        if isinstance(obj, wsdl.WsdlElement):
            obj.location = self.location

        if isinstance(obj, wsdl.Definitions):
            for child in itertools.chain(
                obj.messages, obj.port_types, obj.bindings, obj.services
            ):
                child.target_namespace = obj.target_namespace

        return obj

    def end_import(self, obj: T) -> None:
        """End import element entrypoint.

        Resolve the location path of import elements.

        Args:
            obj: The wsdl import element.
        """
        if isinstance(obj, wsdl.Import) and self.location:
            obj.location = self.resolve_path(obj.location)
