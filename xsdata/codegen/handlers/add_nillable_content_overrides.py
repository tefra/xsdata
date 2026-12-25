from xsdata.codegen.mixins import RelativeHandlerInterface
from xsdata.codegen.models import Attr, AttrType, Class
from xsdata.formats.dataclass.models.elements import XmlType


class AddNillableContentOverrides(RelativeHandlerInterface):
    """Accept nil content in the classes of nillable elements.

    A nillable element accepts nil content, even if its type requires
    a text value or child elements. The parser binds the nil content as
    None, so the class needs attrs that accept it or its own copies of the
    inherited ones.
    """

    __slots__ = ()

    def process(self, target: Class) -> None:
        """Process entrypoint for classes.

        Cases:
            - The class is nillable
            - The class has nillable elements with complex types

        Args:
            target: The target class instance
        """
        if target.nillable:
            self.accept_nil_text(target)
            self.accept_nil_elements(target)

        for attr in target.attrs:
            if attr.is_element and attr.is_nillable:
                for tp in attr.types:
                    if not tp.native:
                        source = self.find_source(target, tp)
                        if source.is_complex_type:
                            self.accept_nil_text(source)
                            self.accept_nil_elements(source)

    def find_source(self, target: Class, tp: AttrType) -> Class:
        """Return the class instance the attr type refers to."""
        if tp.circular:
            return target

        if tp.forward:
            return self.container.find_inner(target, tp.qname)

        return self.container.first(tp.qname, lambda x: x.ref == tp.reference)

    def accept_nil_text(self, target: Class) -> None:
        """Mark the text attr as nillable or override the inherited one.

        Args:
            target: The target class instance
        """
        for attr in target.attrs:
            if attr.xml_type is None:
                attr.restrictions.nillable = True
                return

        for attr in self.base_attrs(target):
            if attr.xml_type is None:
                if not attr.is_nillable:
                    clone = attr.clone()
                    clone.restrictions.nillable = True
                    target.attrs.insert(0, clone)
                return

    def accept_nil_elements(self, target: Class) -> None:
        """Mark the required elements to accept none or override the inherited ones.

        Args:
            target: The target class instance
        """
        self.accept_nil_choices(target)
        for attr in target.attrs:
            if self.is_required_element(attr):
                attr.accepts_none = True

        names = {attr.name for attr in target.attrs}
        for attr in self.base_attrs(target):
            if (
                self.is_required_element(attr)
                and not attr.accepts_none
                and attr.name not in names
            ):
                clone = attr.clone()
                clone.accepts_none = True
                target.attrs.append(clone)

            names.add(attr.name)

    def accept_nil_choices(self, target: Class) -> None:
        """Let the compound fields of the class and its bases accept none.

        Args:
            target: The target class instance
        """
        target.accepts_nil = True
        for extension in target.extensions:
            for base in self.container.data.get(extension.type.qname, []):
                if not base.accepts_nil:
                    self.accept_nil_choices(base)

    @classmethod
    def is_required_element(cls, attr: Attr) -> bool:
        """Return whether the attr is a single element without a default value."""
        return (
            attr.xml_type in (XmlType.ELEMENT, XmlType.WILDCARD)
            and attr.default is None
            and not attr.is_optional
            and not attr.is_list
            and not attr.is_tokens
            and not attr.is_prohibited
            and not attr.is_nillable
        )
