from __future__ import annotations

import abc
import functools
from collections.abc import Iterable, Iterator
from dataclasses import MISSING, fields, is_dataclass
from types import MappingProxyType
from typing import Any, Protocol

from xsdata.exceptions import XmlContextError
from xsdata.formats.dataclass.models.generics import AnyElement, DerivedElement
from xsdata.formats.types import T
from xsdata.utils.hooks import load_entry_points


class FieldInfo(Protocol):
    """A class field info wrapper."""

    name: str
    init: bool
    metadata: MappingProxyType[Any, Any]
    default: Any
    default_factory: Any


class ClassType(abc.ABC):
    """An interface for class types like attrs, pydantic."""

    __slots__ = ()

    @property
    @abc.abstractmethod
    def any_element(self) -> Any:
        """Return the AnyElement used to bind wildcard element nodes."""

    @property
    @abc.abstractmethod
    def derived_element(self) -> Any:
        """Return the DerivedElement used to bind ambiguous element nodes."""

    @property
    @functools.cache  # noqa: B019
    def any_keys(self) -> frozenset[str]:
        """Return the field names of the AnyElement class."""
        return frozenset(field.name for field in self.get_fields(self.any_element))

    @property
    @functools.cache  # noqa: B019
    def derived_keys(self) -> frozenset[str]:
        """Return the field names of the DerivedElement class."""
        return frozenset(field.name for field in self.get_fields(self.derived_element))

    @abc.abstractmethod
    def is_model(self, obj: Any) -> bool:
        """Return whether the given value is binding model."""

    @abc.abstractmethod
    def verify_model(self, obj: Any) -> None:
        """Verify the given value is a binding model.

        Args:
            obj: The input model instance

        Raises:
            XmlContextError: if not supported
        """

    @abc.abstractmethod
    def get_fields(self, obj: Any) -> Iterator[FieldInfo]:
        """Return the models fields in the correct mro ordering."""

    @abc.abstractmethod
    def default_value(self, field: FieldInfo, default: Any | None = None) -> Any:
        """Return the default value or factory of the given model field."""

    @abc.abstractmethod
    def default_choice_value(self, choice: dict) -> Any:
        """Return the default value or factory of the given model field choice."""

    def create(self, clazz: type[T], params: dict[str, Any]) -> T:
        """Create a model instance from the parsed values.

        Args:
            clazz: The model class
            params: The class keyword arguments

        Returns:
            A new class instance with the given params.
        """
        return clazz(**params)

    def score_object(self, obj: Any, names: Iterable[str] | None = None) -> float:
        """Score a binding model instance by its field values types.

        Weights:
            1. None or an empty collection: 0
            2. str: 1
            3. *: 1.5

        Args:
            obj: The input object
            names: The names of the fields to score, or None to score all of them

        Returns:
            The float score value.
        """
        if obj is None:
            return -1.0

        def score(value: Any) -> float:
            if isinstance(value, str):
                return 1.0

            if value is None or (isinstance(value, (list, tuple, dict)) and not value):
                return 0.0

            return 1.5

        if self.is_model(obj):
            if names is None:
                names = {var.name for var in self.get_fields(obj)}

            return sum(score(getattr(obj, name, None)) for name in names)

        return score(obj)


class ClassTypes:
    """A class types registry.

    Attributes:
        types: A name-instance map of the registered class types
    """

    __slots__ = "types"

    def __init__(self):
        """Initialize the registry."""
        self.types: dict[str, ClassType] = {}

    def register(self, name: str, fmt: ClassType, **_: Any) -> None:
        """Register a class type instance by name.

        Args:
            name: The name of the class type
            fmt: The class type instance
            **_: No idea :(
        """
        self.types[name] = fmt

    def get_type(self, name: str) -> ClassType:
        """Get a class type instance by name.

        Args:
            name: The class type name

        Returns:
            The class type instance

        Raises:
            KeyError: If the name is not registered.
        """
        return self.types[name]


class Dataclasses(ClassType):
    """The dataclasses class type."""

    __slots__ = ()

    @property
    def any_element(self) -> Any:
        """Return the generic any element class."""
        return AnyElement

    @property
    def derived_element(self) -> Any:
        """Return the generic derived element class."""
        return DerivedElement

    def is_model(self, obj: Any) -> bool:
        """Return whether the obj is a dataclass model."""
        return is_dataclass(obj)

    def verify_model(self, obj: Any) -> None:
        """Validate whether the obj is a dataclass model.

        Args:
            obj: The input object to validate.

        Raises:
            XmlContextError: If it's not a dataclass model.
        """
        if not self.is_model(obj):
            raise XmlContextError(f"Type '{obj}' is not a dataclass.")

    def get_fields(self, obj: Any) -> Iterator[FieldInfo]:
        """Return a dataclass fields iterator."""
        yield from fields(obj)

    def default_value(self, field: FieldInfo, default: Any | None = None) -> Any:
        """Return the default value or factory of the given model field."""
        if field.default_factory is not MISSING:
            return field.default_factory

        if field.default is not MISSING:
            return field.default

        return default

    def default_choice_value(self, choice: dict) -> Any:
        """Return the default value or factory of the given model field choice."""
        factory = choice.get("default_factory")
        if callable(factory):
            return factory

        return choice.get("default")


class_types = ClassTypes()
class_types.register("dataclasses", Dataclasses())

load_entry_points("xsdata.plugins.class_types")
