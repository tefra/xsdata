import contextlib
import os
from collections.abc import Iterable, Iterator
from typing import Any, Final
from urllib.request import pathname2url, url2pathname
from xml.etree import ElementInclude as xinclude
from xml.etree import ElementTree as etree
from xml.parsers import expat

from xsdata.exceptions import ParserError, XmlHandlerError
from xsdata.formats.dataclass.parsers.mixins import XmlHandler
from xsdata.models.enums import EventType
from xsdata.utils import namespaces

EVENTS: Final = (EventType.START, EventType.END, EventType.START_NS)


class XmlEventHandler(XmlHandler):
    """A native xml event handler.

    Attributes:
        started: The number of elements that started so far
    """

    started: int = 0

    def parse(self, source: Any, ns_map: dict[str | None, str]) -> Any:
        """Parse the source XML document.

        Args:
            source: The xml source, can be a file resource or an input stream,
                or a xml tree/element.
            ns_map: A namespace prefix-URI recorder map

        Returns:
            An instance of the class type representing the parsed content.
        """
        if isinstance(source, etree.ElementTree):
            source = source.getroot()

        if isinstance(source, etree.Element):
            ctx = iterwalk(source, {})
        elif self.parser.config.process_xinclude:
            # Only text streams have it, their declared encoding doesn't apply
            is_text = hasattr(source, "encoding")
            parser = etree.XMLParser(encoding="utf-8") if is_text else None  # nosec
            try:
                root = etree.parse(source, parser).getroot()  # nosec
            except (LookupError, ValueError) as e:
                raise ParserError(e)

            base_url = get_base_url(self.parser.config.base_url, source)
            try:
                xinclude.include(root, xinclude_loader, base_url)
            except (OSError, LookupError, ValueError) as e:
                raise ParserError(e)
            ctx = iterwalk(root, {})
        elif not hasattr(source, "read"):
            with open(source, "rb") as stream:
                return self.parse_stream(stream, ns_map)
        else:
            return self.parse_stream(source, ns_map)

        return self.process_context(ctx, ns_map)

    def parse_stream(self, stream: Any, ns_map: dict[str | None, str]) -> Any:
        """Parse the stream and add the line number to any error.

        Args:
            stream: The xml input stream
            ns_map: A namespace prefix-URI recorder map

        Returns:
            An instance of the class type representing the parsed content.
        """
        seekable = hasattr(stream, "seekable") and stream.seekable()
        position = stream.tell() if seekable else 0
        try:
            return self.process_context(self.stream(stream), ns_map)
        except SyntaxError:
            raise
        except Exception as e:
            if seekable and self.started:
                stream.seek(position)
                line = find_line(stream, self.started, len(self.queue))
                e.add_note(f"line {line}")
            raise

    def stream(self, source: Any) -> Iterable[tuple[str, Any]]:
        """Read the events of a file or stream, without loading all of it.

        Args:
            source: The xml source, can be a file resource or an input stream

        Returns:
            The iterable xml context
        """
        try:
            yield from etree.iterparse(source, EVENTS)  # nosec
        except (LookupError, ValueError) as e:
            raise ParserError(e)

    def process_context(
        self, context: Iterable[tuple[str, Any]], ns_map: dict[str | None, str]
    ) -> Any:
        """Iterate context and push events to main parser.

        Args:
            context: The iterable xml context
            ns_map: A namespace prefix-URI recorder map

        Returns:
            An instance of the class type representing the parsed content.
        """
        ns_maps: list[dict[str | None, str]] = [{}]
        element_ns_map: dict[str | None, str] = {}
        ended = None
        for event, element in context:
            # The tail is complete only after the next event
            if ended is not None:
                self.end(ended)
                ended = None

            if event == EventType.START:
                self.started += 1
                if len(self.queue) >= 256:
                    raise ParserError("Maximum element depth of 256 exceeded")

                if element_ns_map:
                    ns_maps.append(ns_maps[-1] | element_ns_map)
                    element_ns_map = {}
                else:
                    ns_maps.append(ns_maps[-1])

                self.parser.start(
                    self.clazz,
                    self.queue,
                    self.objects,
                    element.tag,
                    element.attrib,
                    ns_maps[-1],
                )
            elif event == EventType.END:
                ended = element
                ns_maps.pop()
            elif event == EventType.START_NS:
                prefix, uri = element
                prefix = prefix or None
                element_ns_map[prefix] = uri
                self.parser.register_namespace(ns_map, prefix, uri)

            else:
                raise XmlHandlerError(f"Unhandled event: `{event}`.")

        if ended is not None:
            self.end(ended)

        return self.objects[-1][1] if self.objects else None


def find_line(stream: Any, started: int, depth: int) -> int:
    """Find the line of an element, the native elements don't have it.

    Args:
        stream: The xml input stream
        started: The number of elements to read
        depth: The depth of the element, still open after reading them

    Returns:
        The line where the element starts.
    """
    parser = expat.ParserCreate()
    lines: list[int] = []

    def start(*_: Any) -> None:
        nonlocal started
        lines.append(parser.CurrentLineNumber)
        started -= 1
        if not started:
            raise StopIteration

    parser.StartElementHandler = start
    parser.EndElementHandler = lambda _: lines.pop()
    with contextlib.suppress(StopIteration):
        while True:
            data = stream.read(65536)
            parser.Parse(data, not data)

    return lines[: depth + 1][-1]


def iterwalk(element: etree.Element, ns_map: dict) -> Iterator[tuple[str, Any]]:
    """Walk over the element tree and emit events.

    The ElementTree doesn't preserve the original namespace prefixes, we
    have to generate new ones.

    Args:
        element: The etree element instance
        ns_map: The namespace prefix-URI mapping

    Yields:
        An iterator of events
    """
    uri = namespaces.target_uri(element.tag)
    if uri is not None:
        prefix = namespaces.load_prefix(uri, ns_map)
        yield EventType.START_NS, (prefix, uri)

    yield EventType.START, element

    for child in element:
        yield from iterwalk(child, ns_map)

    yield EventType.END, element


def get_base_url(base_url: str | None, source: Any) -> str:
    """Return the base url of the source, as a URI.

    Args:
        base_url: The base url from the parser config
        source: The xml source input

    Returns:
        The base url from the config, or the location of the source,
        or the current directory if the source has no file name.
    """
    is_path = isinstance(source, (str, bytes, os.PathLike))
    name = base_url or (source if is_path else getattr(source, "name", "."))
    if isinstance(name, str) and "://" in name:
        return name

    # The name of a stream can also be a file descriptor
    path = os.fsdecode(name) if isinstance(name, (str, bytes, os.PathLike)) else "."
    return "file:" + pathname2url(os.path.join(os.getcwd(), path))


def xinclude_loader(href: Any, parse: Any, encoding: str | None = None) -> Any:
    """Load an inclusion, the default loader can't open file URIs."""
    path = url2pathname(href.removeprefix("file:"))
    return xinclude.default_loader(path, parse, encoding)
