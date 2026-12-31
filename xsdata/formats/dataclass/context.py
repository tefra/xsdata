import sys
from collections import defaultdict
from collections.abc import Callable, Iterator
from typing import Any

from xsdata.exceptions import XmlContextError
from xsdata.formats.dataclass.compat import class_types
from xsdata.formats.dataclass.models.builders import XmlMetaBuilder
from xsdata.formats.dataclass.models.elements import XmlMeta
from xsdata.formats.types import T
from xsdata.models.enums import DataType
from xsdata.utils.constants import return_input


class XmlContext:
    """The models context class.

    The context is responsible to provide binding metadata
    for models and their fields.

    Args:
        element_name_generator: Default element name generator
        attribute_name_generator: Default attribute name generator
        class_type: Default class type `dataclasses`
        models_package: Restrict auto locate to a specific package

    Attributes:
        cache: Internal cache for binding metadata instances
        xsi_cache: Internal cache for xsi types to class locations
        sys_modules: The number of loaded sys modules
    """

    __slots__ = (
        "attribute_name_generator",
        "cache",
        "class_type",
        "element_name_generator",
        "models_package",
        "sys_modules",
        "xsi_cache",
    )

    def __init__(
        self,
        element_name_generator: Callable = return_input,
        attribute_name_generator: Callable = return_input,
        class_type: str = "dataclasses",
        models_package: str | None = None,
    ):
        """Initialize the context."""
        self.element_name_generator = element_name_generator
        self.attribute_name_generator = attribute_name_generator
        self.class_type = class_types.get_type(class_type)

        self.cache: dict[type | tuple[type, str | None], XmlMeta] = {}
        self.xsi_cache: dict[str, list[type]] = defaultdict(list)
        self.models_package = models_package
        self.sys_modules = 0

    def reset(self) -> None:
        """Reset all internal caches."""
        self.cache.clear()
        self.xsi_cache.clear()
        self.sys_modules = 0

    def get_builder(
        self,
        globalns: dict[str, Callable] | None = None,
    ) -> XmlMetaBuilder:
        """Return a new xml meta builder instance."""
        return XmlMetaBuilder(
            class_type=self.class_type,
            element_name_generator=self.element_name_generator,
            attribute_name_generator=self.attribute_name_generator,
            globalns=globalns,
        )

    def fetch(
        self,
        clazz: type,
        parent_ns: str | None = None,
        xsi_type: str | None = None,
        globalns: dict[str, Callable] | None = None,
    ) -> XmlMeta:
        """Build the model metadata for the given class.

        Args:
            clazz: The requested dataclass type
            parent_ns: The inherited parent namespace
            xsi_type: if present it means that the given clazz is
                derived and the lookup procedure needs to check and match a
                dataclass model to the qualified name instead.
            globalns: Override the global python namespace

        Returns:
            A xml meta instance
        """
        meta = self.build(clazz, parent_ns, globalns)
        subclass = None
        if xsi_type and meta.target_qname != xsi_type:
            subclass = self.find_subclass(clazz, xsi_type)

        return self.build(subclass, parent_ns, globalns) if subclass else meta

    def build_xsi_cache(self) -> None:
        """Index all imported data classes by their xsi:type qualified name."""
        # Count before the walk, it can miss the classes of a module that another
        # thread imports in the meantime, and the next call has to walk again.
        total = len(sys.modules)
        if total == self.sys_modules:
            return

        # Fill a new dict, other threads can be reading the current one. With a
        # half-filled cache they fail to find the root class, or silently bind
        # an xsi:type to its base class and a wildcard to a generic element.
        xsi_cache: dict[str, list[type]] = defaultdict(list)
        builder = self.get_builder()
        for clazz in self.get_subclasses(object):
            if self.is_binding_model(clazz):
                meta = builder.build_class_meta(clazz)

                if meta.target_qname:
                    xsi_cache[meta.target_qname].append(clazz)

        # Set the count last, it tells other threads that the cache is ready
        self.xsi_cache = xsi_cache
        self.sys_modules = total

    def is_binding_model(self, clazz: type[T]) -> bool:
        """Return whether the clazz is a binding model.

        If the models package is not empty also validate
        the class is located within that package.

        Args:
            clazz: The class type to inspect

        Returns:
            The bool result.
        """
        if not self.class_type.is_model(clazz):
            return False

        has_valid_module = (
            hasattr(clazz, "__module__")
            and isinstance(clazz.__module__, str)
            and clazz.__module__ in sys.modules
        )

        if not has_valid_module:
            return False

        if not self.models_package:
            return True

        module = clazz.__module__
        return module == self.models_package or module.startswith(
            f"{self.models_package}."
        )

    def find_types(self, qname: str) -> list[type[T]]:
        """Find all classes that match the given xsi:type qname.

        - Ignores native schema types, xs:string, xs:float, xs:int, ...
        - Rebuild cache if new modules were imported since last run

        Args:
            qname: A namespace qualified name

        Returns:
            A list of the matched classes.
        """
        if not DataType.from_qname(qname):
            self.build_xsi_cache()
            if qname in self.xsi_cache:
                return self.xsi_cache[qname]

        return []

    def find_type(self, qname: str) -> type[T] | None:
        """Return the last imported class that matches the given xsi:type qname.

        Args:
            qname: A namespace qualified name

        Returns:
            A class type or None if no matches.
        """
        types: list[type] = self.find_types(qname)
        return types[-1] if types else None

    def find_type_by_fields(
        self,
        field_names: set[str],
        globalns: dict[str, Callable] | None = None,
    ) -> type[T] | None:
        """Find a data class that matches best the given list of field names.

        Args:
            field_names: A set of field names
            globalns: Override the global python namespace

        Returns:
            The best matching class or None if no matches. The class must
            have all the fields. If more than one classes have all the given
            fields, return the one with the least extra fields.
        """

        def get_field_diff(clazz: type) -> int:
            meta = self.build(clazz, globalns=globalns)
            return len(meta.get_field_names() - field_names)

        self.build_xsi_cache()
        choices = [
            (clazz, get_field_diff(clazz))
            for types in self.xsi_cache.values()
            for clazz in types
            if self.local_names_match(field_names, clazz, globalns)
        ]

        choices.sort(key=lambda x: (x[1], x[0].__name__))
        return choices[0][0] if choices else None

    def find_subclass(self, clazz: type, qname: str) -> type | None:
        """Find a subclass for the given clazz and xsi:type qname.

        Compare all classes that match the given xsi:type qname and return the
        first one that is either a subclass or shares the same parent class as
        the original class.

        Args:
            clazz: The input clazz type
            qname: The xsi:type to lookup from cache

        Returns:
            The matching class type or None if no matches.
        """
        types: list[type] = self.find_types(qname)
        for tp in types:
            # Why would a xml node with have a xsi:type that points
            # to parent class is beyond me, but it happens, let's protect
            # against that scenario <node xsi:type="nodeAbstract" />
            if issubclass(clazz, tp):
                continue

            for tp_mro in tp.__mro__:
                if tp_mro is not object and tp_mro in clazz.__mro__:
                    return tp

        return None

    def build(
        self,
        clazz: type,
        parent_ns: str | None = None,
        globalns: dict[str, Callable] | None = None,
    ) -> XmlMeta:
        """Fetch or build the binding metadata for the given class.

        Args:
            clazz: A class type
            parent_ns: The inherited parent namespace
            globalns: Override the global python namespace

        Returns:
            The class binding metadata instance.
        """
        meta = self.cache.get(clazz) or self.cache.get((clazz, parent_ns))
        if meta is None:
            meta = self.get_builder(globalns).build(clazz, parent_ns)
            # The parent namespace only matters to classes without their own
            has_namespace = hasattr(clazz.__dict__.get("Meta"), "namespace")
            self.cache[clazz if has_namespace else (clazz, parent_ns)] = meta
        return meta

    def build_recursive(self, clazz: type, parent_ns: str | None = None) -> None:
        """Build the binding metadata for the given class and all of its dependencies.

        This method is used in benchmarks!

        Args:
            clazz: The class type
            parent_ns: The inherited parent namespace
        """
        if clazz not in self.cache and (clazz, parent_ns) not in self.cache:
            meta = self.build(clazz, parent_ns)
            for var in meta.get_all_vars():
                types = var.element_types if var.elements else var.types
                for tp in types:
                    if self.class_type.is_model(tp):
                        self.build_recursive(tp, meta.namespace)

    def local_names_match(
        self,
        names: set[str],
        clazz: type,
        globalns: dict[str, Callable] | None = None,
    ) -> bool:
        """Check if the given field names match the given class type.

        Silently ignore, typing errors. These classes are from third
        party libraries most of them time.

        Args:
            names: A set of field names
            clazz: The class type to inspect
            globalns: Override the global python namespace

        Returns:
            Whether the class contains all the field names.
        """
        try:
            meta = self.build(clazz, globalns=globalns)
            return names <= meta.get_field_names()
        except (XmlContextError, NameError, TypeError):
            # The dataclass includes unsupported typing annotations
            # Let's remove it from xsi_cache, with a new list, because this or
            # another thread can be looping over the current one. Read the cache
            # once, another thread can replace it in the meantime.
            builder = self.get_builder()
            target_qname = builder.build_class_meta(clazz).target_qname
            xsi_cache = self.xsi_cache
            if target_qname and target_qname in xsi_cache:
                types = xsi_cache[target_qname]
                xsi_cache[target_qname] = [tp for tp in types if tp is not clazz]

            return False

    @classmethod
    def is_derived(cls, obj: Any, clazz: type) -> bool:
        """Return whether the obj is a subclass or a parent of the given class type."""
        if obj is None:
            return False

        if isinstance(obj, clazz):
            return True

        return any(x is not object and isinstance(obj, x) for x in clazz.__bases__)

    @classmethod
    def get_subclasses(cls, clazz: type) -> Iterator[type]:
        """Return an iterator of the given class subclasses.

        A dataclass with slots replaces the original class, which stays in the
        subclasses of its parents until the next garbage collection. The two
        share the mapping of the fields, and the replacement comes last.
        """
        try:
            subclasses: list[type] = clazz.__subclasses__()
        except (TypeError, AttributeError):
            return

        if not subclasses:
            return

        latest = {
            id(subclass.__dict__.get("__dataclass_fields__", subclass)): subclass
            for subclass in subclasses
        }
        for subclass in latest.values():
            yield from cls.get_subclasses(subclass)
            yield subclass
