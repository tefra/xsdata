from xsdata.formats.dataclass.parsers.handlers.native import XmlEventHandler
from xsdata.formats.dataclass.parsers.mixins import XmlHandler

try:
    # Python never postpones imports inside a try block, but it can postpone
    # the ones of our own lxml modules
    import lxml  # noqa: F401

    from xsdata.formats.dataclass.parsers.handlers.lxml import LxmlEventHandler

    def default_handler() -> type[XmlHandler]:
        """Return the default xml handler."""
        return LxmlEventHandler

except ImportError:  # pragma: no cover

    def default_handler() -> type[XmlHandler]:
        """Return the default xml handler."""
        return XmlEventHandler


__all__ = [
    "LxmlEventHandler",
    "XmlEventHandler",
    "default_handler",
]
