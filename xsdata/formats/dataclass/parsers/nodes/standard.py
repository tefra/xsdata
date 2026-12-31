from xsdata.formats.dataclass.models.elements import XmlMeta, XmlVar
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.mixins import XmlNode
from xsdata.formats.dataclass.parsers.nodes.skip import SkipNode
from xsdata.formats.dataclass.parsers.utils import ParserUtils
from xsdata.models.enums import DataType


class StandardNode(XmlNode):
    """XmlNode for elements with a standard xsi:type.

    Args:
        meta: The parent xml meta instance
        var: The xml var instance
        datatype: The element standard xsi data type
        ns_map: The element namespace prefix-URI map
        config: The parser config instance
        nillable: Specifies whether nil content is allowed
        derived_factory: The derived element factory
        qname: The element qualified name
    """

    __slots__ = (
        "config",
        "datatype",
        "derived_factory",
        "meta",
        "nillable",
        "ns_map",
        "qname",
        "var",
    )

    def __init__(
        self,
        meta: XmlMeta,
        var: XmlVar,
        datatype: DataType,
        ns_map: dict,
        config: ParserConfig,
        nillable: bool,
        derived_factory: type | None,
        qname: str,
    ):
        """Initialize the xml node."""
        self.meta = meta
        self.var = var
        self.datatype = datatype
        self.ns_map = ns_map
        self.config = config
        self.nillable = nillable
        self.derived_factory = derived_factory
        self.qname = qname

    def bind(
        self,
        qname: str,
        text: str | None,
        tail: str | None,
        objects: list,
    ) -> bool:
        """Bind the parsed data into an object for the ending element.

        This entry point is called when a xml element ends and is
        responsible to parse the current element text content.

        Args:
            qname: The element qualified name
            text: The element text content
            tail: The element tail content
            objects: The list of intermediate parsed objects

        Returns:
            Always true, it's not possible to fail during parsing
            for this node.
        """
        if not text and self.nillable and self.var.init:
            obj = None
        else:
            obj = ParserUtils.parse_var(
                meta=self.meta,
                var=self.var,
                config=self.config,
                value=text,
                types=[self.datatype.type],
                ns_map=self.ns_map,
                format=self.datatype.format,
            )

        if obj is None and not self.nillable:
            obj = b"" if self.datatype.type is bytes else ""

        if self.datatype.wrapper and obj is not None:
            obj = self.datatype.wrapper(obj)

        if self.derived_factory:
            obj = self.derived_factory(qname=qname, value=obj, type=str(self.datatype))

        objects.append((qname, obj))

        if self.meta.mixed_content:
            tail = ParserUtils.normalize_content(tail, mixed=True)
            if tail:
                objects.append((None, tail))

        return True

    def child(self, qname: str, attrs: dict, ns_map: dict, position: int) -> XmlNode:
        """Skip the unknown child element, or fail if the config is strict."""
        ParserUtils.reject_child(self.config, self.meta.clazz, self.qname, qname)
        return SkipNode()
