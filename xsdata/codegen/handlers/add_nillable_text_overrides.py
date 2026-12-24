from xsdata.codegen.mixins import RelativeHandlerInterface
from xsdata.codegen.models import AttrType, Class


class AddNillableTextOverrides(RelativeHandlerInterface):
    """Accept nil text values in the classes of nillable elements.

    A nillable element accepts nil content, even if its type requires
    a text value. The parser binds the nil text as None, so the class
    needs a nillable text attr or its own nillable copy of the
    inherited one.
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

        for attr in target.attrs:
            if attr.is_element and attr.is_nillable:
                for tp in attr.types:
                    if not tp.native:
                        source = self.find_source(target, tp)
                        if source.is_complex_type:
                            self.accept_nil_text(source)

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
