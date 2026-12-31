from contextlib import suppress

from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.generics import AnyElement, DerivedElement
from xsdata.formats.dataclass.parsers import (
    DictDecoder,
    JsonParser,
    TreeParser,
    UserXmlParser,
    XmlParser,
)
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.serializers import (
    DictEncoder,
    JsonSerializer,
    PycodeSerializer,
    XmlSerializer,
)
from xsdata.formats.dataclass.serializers.config import SerializerConfig

__all__ = [
    "AnyElement",
    "DerivedElement",
    "DictDecoder",
    "DictEncoder",
    "JsonParser",
    "JsonSerializer",
    "ParserConfig",
    "PycodeSerializer",
    "SerializerConfig",
    "TreeParser",
    "UserXmlParser",
    "XmlContext",
    "XmlParser",
    "XmlSerializer",
]

# The tree serializer requires lxml
with suppress(ImportError):
    from xsdata.formats.dataclass.serializers import TreeSerializer  # noqa: F401

    __all__.append("TreeSerializer")
