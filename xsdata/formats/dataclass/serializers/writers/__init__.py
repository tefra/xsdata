from xsdata.formats.dataclass.serializers.mixins import XmlWriter
from xsdata.formats.dataclass.serializers.writers.native import (
    XmlEventWriter,
)

try:
    # Python never postpones imports inside a try block, but it can postpone
    # the ones of our own lxml modules
    import lxml  # noqa: F401

    from xsdata.formats.dataclass.serializers.writers.lxml import LxmlEventWriter

    DEFAULT_XML_WRITER: type[XmlWriter] = LxmlEventWriter
except ImportError:  # pragma: no cover
    DEFAULT_XML_WRITER = XmlEventWriter


__all__ = [
    "DEFAULT_XML_WRITER",
    "LxmlEventWriter",
    "XmlEventWriter",
]
