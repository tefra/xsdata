import abc
from collections.abc import Callable, Iterator

from xsdata.codegen.models import Attr, AttrType, Class
from xsdata.models.config import GeneratorConfig
from xsdata.utils.constants import return_true


class ContainerInterface(abc.ABC):
    """A class list wrapper with an easy access api.

    Args:
        config: The generator configuration instance
    """

    __slots__ = ("config", "data")

    def __init__(self, config: GeneratorConfig):
        """Initialize the container."""
        self.config = config
        self.data: dict[str, list[Class]] = {}

    @abc.abstractmethod
    def __iter__(self) -> Iterator[Class]:
        """Yield an iterator for the class map values."""

    @abc.abstractmethod
    def process(self) -> None:
        """Run the processor and filter steps."""

    @abc.abstractmethod
    def find(self, qname: str, condition: Callable = return_true) -> Class | None:
        """Find class that matches the given qualified name and condition callable.

        Classes are allowed to have the same qualified name, e.g. xsd:Element
        extending xsd:ComplexType with the same name, you can provide and additional
        callback to filter the classes like the tag.

        Args:
            qname: The qualified name of the class
            condition: A user callable to filter further

        Returns:
            A class instance or None if no match found.
        """

    @abc.abstractmethod
    def find_inner(self, source: Class, qname: str) -> Class:
        """Search by qualified name for a specific inner class or fail.

        Args:
            source: The source class to search for the inner class
            qname: The qualified name of the inner class to look up

        Returns:
            The inner class instance

        Raises:
            CodeGenerationError: If the inner class is not found.
        """

    @abc.abstractmethod
    def first(self, qname: str, condition: Callable = return_true) -> Class:
        """Return the first class that matches the qualified name and condition.

        Unlike find, the matching class is not processed for the current step.

        Args:
            qname: The qualified name of the class
            condition: A user callable to filter further

        Returns:
            The first matching class

        Raises:
            KeyError: If no class matches the qualified name and condition
        """

    @abc.abstractmethod
    def add(self, item: Class) -> None:
        """Add class instance to the container.

        Args:
            item: The class instance to add
        """

    @abc.abstractmethod
    def remove(self, *items: Class) -> None:
        """Safely remove classes from the container.

        Args:
            items: The classes to remove
        """

    @abc.abstractmethod
    def extend(self, items: list[Class]) -> None:
        """Add a list of classes to the container.

        Args:
            items: The list of class instances to add
        """

    @abc.abstractmethod
    def reset(self, item: Class, qname: str) -> None:
        """Update the given class qualified name.

        Args:
            item: The target class instance to update
            qname: The new qualified name of the class
        """

    @abc.abstractmethod
    def set(self, items: list[Class]) -> None:
        """Set the list of classes to the container.

        Args:
            items: The list of classes
        """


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

    def __init__(self, container: ContainerInterface):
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

    @abc.abstractmethod
    def process(self, target: Class) -> None:
        """Process entrypoint for a class.

        Args:
            target: The target class instance
        """


class ContainerHandlerInterface(abc.ABC):
    """A codegen interface for processing the whole class container.

    Args:
        container: The class container instance
    """

    __slots__ = "container"

    def __init__(self, container: ContainerInterface):
        """Initialize the class."""
        self.container = container

    @abc.abstractmethod
    def run(self) -> None:
        """Run the process for the whole container."""
