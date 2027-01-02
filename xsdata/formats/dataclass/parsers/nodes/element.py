from __future__ import annotations

from collections import deque
from collections.abc import Iterable
from typing import Any

from xsdata.exceptions import ParserError
from xsdata.formats.converter import converter
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.elements import XmlMeta, XmlVar
from xsdata.formats.dataclass.parsers import nodes
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.mixins import XmlNode
from xsdata.formats.dataclass.parsers.utils import ParserUtils, PendingCollection
from xsdata.logger import logger
from xsdata.models.enums import DataType, Namespace, QNames
from xsdata.utils import collections
from xsdata.utils.namespaces import target_uri


class ElementNode(XmlNode):
    """XmlNode for complex elements.

    Args:
        meta: The class binding metadata instance
        attrs: The element attributes
        ns_map: The element namespace prefix-URI map
        config: The parser config instance
        context: The models context instance
        position: The current objects length, everything after
            this position are considered children of this node.
        mixed: Specifies whether this node supports mixed content.
        derived_factory: Derived element factory
        xsi_type: The xml type substitution
        xsi_nil: Specifies whether element has the xsi:nil attribute
        empty_value: The text value to bind if the element is empty

    Attributes:
        assigned: A set to store the processed sub-nodes
        tail_processed: Whether the tail process is consumed
        wrappers: A mapping of child item qname to the queue of wrapper
            qnames the items were parsed under, in document order
    """

    __slots__ = (
        "assigned",
        "attrs",
        "config",
        "context",
        "derived_factory",
        "empty_value",
        "meta",
        "mixed",
        "ns_map",
        "position",
        "tail_processed",
        "wrappers",
        "xsi_nil",
        "xsi_type",
    )

    def __init__(
        self,
        meta: XmlMeta,
        attrs: dict,
        ns_map: dict,
        config: ParserConfig,
        context: XmlContext,
        position: int,
        mixed: bool = False,
        derived_factory: type | None = None,
        xsi_type: str | None = None,
        xsi_nil: bool | None = None,
        empty_value: str | None = None,
    ):
        """Initialize the xml node."""
        self.meta = meta
        self.attrs = attrs
        self.ns_map = ns_map
        self.config = config
        self.context = context
        self.position = position
        self.mixed = mixed
        self.derived_factory = derived_factory
        self.xsi_type = xsi_type
        self.xsi_nil = xsi_nil
        self.empty_value = empty_value
        self.assigned: set[int] = set()
        self.tail_processed: bool = False
        # Queue of wrapper qnames per child item qname, recorded in document
        # order as children are built. It lets binding disambiguate sibling
        # wrappers that reuse the same item element name (e.g. two wrappers
        # whose items are both named ``Property``).
        self.wrappers: dict[str, deque[str | None]] = {}

    def bind(
        self,
        qname: str,
        text: str | None,
        tail: str | None,
        objects: list[Any],
    ) -> bool:
        """Bind the parsed data into an object for the ending element.

        This entry point is called when a xml element ends and is
        responsible to parse the current element attributes/text, bind
        any children objects and initialize new object.

        Args:
            qname: The element qualified name
            text: The element text content
            tail: The element tail content
            objects: The list of intermediate parsed objects

        Returns:
            Whether the binding process was successful or not.
        """
        create = self.config.class_factory or self.context.class_type.create
        obj: Any = None
        is_nil = self.xsi_nil and not self.meta.nillable
        if not is_nil or self.accepts_nil_content():
            params: dict = {}
            self.bind_attrs(params)
            if is_nil:
                self.bind_text(params, None)
            else:
                self.bind_content(params, text, tail, objects)

            if self.xsi_nil:
                self.bind_nil_elements(params)

            try:
                obj = create(self.meta.clazz, params)
            except TypeError:
                ParserUtils.reject_missing(self.meta, params, self.context.class_type)
                raise

        if self.derived_factory:
            obj = self.derived_factory(qname=qname, value=obj, type=self.xsi_type)

        objects.append((qname, obj))

        if self.mixed and not self.tail_processed:
            tail = ParserUtils.normalize_content(tail, mixed=True)
            if tail:
                objects.append((None, tail))

        return True

    def accepts_nil_content(self) -> bool:
        """Return whether an object without content can represent a nil element.

        Types with required content can't be initialized without it and types
        without any content can't be told apart from the ones that aren't nil.
        """
        content = self.meta.get_element_vars()
        return bool(content) and not any(var.required for var in content)

    def bind_nil_elements(self, params: dict) -> None:
        """Bind the missing elements without a default value as None.

        Args:
            params: The class parameters
        """
        for var in self.meta.get_element_vars():
            if var.init and var.default is None and not var.list_element:
                params.setdefault(var.name, None)

    def bind_content(
        self,
        params: dict,
        text: str | None,
        tail: str | None,
        objects: list[Any],
    ) -> None:
        """Parse the text and tail content.

        Args:
            params: The class parameters
            text: The element text content
            tail: The element tail content
            objects: The list of intermediate parsed objects
        """
        wild_var = self.meta.find_any_wildcard()
        if wild_var and wild_var.mixed:
            self.bind_mixed_objects(params, wild_var, objects)
            bind_text = False
        else:
            self.bind_objects(params, objects)
            bind_text = self.bind_text(params, text)

        if not bind_text and wild_var:
            self.bind_wild_text(params, wild_var, text, tail)

        for key in params:
            if isinstance(params[key], PendingCollection):
                params[key] = params[key].evaluate()

    def bind_attrs(self, params: dict[str, Any]) -> None:
        """Parse the element attributes.

        Scenarios:
            - Each attribute matches a class field
            - Class has a wildcard field that sucks everything else

        Args:
            params: The class parameters

        Raises:
            ParserError: If the document contains an unknown attribute
                and the configuration is strict.
        """
        if not self.attrs:
            return

        for qname, value in self.attrs.items():
            var = self.meta.find_attribute(qname)
            if var and var.name not in params:
                self.bind_attr(params, var, value)
            else:
                var = self.meta.find_any_attributes(qname)
                if var:
                    self.bind_any_attr(params, var, qname, value)
                else:
                    self.reject_attrs([qname])

    def reject_attrs(self, qnames: Iterable[str], parent: str | None = None) -> None:
        """Report unknown attributes, or fail if the config is strict.

        Args:
            qnames: The qualified names of the unknown attributes
            parent: The qualified name of the simple or wrapper element they
                are on, if it isn't the element of this node

        Raises:
            ParserError: If the config is strict and any of them isn't an
                xsi attribute
        """
        if self.config.fail_on_unknown_attributes:
            for qname in qnames:
                if target_uri(qname) != Namespace.XSI.uri:
                    raise ParserError(
                        f"Unknown attribute {parent or self.meta.qname}:{qname}"
                    )
        elif self.config.on_skip:
            prefix = f"{parent}/@" if parent else "@"
            for qname in qnames:
                if target_uri(qname) != Namespace.XSI.uri:
                    self.config.on_skip(self.meta.clazz, prefix + qname)

    def bind_attr(self, params: dict, var: XmlVar, value: Any) -> None:
        """Parse an element attribute.

        Ignores fields with init==false!

        Args:
            params: The class parameters
            var: The xml var instance
            value: The attribute value
        """
        value = ParserUtils.parse_var(
            meta=self.meta,
            var=var,
            config=self.config,
            value=value,
            ns_map=self.ns_map,
        )

        if var.init:
            params[var.name] = value
        else:
            ParserUtils.validate_fixed_value(self.meta, var, value)

    def bind_any_attr(self, params: dict, var: XmlVar, qname: str, value: Any) -> None:
        """Parse an element attribute to a wildcard field.

        Args:
            params: The class parameters
            var: The xml var instance
            qname:  The attribute namespace qualified name
            value: The attribute value
        """
        if var.name not in params:
            params[var.name] = {}

        params[var.name][qname] = ParserUtils.parse_any_attribute(
            qname, value, self.ns_map
        )

    def bind_objects(self, params: dict, objects: list) -> None:
        """Bind children objects.

        Emit a warning if an object doesn't fit in any
        class parameters.

        Args:
            params: The class parameters
            objects: The list of intermediate parsed objects
        """
        position = self.position
        for qname, obj in objects[position:]:
            if not self.bind_object(params, qname, obj):
                logger.warning("Unassigned parsed object %s", qname)

        del objects[position:]

    def bind_object(self, params: dict, qname: str, value: Any) -> bool:
        """Bind a child object.

        Args:
            params: The class parameters
            qname: The qualified name of the element
            value: The parsed object

        Returns:
            Whether the parsed object can fit in one of class
            parameters or not.

        Raises:
            ParserError: If the value doesn't match the fixed value of the field.
        """
        wrapper = self.pop_wrapper(qname)
        for var in self.meta.find_children(qname):
            if var.wrapper_qname != wrapper:
                continue

            if var.is_wildcard:
                return self.bind_wild_var(params, var, qname, value)

            if not var.init and not var.list_element:
                ParserUtils.validate_fixed_value(self.meta, var, value)

            if var.any_type:
                value = self.prepare_choice_value(var, qname, value)

            if self.bind_var(params, var, value):
                return True

        return False

    def pop_wrapper(self, qname: str) -> str | None:
        """Return the wrapper qname for the next child object of the qname.

        The wrapper qnames are recorded in document order as children
        are built, so popping the first one keeps binding aligned with
        the parsed objects and lets sibling wrappers that reuse the same
        item element name route to the correct field.

        Args:
            qname: The qualified name of the child element

        Returns:
            The wrapper qualified name or None if the child isn't wrapped.
        """
        wrappers = self.wrappers.get(qname)
        if wrappers:
            return wrappers.popleft()

        return None

    @classmethod
    def bind_var(cls, params: dict, var: XmlVar, value: Any) -> bool:
        """Bind a child object to an element field.

        Args:
            params: The class parameters
            var: The matched xml var instance
            value: The parsed object

        Returns:
            Whether the parsed object can fit in one of class
            parameters or not.
        """
        if var.init:
            if var.list_element:
                items = params.get(var.name)
                if items is None:
                    params[var.name] = PendingCollection([value], var.factory)
                else:
                    items.append(value)
            elif var.name not in params:
                params[var.name] = value
            else:
                return False

        return True

    def bind_wild_var(self, params: dict, var: XmlVar, qname: str, value: Any) -> bool:
        """Bind a child object to a wildcard field.

        The wildcard might support one or more values. If it
        supports only one the values are nested under a parent
        generic element instance.

        Args:
            params: The class parameters
            var: The wildcard var instance
            qname: The qualified name of the element
            value: The parsed value

        Returns:
            Always true, since wildcard fields can absorb any value.
        """
        value = self.prepare_generic_value(qname, value)

        if not self.bind_var(params, var, value):
            previous = params[var.name]
            factory = self.context.class_type.any_element

            if not isinstance(previous, factory) or previous.qname:
                params[var.name] = factory(children=[previous])

            params[var.name].children.append(value)

        return True

    def bind_mixed_objects(self, params: dict, var: XmlVar, objects: list) -> None:
        """Bind children objects to a mixed content wildcard field.

        Args:
            params: The class parameters
            var: The wildcard var instance
            objects: The list of intermediate parsed objects
        """
        pos = self.position
        params[var.name] = PendingCollection(
            (
                self.prepare_generic_value(qname, value, var)
                for qname, value in objects[pos:]
            ),
            var.factory,
        )
        del objects[pos:]

    def prepare_generic_value(
        self, qname: str | None, value: Any, var: XmlVar | None = None
    ) -> Any:
        """Wrap primitive text nodes in a generic element.

        Args:
            qname: The qualified name of the element
            value: The parsed object
            var: The wildcard var instance, if its choices parsed the value

        Returns:
            The original parsed value if it's a data class, or
            the wrapped primitive value in a generic element.
        """
        if qname and not self.context.class_type.is_model(value):
            any_factory = self.context.class_type.any_element
            choice = var.find_choice(qname) if var else None
            if choice and choice.nillable and value is None:
                return any_factory(qname=qname, attributes={QNames.XSI_NIL: "true"})

            text = converter.serialize(value, format=choice.format if choice else None)
            value = any_factory(qname=qname, text=text)

        return value

    def prepare_choice_value(self, var: XmlVar, qname: str, value: Any) -> Any:
        """Wrap the value of an untyped choice, if it looks like another choice.

        Args:
            var: The matched xml var instance
            qname: The qualified name of the element
            value: The parsed object

        Returns:
            The original value, or a generic element that keeps the name.
        """
        compound = collections.first(x for x in self.meta.choices if x.name == var.name)
        if value is None or compound is None or compound.find_type_choice(value) is var:
            return value

        if isinstance(value, str):
            return self.context.class_type.any_element(qname=qname, text=value)

        return self.context.class_type.derived_element(qname=qname, value=value)

    def bind_text(self, params: dict, text: str | None) -> bool:
        """Bind the element text content.

        Missing text binds as empty only if the text var accepts it,
        otherwise the field is left unset.

        Args:
            params: The class parameters
            text: The element text content

        Returns:
            Whether the text content can fit in one of class
            parameters or not.
        """
        var = self.meta.text

        if not var:
            return False

        if not text and not self.xsi_nil and self.empty_value is not None:
            text = self.empty_value

        if text is None and not self.xsi_nil:
            if not ParserUtils.accepts_empty_text(var):
                return False

            text = ""

        if self.xsi_nil and not text:
            value = None
        else:
            value = ParserUtils.parse_var(
                meta=self.meta,
                var=var,
                config=self.config,
                value=text,
                ns_map=self.ns_map,
            )

        if var.init:
            params[var.name] = value
        else:
            ParserUtils.validate_fixed_value(self.meta, var, value)

        return True

    def bind_wild_text(
        self,
        params: dict,
        var: XmlVar,
        text: str | None,
        tail: str | None,
    ) -> bool:
        """Bind the element text and tail content to a wildcard field.

        If the field is a list, prepend the text.
        Otherwise, build a generic element with the text/tail content
        and the attributes without a class field. If the field is already
        occupied, then this means the current node is a child, and we need
        to nested them.

        Args:
            params: The class parameters
            var: The wildcard var instance
            text: The element text content
            tail: The element text content

        Returns:
            Whether the text content can fit in one of class
            parameters or not.
        """
        text = ParserUtils.normalize_content(text, mixed=var.mixed)
        tail = ParserUtils.normalize_content(tail)
        if text is tail is None:
            return False

        if var.list_element:
            if text is None:
                return False

            items = params.get(var.name)
            if items is None:
                params[var.name] = items = PendingCollection(None, var.factory)

            items.insert(0, text)

        else:
            previous = params.get(var.name)
            factory = self.context.class_type.any_element
            attrs = {
                key: value
                for key, value in self.attrs.items()
                if not self.meta.find_attribute(key)
                and not self.meta.find_any_attributes(key)
            }
            generic = factory(
                text=text,
                tail=tail,
                attributes=ParserUtils.parse_any_attributes(attrs, self.ns_map),
            )
            if previous:
                generic.children.append(previous)

            params[var.name] = generic
            self.tail_processed = True

        return True

    def child(
        self,
        qname: str,
        attrs: dict,
        ns_map: dict,
        position: int,
        wrapper: str | None = None,
    ) -> XmlNode:
        """Initialize the next child node to be queued, when an element starts.

        This entry point is responsible to create the next node type
        with all the necessary information on how to bind the incoming
        input data.

        Args:
            qname: The element qualified name
            attrs: The element attributes
            ns_map: The element namespace prefix-URI map
            position: The current length of the intermediate objects
            wrapper: The qualified name of the wrapper element the child
                is nested under, if any

        Raises:
            ParserError: If the child element is unknown
        """
        for var in self.meta.find_children(qname):
            if var.wrapper_qname != wrapper:
                continue

            unique = 0 if not var.is_element or var.list_element else var.index
            if not unique or unique not in self.assigned:
                node = self.build_node(qname, var, attrs, ns_map, position)

                if node:
                    if unique:
                        self.assigned.add(unique)

                    if self.meta.wrappers:
                        self.wrappers.setdefault(qname, deque()).append(wrapper)

                    return node

        if wrapper or qname not in self.meta.ignored:
            if self.config.fail_on_unknown_properties:
                raise ParserError(f"Unknown property {self.meta.qname}:{qname}")

            if self.config.on_skip:
                path = f"{wrapper}/{qname}" if wrapper else qname
                self.config.on_skip(self.meta.clazz, path)

        return nodes.SkipNode(self.meta.mixed_content)

    def build_node(
        self,
        qname: str,
        var: XmlVar,
        attrs: dict,
        ns_map: dict,
        position: int,
    ) -> XmlNode | None:
        """Build the next child node based on the xml var instance.

        Args:
            qname: The element qualified name
            var: The xml var instance
            attrs: The element attributes
            ns_map: The element namespace prefix-URI map
            position: The current length of the intermediate objects

        Returns:
            The next child node instance, or None if nothing matched
            the starting element.
        """
        if var.is_clazz_union:
            return nodes.UnionNode(
                meta=self.meta,
                var=var,
                attrs=attrs,
                ns_map=ns_map,
                config=self.config,
                context=self.context,
                position=position,
            )

        # Most elements have no xsi attributes, skip the checks for them
        if var.clazz and not (
            attrs and (QNames.XSI_TYPE in attrs or QNames.XSI_NIL in attrs)
        ):
            return ElementNode(
                self.context.build(
                    var.clazz, self.meta.namespace, self.config.globalns
                ),
                attrs,
                ns_map,
                self.config,
                self.context,
                position,
                self.meta.mixed_content,
                empty_value=var.empty_value,
            )

        xsi_type = ParserUtils.xsi_type(attrs, ns_map)
        xsi_nil = ParserUtils.xsi_nil(attrs)
        derived_factory = self.context.class_type.derived_element

        if var.clazz:
            return self.build_element_node(
                var.clazz,
                False,
                var.nillable,
                attrs,
                ns_map,
                position,
                derived_factory,
                xsi_type,
                xsi_nil,
                var.empty_value,
            )

        if not var.any_type and not var.is_wildcard:
            self.reject_attrs(attrs, qname)
            return nodes.PrimitiveNode(self.meta, var, ns_map, self.config, xsi_nil)

        datatype = DataType.from_qname(xsi_type) if xsi_type else None
        derived = var.is_wildcard
        if datatype and not (derived and xsi_nil):
            self.reject_attrs(attrs, qname)
            return nodes.StandardNode(
                self.meta,
                var,
                datatype,
                ns_map,
                self.config,
                bool(var.nillable and xsi_nil),
                derived_factory if derived else None,
                qname,
            )

        node = None
        clazz: type | None = None
        if xsi_type:
            clazz = self.context.find_type(xsi_type)

        if clazz:
            node = self.build_element_node(
                clazz,
                derived,
                var.nillable,
                attrs,
                ns_map,
                position,
                derived_factory,
                xsi_type,
                xsi_nil,
            )

        if node:
            return node

        if var.process_contents != "skip":
            clazz = self.context.find_type(qname)

        if clazz:
            node = self.build_element_node(
                clazz,
                False,
                var.nillable,
                attrs,
                ns_map,
                position,
                None,
                xsi_type,
                xsi_nil,
            )

        if node:
            return node

        return nodes.WildcardNode(
            var=var,
            attrs=attrs,
            ns_map=ns_map,
            position=position,
            factory=self.context.class_type.any_element,
        )

    def build_element_node(
        self,
        clazz: type,
        derived: bool,
        nillable: bool,
        attrs: dict,
        ns_map: dict,
        position: int,
        derived_factory: type | None,
        xsi_type: str | None = None,
        xsi_nil: bool | None = None,
        empty_value: str | None = None,
    ) -> ElementNode | None:
        """Build the next element child node.

        Args:
            clazz: The target class
            derived: Whether derived elements should wrap the parsed object
            nillable: Specifies whether nil content is allowed
            attrs: The element attributes
            ns_map: The element namespace prefix-URI map
            position: The current length of the intermediate objects
            derived_factory: The derived factory
            xsi_type: The xml type substitution
            xsi_nil: Specifies whether the node supports nillable content
            empty_value: The text value to bind if the element is empty

        Returns:
            The next child element node instance, or None if the
            clazz doesn't match the starting element.
        """
        meta = self.context.fetch(
            clazz, self.meta.namespace, xsi_type, self.config.globalns
        )
        nillable = nillable or meta.nillable

        if xsi_nil and not nillable:
            return None

        if xsi_type and not derived and not issubclass(meta.clazz, clazz):
            derived = True

        return ElementNode(
            meta=meta,
            config=self.config,
            attrs=attrs,
            ns_map=ns_map,
            context=self.context,
            position=position,
            derived_factory=derived_factory if derived else None,
            xsi_type=xsi_type,
            xsi_nil=xsi_nil,
            mixed=self.meta.mixed_content,
            empty_value=empty_value,
        )
