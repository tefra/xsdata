from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from typing import Any, cast

from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.parsers import nodes
from xsdata.formats.dataclass.parsers.mixins import (
    EventsHandler,
    PushParser,
    XmlHandler,
    XmlNode,
    split_records,
)
from xsdata.formats.dataclass.parsers.utils import ParserUtils
from xsdata.formats.types import T

Parsed = tuple[str | None, Any]


@dataclass
class NodeParser(PushParser):
    """Bind xml nodes to data classes.

    Args:
        context: The models context instance
        handler: The xml handler class
        parent_ns: The inherited namespace of the root element

    Attributes:
        ns_map: The parsed namespace prefix-URI map
    """

    context: XmlContext = field(default_factory=XmlContext)
    handler: type[XmlHandler] = field(default=EventsHandler)
    parent_ns: str | None = None

    def parse(
        self,
        source: Any,
        clazz: type[T] | None = None,
        ns_map: dict[str | None, str] | None = None,
    ) -> T:
        """Parse the input file or stream into the target class type.

        If no clazz is provided, the binding context will try
        to locate it from imported dataclasses.

        Args:
            source: The source file or stream object to parse
            clazz: The target class type to parse the source bytes object
            ns_map: A namespace prefix-URI map to record prefixes during parsing

        Returns:
            An instance of the specified class representing the parsed content.
        """
        handler = self.handler(clazz=clazz, parser=self)

        try:
            ns_map = self.ns_map if ns_map is None else ns_map
            result = handler.parse(source, ns_map)
        except SyntaxError as e:
            raise ParserError(e)

        if result is not None:
            return result

        target_class = clazz.__name__ if clazz else ""
        raise ParserError(f"Failed to create target class `{target_class}`")

    def iterparse(
        self,
        source: Any,
        clazz: type[T],
        qname: str | None = None,
    ) -> Iterator[T]:
        """Parse the records of a big document one by one.

        Only one record at a time is in memory. If a record has more records
        inside, they are part of it.

        Args:
            source: The source file or stream object to parse
            clazz: The class type of the records
            qname: The qualified name of the record elements, if it's not
                the one of the class

        Yields:
            An instance of the class for each record.
        """
        if self.config.process_xinclude:
            raise ParserError("XML inclusions are not supported by iterparse")

        parser = self
        if qname is None:
            qname = self.context.build(clazz, globalns=self.config.globalns).qname
        elif self.config.fail_on_unexpected_root:
            # The name comes from the caller, not from the class
            config = replace(self.config, fail_on_unexpected_root=False)
            parser = replace(self, config=config)

        try:
            context = self.handler(clazz=clazz, parser=parser).stream(source)
            for record in split_records(context, qname):
                handler = self.handler(clazz=clazz, parser=parser)
                yield handler.process_context(record, {})
        except SyntaxError as e:
            raise ParserError(e)

    def start(
        self,
        clazz: type | None,
        queue: list[XmlNode],
        objects: list[Parsed],
        qname: str,
        attrs: dict,
        ns_map: dict,
    ) -> None:
        """Build and queue the XmlNode for the starting element.

        Args:
            clazz: The target class type, auto locate if omitted
            queue: The XmlNode queue list
            objects: The list of all intermediate parsed objects
            qname: The element qualified name
            attrs: The element attributes
            ns_map: The element namespace prefix-URI map
        """
        try:
            item = queue[-1]
            if isinstance(item, nodes.ElementNode) and qname in item.meta.wrappers:
                item.reject_attrs(attrs, qname)
                child = cast(XmlNode, nodes.WrapperNode(parent=item, qname=qname))
            else:
                child = item.child(qname, attrs, ns_map, len(objects))
        except IndexError:
            if clazz and self.config.fail_on_unexpected_root:
                expected = self.context.build(
                    clazz, self.parent_ns, globalns=self.config.globalns
                ).qname
                if expected != qname:
                    raise ParserError(
                        f"Root element `{qname}` doesn't match `{expected}`"
                    )

            xsi_type = ParserUtils.xsi_type(attrs, ns_map)

            clazz = self.find_root_clazz(
                clazz=clazz,
                qname=qname,
                attrs=attrs,
                ns_map=ns_map,
                xsi_type=xsi_type,
            )
            # Exit if we still have no binding model
            if clazz is None:
                raise ParserError(f"No class found matching root: {qname}")

            meta = self.context.fetch(
                clazz,
                self.parent_ns,
                xsi_type=xsi_type,
                globalns=self.config.globalns,
            )
            if xsi_type is None or meta.qname == qname:
                derived_factory = None
            else:
                derived_factory = self.context.class_type.derived_element

            xsi_nil = ParserUtils.xsi_nil(attrs)

            child = nodes.ElementNode(
                position=0,
                meta=meta,
                config=self.config,
                attrs=attrs,
                ns_map=ns_map,
                context=self.context,
                derived_factory=derived_factory,
                xsi_type=xsi_type if derived_factory else None,
                xsi_nil=xsi_nil,
            )

        queue.append(child)

    def end(
        self,
        queue: list[XmlNode],
        objects: list[Parsed],
        qname: str,
        text: str | None,
        tail: str | None,
    ) -> bool:
        """Parse the last xml node and bind any intermediate objects.

        Args:
            queue: The XmlNode queue list
            objects: The list of all intermediate parsed objects
            qname: The element qualified name
            text: The element text content
            tail: The element tail content

        Returns:
            Whether the binding process was successful.
        """
        item = queue.pop()
        return item.bind(qname, text, tail, objects)

    def find_root_clazz(
        self,
        clazz: type | None,
        qname: str,
        attrs: dict,
        ns_map: dict,
        xsi_type: str | None,
    ) -> type | None:
        """Obtain the root clazz, maybe from the provided clazz.

        Args:
            clazz: The root class type, auto locate if omitted
            qname: Qualified name
            attrs: Attribute key-value map
            ns_map: Namespace prefix-URI map
            xsi_type: The xsi:type of the object
        Returns:
            The root class.
        """
        # Match element qname directly
        if clazz is None:
            clazz = self.context.find_type(qname)

        # Root is xs:anyType try xsi:type
        if clazz is None and xsi_type:
            clazz = self.context.find_type(xsi_type)

        return clazz
