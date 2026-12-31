from io import TextIOBase
from xml.sax.saxutils import XMLGenerator, escape

from xsdata.formats.dataclass.serializers.config import SerializerConfig
from xsdata.formats.dataclass.serializers.mixins import XmlWriter
from xsdata.utils.namespaces import generate_prefix


class EncodedStream(TextIOBase):
    """Write the characters the encoding doesn't have as character references.

    Args:
        stream: The output text stream
        charset: The encoding of the document
    """

    def __init__(self, stream: TextIOBase, charset: str):
        """Initialize the stream."""
        self.stream = stream
        self.charset = charset

    def write(self, data: str) -> int:
        """Write the data to the output stream."""
        if not data.isascii():
            encoded = data.encode(self.charset, "xmlcharrefreplace")
            data = encoded.decode(self.charset)

        return self.stream.write(data)


class XmlEventWriter(XmlWriter):
    """Xml event writer based on `xml.sax.saxutils.XMLGenerator`.

    The writer converts sax events directly to xml output
    without storing any intermediate results in memory.

    Args:
        config: The serializer config instance
        output: The output stream to write the result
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

    __slots__ = ("current_level", "pending_end_element", "wrote_text")

    def __init__(self, config: SerializerConfig, output: TextIOBase, ns_map: dict):
        """Initialize the writer."""
        super().__init__(config, output, ns_map)

        self.current_level = 0
        self.pending_end_element = False
        self.wrote_text = False

    def build_handler(self) -> XMLGenerator:
        """Build the content handler instance.

        Returns:
            A xml generator content handler instance.
        """
        out = self.output
        encoding = self.config.encoding
        if not encoding.lower().startswith("utf"):
            out = EncodedStream(out, encoding)

        return XMLGenerator(
            out=out,
            encoding=encoding,
            short_empty_elements=True,
        )

    def reset_default_namespace(self) -> None:
        """Give attributes a named prefix before resetting the default namespace."""
        uri = self.ns_map.get(None)
        if not uri:
            return

        # XMLGenerator uses the last prefix for a URI for both elements and
        # attributes, but unprefixed attributes are always unqualified.
        if any(ns == uri for ns, _ in self.attrs) and not any(
            prefix and ns == uri for prefix, ns in self.ns_map.items()
        ):
            generate_prefix(uri, self.ns_map)

        super().reset_default_namespace()

    def start_tag(self, qname: str) -> None:
        """Start tag notification receiver.

        The receiver will flush the start of any pending element, create
        new namespaces context and queue the current tag for generation.

        The receiver will also write the necessary whitespace if
        pretty print is enabled.

        Args:
            qname: The qualified name of the starting element
        """
        super().start_tag(qname)

        if self.config.indent:
            if self.current_level and not self.wrote_text:
                self.handler.ignorableWhitespace("\n")
                self.handler.ignorableWhitespace(
                    self.config.indent * self.current_level
                )

            self.current_level += 1
            self.pending_end_element = False
            self.wrote_text = False

    def end_tag(self, qname: str) -> None:
        """End tag notification receiver.

        The receiver will flush if pending the start of the element, end
        the element, its tail content and its namespaces prefix mapping
        and current context.

        The receiver will also write the necessary whitespace if
        pretty print is enabled.

        Args:
            qname: The qualified name of the element
        """
        if not self.config.indent:
            super().end_tag(qname)
            return

        self.current_level -= 1
        if self.pending_end_element and not self.wrote_text:
            self.handler.ignorableWhitespace("\n")
            self.handler.ignorableWhitespace(self.config.indent * self.current_level)

        self.wrote_text = False
        super().end_tag(qname)

        self.pending_end_element = True
        if not self.current_level:
            self.handler.ignorableWhitespace("\n")

    def set_characters(self, data: str) -> None:
        """Write text and skip the next indentation, so mixed content stays intact.

        Carriage returns are written as character references, because
        parsers read a literal one as a newline.
        """
        self.wrote_text = True
        if "\r" in data:
            # characters() would escape the ampersand of the reference again
            self.handler.ignorableWhitespace(escape(data, {"\r": "&#13;"}))
        else:
            self.handler.characters(data)
