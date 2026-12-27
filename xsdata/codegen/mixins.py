import abc
from typing import TYPE_CHECKING

from xsdata.codegen.models import Attr, AttrType, Class

if TYPE_CHECKING:
    from xsdata.codegen.container import ClassContainer


class HandlerInterface(abc.ABC):
    """Class handler interface."""

    __slots__ = ()

    @abc.abstractmethod
    def process(self, target: Class) -> None:
        """Process the given target class.

        Args:
            target: The target class instance
        """


class RelativeHandlerInterface(HandlerInterface, abc.ABC):
    """An interface for codegen handlers with class container access.

    Args:
        container: The container instance
    """

    __slots__ = "container"

    def __init__(self, container: "ClassContainer"):
        """Initialize the class."""
        self.container = container

    def find_source(self, target: Class, tp: AttrType) -> Class:
        """Return the class instance the attr type refers to.

        Args:
            target: The class the attr type belongs to
            tp: The attr type instance

        Returns:
            The class instance.
        """
        if tp.circular:
            return target

        if tp.forward:
            return self.container.find_inner(target, tp.qname)

        return self.container.first(tp.qname, lambda x: x.ref == tp.reference)

    def base_attrs(self, target: Class) -> list[Attr]:
        """Return a list of all parent attrs recursively.

        Args:
            target: The target class

        Returns:
            A list of attr instances.

        """
        attrs: list[Attr] = []
        for extension in target.extensions:
            base = self.container.find(extension.type.qname)

            assert base is not None

            for attr in base.attrs:
                attr.parent = base.qname
                attrs.append(attr)

            attrs.extend(self.base_attrs(base))

        return attrs

    @property
    def is_covariant(self) -> bool:
        """Return whether a child class can narrow the items of a list field.

        Type checkers accept narrower tuples and sequences, but not lists.
        """
        output = self.container.config.output
        return output.format.frozen or output.generic_collections

    def narrows(self, child_attr: Attr, parent_attr: Attr) -> bool:
        """Return whether the child attr type is a subclass of the parent attr type.

        Args:
            child_attr: The child attr
            parent_attr: The parent attr or one of its choices

        Returns:
            The bool result.
        """
        types = child_attr.types + parent_attr.types
        return (
            len(child_attr.types) == len(parent_attr.types) == 1
            and not any(tp.native or tp.forward for tp in types)
            and self.is_subclass(types[0].qname, types[1].qname)
        )

    def is_subclass(self, qname: str, base_qname: str) -> bool:
        """Return whether a class extends another class, directly or not.

        Args:
            qname: The qualified name of the class
            base_qname: The qualified name of the potential base class

        Returns:
            The bool result.
        """
        return any(
            extension.type.qname == base_qname
            or self.is_subclass(extension.type.qname, base_qname)
            for extension in self.container.first(qname).extensions
        )


class ContainerHandlerInterface(abc.ABC):
    """A codegen interface for processing the whole class container.

    Args:
        container: The class container instance
    """

    __slots__ = "container"

    def __init__(self, container: "ClassContainer"):
        """Initialize the class."""
        self.container = container

    @abc.abstractmethod
    def run(self) -> None:
        """Run the process for the whole container."""
