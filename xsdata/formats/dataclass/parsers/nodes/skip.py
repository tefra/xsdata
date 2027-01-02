from xsdata.formats.dataclass.parsers.mixins import XmlNode
from xsdata.formats.dataclass.parsers.utils import ParserUtils


class SkipNode(XmlNode):
    """Utility node to skip parsing unknown or ignored properties.

    Args:
        mixed: Specifies if the element is inside mixed content
    """

    __slots__ = ("mixed",)

    def __init__(self, mixed: bool = False):
        """Initialize the xml node."""
        self.mixed = mixed

    def child(self, qname: str, attrs: dict, ns_map: dict, position: int) -> XmlNode:
        """Skip nodes children are skipped as well."""
        return SkipNode() if self.mixed else self

    def bind(
        self, qname: str, text: str | None, tail: str | None, objects: list
    ) -> bool:
        """Skip nodes only keep the text after them in mixed content."""
        if self.mixed:
            tail = ParserUtils.normalize_content(tail, mixed=True)
            if tail:
                objects.append((None, tail))

        return False
