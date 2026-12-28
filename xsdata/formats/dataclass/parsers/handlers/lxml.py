from collections.abc import Iterable
from typing import Any

from lxml import etree

from xsdata.exceptions import XmlHandlerError
from xsdata.formats.dataclass.parsers.mixins import XmlHandler
from xsdata.models.enums import EventType

EVENTS = (EventType.START, EventType.END, EventType.START_NS)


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
            tree = etree.parse(source, base_url=self.parser.config.base_url)  # nosec
            tree.xinclude()
            ctx = iterwalk(tree)
        else:
            ctx = etree.iterparse(
                source,
                EVENTS,
                recover=True,
                remove_comments=True,
                remove_pis=True,
                load_dtd=self.parser.config.load_dtd,
                resolve_entities=self.parser.config.resolve_entities,
            )

        return self.process_context(ctx, ns_map)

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
