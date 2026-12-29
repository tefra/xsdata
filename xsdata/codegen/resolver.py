import itertools
import logging
import re
from collections.abc import Iterator

from toposort import toposort_flatten

from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.models import Class, Import, get_slug
from xsdata.utils import collections, text

logger = logging.getLogger(__name__)


class DependenciesResolver:
    """The dependencies resolver class.

    Calculate what classes need to be imported
    per package, with aliases support.

    Args:
        registry: The full class qname-module map.

    Attributes:
        aliases: The generated aliases dictionary
        imports: The list of generated imports
        class_list: The topo-sorted list of class qnames
        class_map: A qname-class map

    """

    __slots__ = "aliases", "class_list", "class_map", "imports", "registry"

    def __init__(self, registry: dict[str, str]):
        """Initialize the resolver."""
        self.registry = registry
        self.aliases: dict[str, str] = {}
        self.imports: list[Import] = []
        self.class_list: list[str] = []
        self.class_map: dict[str, Class] = {}

    def process(self, classes: list[Class]) -> None:
        """Resolve the dependencies for the given class list.

        Reset previously resolved imports and aliases.

        Args:
            classes: A list of classes that belong to the same target module
        """
        self.imports.clear()
        self.aliases.clear()
        self.class_map = self.create_class_map(classes)
        self.class_list = self.create_class_list(classes)
        self.resolve_imports()

    def sorted_imports(self) -> list[Import]:
        """Return a new sorted by name list of import instances."""
        return sorted(self.imports, key=lambda x: x.name)

    def sorted_classes(self) -> list[Class]:
        """Apply aliases and return the sorted the generated class list."""
        result = []
        for name in self.class_list:
            obj = self.class_map.get(name)
            if obj is not None:
                self.apply_aliases(obj)
                result.append(obj)
        return result

    def apply_aliases(self, target: Class) -> None:
        """Apply import aliases to the target class.

        Update attr and extension types to point to the
        new class aliases. Process inner classes too!

        Forward references point to inner classes, which may
        share the qualified name of an aliased import, skip them.

        Args:
            target: The target class instance to process
        """
        for attr_type in target.types():
            if attr_type.forward:
                attr_type.alias = None
            else:
                attr_type.alias = self.aliases.get(attr_type.qname)

    def resolve_imports(self) -> None:
        """Build the list of class imports and set aliases if necessary.

        Protect the names of the module classes and their inner
        classes. Inner class names shadow module names when type
        hints are evaluated in the class namespace, e.g. pydantic.
        """
        self.imports = [
            Import(qname=qname, source=self.get_class_module(qname))
            for qname in self.import_classes()
        ]
        protected: set[str] = set()
        for obj in self.class_map.values():
            protected.update(self.class_slugs(obj))

        self.resolve_conflicts(self.imports, protected)
        self.set_aliases()

    @classmethod
    def class_slugs(cls, target: Class) -> Iterator[str]:
        """Yield the slugs of the target class and its inner classes."""
        yield target.slug
        for inner in target.inner:
            yield from cls.class_slugs(inner)

    def set_aliases(self) -> None:
        """Store generated aliases."""
        self.aliases = {imp.qname: imp.alias for imp in self.imports if imp.alias}

    @classmethod
    def resolve_conflicts(cls, imports: list[Import], protected: set):
        """Find naming conflicts between imports and generate aliases.

        Example:
            from foo.bar import MyType as BarMyType
            from bar.foo import MyType as FooMyType

        Args:
            imports: The list of class import instances
            protected: The set of protected class names from the module
        """
        for slug, group in collections.group_by(imports, key=get_slug).items():
            if len(group) == 1:
                if slug in protected:
                    imp = group[0]
                    module = imp.source.split(".")[-1]
                    imp.alias = f"{module}:{imp.name}"
                continue

            for index, cur in enumerate(group):
                cmp = group[index + 1] if index == 0 else group[index - 1]
                parts = re.split("[_.]", cur.source)
                cmp_parts = re.split("[_.]", cmp.source)
                diff = set(parts) - set(cmp_parts)

                add = "_".join(part for part in parts if part in diff)
                if not add:
                    # Every part also occurs in the other source, e.g.
                    # pkg_a.pkg_a and pkg_a.pkg_b, compare by position.
                    pairs = itertools.zip_longest(parts, cmp_parts)
                    add = "_".join(
                        part for part, other in pairs if part and part != other
                    )
                if not add:
                    add = cur.source.split(".")[-1]

                cur.alias = f"{add}:{cur.name}"

        cls.resolve_alias_conflicts(imports, protected)

    @classmethod
    def resolve_alias_conflicts(cls, imports: list[Import], protected: set[str]):
        """Add a numeric suffix to the aliases that match another name.

        Args:
            imports: The list of class import instances
            protected: The set of protected class names from the module
        """
        reserved = protected | {imp.slug for imp in imports if not imp.alias}
        for imp in imports:
            if not imp.alias:
                continue

            alias = imp.alias
            index = 0
            while text.alnum(imp.alias) in reserved:
                index += 1
                imp.alias = f"{alias}_{index}"

            reserved.add(text.alnum(imp.alias))

    def get_class_module(self, qname: str) -> str:
        """Return the module for the given qualified class name.

        Args:
            qname: The namespace qualified name of the class

        Raises:
            CodeGenerationError: if name doesn't exist.
        """
        if qname not in self.registry:
            raise CodegenError("Failed to resolve dependency", qname=qname)
        return self.registry[qname]

    def import_classes(self) -> list[str]:
        """Return a list of class qnames that need to be imported."""
        return [qname for qname in self.class_list if qname not in self.class_map]

    @staticmethod
    def create_class_list(classes: list[Class]) -> list[str]:
        """Use topology sort to return a flat list for all the dependencies.

        Circular references are only safe to skip inside the module, the
        rest need an import, even if it fails the imports validation.
        """
        qnames = {obj.qname for obj in classes}
        return toposort_flatten(
            {
                obj.qname: set(obj.dependencies())
                | (set(obj.dependencies(allow_circular=True)) - qnames)
                for obj in classes
            }
        )

    @staticmethod
    def create_class_map(classes: list[Class]) -> dict[str, Class]:
        """Index the list of classes by their qualified names.

        Raises:
            CodeGenerationError: If two classes have the same qname.

        Returns:
            A qname-class map.
        """
        result: dict[str, Class] = {}
        for obj in classes:
            if obj.qname in result:
                raise CodegenError("Duplicate class during resolve", qname=obj.qname)
            result[obj.qname] = obj

        return result
