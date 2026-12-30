from collections.abc import Callable, Iterable
from typing import Any

from lxml import etree

from xsdata.exceptions import ParserError, XmlHandlerError
from xsdata.formats.dataclass.parsers.mixins import XmlHandler
from xsdata.models.enums import EventType

EVENTS = (EventType.START, EventType.END, EventType.START_NS)


class Utf8Stream:
    """Read a text stream as UTF-8 bytes, lxml only accepts bytes.

    Args:
        stream: The text stream

    Attributes:
        name: The file name, lxml uses it to find relative XIncludes
        started: Whether the first characters were read
    """

    def __init__(self, stream: Any) -> None:
        """Initialize the stream."""
        self.stream = stream
        self.name = getattr(stream, "name", None)
        self.started = False

    def read(self, size: int = -1) -> bytes:
        """Read up to size characters, encoded as UTF-8."""
        text = self.stream.read(size)
        if not self.started:
            # lxml on Windows can fail on the byte order mark
            text = text.removeprefix("\ufeff")
            self.started = True

        return text.encode()


class IncludeResolver(etree.Resolver):
    """Load the files of XML inclusions, libxml2 ignores most parser options."""

    def __init__(self, load: Callable[[str], Any]) -> None:
        """Initialize the resolver."""
        self.load = load
        self.error: SyntaxError | None = None

    def resolve(self, system_url: str, public_id: str, context: Any) -> Any:
        """Return the loaded file, libxml2 handles a missing or broken one."""
        self.error = None
        try:
            tree = self.load(system_url)
        except SyntaxError as e:
            # libxml2 only says that it can't load the file
            self.error = e
            raise

        content = etree.tostring(tree)
        return self.resolve_string(content, context, base_url=system_url)


class LxmlEventHandler(XmlHandler):
    """An lxml event handler."""

    def parse(self, source: Any, ns_map: dict[str | None, str]) -> Any:
        """Parse the source XML document.

        Args:
            source: The xml source, can be a file resource or an input stream,
                or a lxml tree/element.
            ns_map: A namespace prefix-URI recorder map

        Returns:
            An instance of the class type representing the parsed content.
        """
        if isinstance(source, (etree._ElementTree, etree._Element)):
            ctx = iterwalk(source)
        elif self.parser.config.process_xinclude:
            tree = self.load(source, self.parser.config.base_url)
            resolver = IncludeResolver(self.load)
            tree.parser.resolvers.add(resolver)
            try:
                tree.xinclude()
            except etree.XIncludeError as e:
                raise ParserError(resolver.error or e)
            ctx = iterwalk(tree)
        else:
            ctx = self.stream(source)

        return self.process_context(ctx, ns_map)

    def load(self, source: Any, base_url: str | None = None) -> Any:
        """Load a file or stream, for XML inclusions.

        Args:
            source: The xml source, can be a file resource or an input stream
            base_url: The location of the source, if it has none

        Returns:
            The lxml tree
        """
        source, encoding = decode(source)
        config = self.parser.config
        parser = etree.XMLParser(  # NOSONAR
            encoding=encoding,
            recover=config.recover,
            huge_tree=config.huge_tree,
            resolve_entities=config.resolve_entities or "internal",
        )
        return etree.parse(source, parser, base_url=base_url)  # nosec

    def stream(self, source: Any) -> Iterable[tuple[str, Any]]:
        """Read the events of a file or stream, without loading all of it.

        Args:
            source: The xml source, can be a file resource or an input stream

        Returns:
            The iterable lxml context
        """
        source, encoding = decode(source)
        config = self.parser.config
        return etree.iterparse(
            source,
            EVENTS,
            recover=config.recover,
            remove_comments=True,
            remove_pis=True,
            load_dtd=config.load_dtd,
            # False also drops the entities with their text in the document
            resolve_entities=config.resolve_entities or "internal",
            encoding=encoding,
            huge_tree=config.huge_tree,
        )

    def process_context(
        self,
        context: Iterable[tuple[str, Any]],
        ns_map: dict[str | None, str],
    ) -> Any:
        """Iterate context and push events to main parser.

        Args:
            context: The iterable lxml context
            ns_map: A namespace prefix-URI recorder map

        Returns:
            An instance of the class type representing the parsed content.
        """
        ended = element = None
        try:
            for event, element in context:
                # The tail is complete only after the next event
                if ended is not None:
                    self.end(ended)
                    ended = None

                if event == EventType.START:
                    self.parser.start(
                        self.clazz,
                        self.queue,
                        self.objects,
                        element.tag,
                        element.attrib,
                        element.nsmap,
                    )
                elif event == EventType.END:
                    ended = element
                elif event == EventType.START_NS:
                    prefix, uri = element
                    self.parser.register_namespace(ns_map, prefix or None, uri)
                else:
                    raise XmlHandlerError(f"Unhandled event: `{event}`.")

            if ended is not None:
                self.end(ended)
        except Exception as e:
            failed = element if ended is None else ended
            line = getattr(failed, "sourceline", None)
            # libxml2 gives 65535 when it can't tell a line after that
            if line not in (None, 65535):
                e.add_note(f"line {line}")
            raise

        return self.objects[-1][1] if self.objects else None


def decode(source: Any) -> tuple[Any, str | None]:
    """Wrap text streams for lxml and return the encoding to use.

    Args:
        source: The xml source

    Returns:
        The source and its encoding, or None to use the declared one.
    """
    # Only text streams have it, their declared encoding doesn't apply
    if hasattr(source, "encoding"):
        return Utf8Stream(source), "utf-8"

    return source, None


def iterwalk(source: Any) -> Iterable[tuple[str, Any]]:
    """Walk an lxml tree or element without its comments and instructions.

    The tree keeps the text after a comment or a processing instruction apart
    from the text of the element, removing them joins the text again.

    Args:
        source: The lxml tree or element

    Returns:
        The iterable lxml context
    """
    etree.strip_tags(source, etree.Comment, etree.ProcessingInstruction)
    return etree.iterwalk(source, EVENTS)
