from contextlib import suppress
from dataclasses import replace
from typing import Any

from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.elements import XmlMeta, XmlVar
from xsdata.formats.dataclass.parsers import bases
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.mixins import EventsHandler, XmlNode
from xsdata.formats.dataclass.parsers.utils import ParserUtils
from xsdata.models.enums import Namespace
from xsdata.utils.namespaces import target_uri


class RecordedAttrs(dict):
    """The attributes of a recorded element and its parsed objects.

    Every replay passes on the same instance, so a union inside another
    one parses each class once, and not again for every outer class.

    Attributes:
        results: The object and the skipped content, per class and
            parent namespace, only set for the elements of unions
    """

    __slots__ = ("results",)

    results: dict[tuple[type, str | None], tuple[Any, list]]


class UnionNode(XmlNode):
    """XmlNode for union fields with at least one data class.

    The node will record all child events and in the end will replay
    them and try to build all possible objects and sort them by score
    before deciding the winner.

    Args:
        var: The xml var instance
        attrs: The element attributes
        ns_map: The element namespace prefix-URI map
        position: The current objects length, everything after
            this position are considered children of this node.
        config: The parser config instance
        context: The xml context instance
    """

    __slots__ = (
        "attrs",
        "candidates",
        "children",
        "config",
        "context",
        "events",
        "level",
        "meta",
        "ns_map",
        "position",
        "var",
    )

    def __init__(
        self,
        meta: XmlMeta,
        var: XmlVar,
        attrs: dict,
        ns_map: dict,
        position: int,
        config: ParserConfig,
        context: XmlContext,
    ):
        """Initialize the xml node."""
        self.meta = meta
        self.var = var
        self.attrs = attrs
        self.ns_map = ns_map
        self.position = position
        self.config = config
        self.context = context
        self.level = 0
        self.children: list[str] = []
        self.candidates = self.filter_candidates()
        self.events: list[tuple[str, str, Any, Any]] = []

    def filter_candidates(self) -> list[type]:
        """Filter union candidates by fixed attributes."""
        return list(filter(self.filter_fixed_attrs, self.var.types))

    def filter_fixed_attrs(self, candidate: type) -> bool:
        """Return whether the node attrs are incompatible with fixed attrs.

        Args:
            candidate: The candidate type
        """
        if not self.context.class_type.is_model(candidate):
            return True

        meta = self.context.build(candidate, self.meta.namespace, self.config.globalns)
        for qname, value in self.attrs.items():
            var = meta.find_attribute(qname)
            if not var or var.init:
                continue

            try:
                ParserUtils.validate_fixed_value(meta, var, value)
            except ParserError:
                return False

        return True

    def allows_simple(self) -> bool:
        """Return whether a simple type only loses content no class knows either."""
        attrs = [x for x in self.attrs if target_uri(x) != Namespace.XSI.uri]
        if (attrs and self.config.fail_on_unknown_attributes) or (
            self.children and self.config.fail_on_unknown_properties
        ):
            return False

        parent_ns = self.meta.namespace
        children = set(self.children)
        for clazz in filter(self.context.class_type.is_model, self.var.types):
            meta = self.context.build(clazz, parent_ns, self.config.globalns)
            if (
                any(map(meta.find_attribute, attrs))
                or any(map(meta.find_any_attributes, attrs))
                or any(any(meta.find_children(x)) for x in children)
            ):
                return False

        return True

    def child(self, qname: str, attrs: dict, ns_map: dict, position: int) -> XmlNode:
        """Record the event for the child element.

        This entry point records all events, as it's not possible
        to detect the target parsed object type just yet. When
        this node ends, it will replay all events and attempt
        to find the best matching type for the parsed object.

        Args:
            qname: The element qualified name
            attrs: The element attributes
            ns_map: The element namespace prefix-URI map
            position: The current length of the intermediate objects
        """
        if not self.level:
            self.children.append(qname)

        if not isinstance(attrs, RecordedAttrs):
            attrs = RecordedAttrs(attrs)

        self.level += 1
        self.events.append(("start", qname, attrs, ns_map))
        return self

    def bind(
        self,
        qname: str,
        text: str | None,
        tail: str | None,
        objects: list,
    ) -> bool:
        """Bind the parsed data into an object for the ending element.

        This entry point is called when a xml element ends and is
        responsible to replay all xml events and parse/bind all
        the children objects.

        Args:
            qname: The element qualified name
            text: The element text content
            tail: The element tail content
            objects: The list of intermediate parsed objects

        Returns:
            Always returns true, if the binding process fails
            it raises an exception.

        Raises:
            ParserError: If none of the candidate types matched
                the replayed events.
        """
        self.events.append(("end", qname, text, tail))

        if self.level > 0:
            self.level -= 1
            return False

        recorded = self.attrs
        if not isinstance(recorded, RecordedAttrs):
            recorded = RecordedAttrs(recorded)
        if not hasattr(recorded, "results"):
            recorded.results = {}
        self.events.insert(0, ("start", qname, recorded, self.ns_map))

        obj = None
        max_score = -1.0
        on_skip = self.config.on_skip
        content: list[tuple[type, str]] = []
        if on_skip:
            # What a simple type skips
            attrs = [f"@{x}" for x in self.attrs if target_uri(x) != Namespace.XSI.uri]
            names = self.children + attrs
            content = [(self.meta.clazz, f"{self.var.qname}/{x}") for x in names]
        lost = content
        parent_namespace = self.meta.namespace
        config = replace(
            self.config,
            fail_on_converter_warnings=True,
            fail_on_unexpected_root=False,
            on_skip=(lambda *args: skipped.append(args)) if on_skip else None,
        )

        allows_simple = self.allows_simple()
        no_children = len(self.events) == 2
        only_text = (no_children or allows_simple) and bool(text and text.strip())
        for candidate in self.candidates:
            result: Any = None
            drops_text = False
            skipped = content
            with suppress(Exception):
                if self.context.class_type.is_model(candidate):
                    skipped = []
                    meta = self.context.build(candidate, parent_ns=parent_namespace)
                    drops_text = only_text and not meta.text and not meta.wildcards
                    key = (candidate, parent_namespace)
                    if key not in recorded.results:
                        # Stays if the parser fails
                        recorded.results[key] = (None, skipped)
                        parser = bases.NodeParser(
                            config=config,
                            context=self.context,
                            handler=EventsHandler,
                            parent_ns=parent_namespace,
                        )
                        result = parser.parse(self.events, candidate)
                        recorded.results[key] = (result, skipped)
                    result, skipped = recorded.results[key]
                elif allows_simple:
                    result = ParserUtils.parse_var(
                        meta=self.meta,
                        var=self.var,
                        config=config,
                        value=text,
                        types=[candidate],
                        ns_map=self.ns_map,
                    )

            score = self.context.class_type.score_object(result)
            if drops_text:
                score = min(score, 0.0)

            if score > max_score:
                max_score = score
                obj = result
                lost = skipped

        if obj is None:
            is_empty = not text and allows_simple
            is_model = self.context.class_type.is_model
            if not is_empty or all(map(is_model, self.candidates)):
                raise ParserError(f"Failed to parse union node: {self.var.qname}")

            if not self.var.nillable:
                obj = ParserUtils.empty_value(self.var)

        if on_skip:
            for args in lost:
                on_skip(*args)

        objects.append((self.var.qname, obj))

        if self.meta.mixed_content:
            tail = ParserUtils.normalize_content(tail, mixed=True)
            if tail:
                objects.append((None, tail))

        return True
