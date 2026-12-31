from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from enum import Enum
from io import StringIO
from typing import Any, TextIO

from xsdata.formats.dataclass.context import XmlContext
from xsdata.utils import collections
from xsdata.utils.objects import literal_value, rename_type

spaces = "    "


unset = object()


@dataclass
class PycodeSerializer:
    """Pycode serializer for data class instances.

    Generate python pretty representation code from a model instance.

    Args:
        context: The models context instance
    """

    context: XmlContext = field(default_factory=XmlContext)

    def render(self, obj: object, var_name: str = "obj") -> str:
        """Serialize the input model instance to python representation string.

        Args:
            obj: The input model instance to serialize
            var_name: The var name to assign the model instance

        Returns:
            The serialized representation string.
        """
        output = StringIO()
        self.write(output, obj, var_name)
        return output.getvalue()

    def write(self, out: TextIO, obj: Any, var_name: str) -> None:
        """Write the given object to the output text stream.

        Args:
            out: The output text stream
            obj: The input model instance to serialize
            var_name: The var name to assign the model instance
        """
        names: dict[tuple[str, str], str] = {}

        tmp = StringIO()
        for chunk in self.repr_object(obj, 0, names):
            tmp.write(chunk)

        imports = self.build_imports(names)
        out.write(imports)
        out.write("\n\n")
        out.write(f"{var_name} = ")
        out.write(tmp.getvalue())
        out.write("\n")

    @classmethod
    def build_imports(cls, names: Mapping[tuple[str, str], str]) -> str:
        """Build a list of imports from the given names.

        Args:
            names: A module and class name to code name mapping

        Returns:
            The `import x` and `from x import y` statements as string.
        """
        imports = set()
        for (module, name), alias in names.items():
            if module != "builtins":
                if not all(part.isidentifier() for part in module.split(".")):
                    raise ValueError(f"Invalid module name for import: {module!r}")
                if not name:
                    imports.add(f"import {module}\n")
                    continue
                if not name.isidentifier():
                    raise ValueError(f"Invalid type name for import: {name!r}")

                suffix = "" if alias == name else f" as {alias}"
                imports.add(f"from {module} import {name}{suffix}\n")

        return "".join(sorted(imports))

    @classmethod
    def code_name(cls, tp: type, names: dict[tuple[str, str], str]) -> str:
        """Return the name of the type in the code and register its import.

        Classes from different modules with the same name get an import alias.

        Args:
            tp: The type to name
            names: The module and class name to code name mapping

        Returns:
            The qualified name of the type, starting with the imported name.
        """
        name, dot, nested = tp.__qualname__.partition(".")
        key = tp.__module__, name
        if key not in names:
            alias = name
            index = 1
            while alias in names.values():
                index += 1
                alias = f"{name}_{index}"

            names[key] = alias

        return f"{names[key]}{dot}{nested}"

    @classmethod
    def register_repr(
        cls, obj: Any, value: str, names: dict[tuple[str, str], str]
    ) -> str:
        """Register the import that the repr of an object needs.

        Args:
            obj: The object
            value: The repr of the object
            names: The module and class name to code name mapping

        Returns:
            The repr with the imported name.
        """
        module = type(obj).__module__
        if value.startswith(f"{module}."):
            # The repr includes the module, e.g. `datetime.date(2024, 1, 15)`
            names[module, ""] = module
            return value

        alias = cls.code_name(type(obj), names)
        return rename_type(value, type(obj).__name__, alias)

    def repr_object(
        self, obj: Any, level: int, names: dict[tuple[str, str], str]
    ) -> Iterator[str]:
        """Write the given object as repr code.

        Args:
            obj: The input object to serialize
            level: The current object level
            names: The module and class name to code name mapping

        Yields:
            An iterator of the representation strings.
        """
        if collections.is_array(obj):
            yield from self.repr_array(obj, level, names)
        elif isinstance(obj, dict):
            yield from self.repr_mapping(obj, level, names)
        elif self.context.class_type.is_model(obj):
            yield from self.repr_model(obj, level, names)
        elif isinstance(obj, Enum):
            yield f"{self.code_name(type(obj), names)}.{obj.name}"
        else:
            value = self.register_repr(obj, literal_value(obj), names)

            tzinfo = getattr(obj, "tzinfo", None)
            if tzinfo is not None:
                # The repr of a datetime or time includes the repr of its tzinfo
                self.register_repr(tzinfo, repr(tzinfo), names)

            yield value

    def repr_array(
        self,
        obj: list | set | frozenset | tuple,
        level: int,
        names: dict[tuple[str, str], str],
    ) -> Iterator[str]:
        """Convert an iterable object to repr code.

        Args:
            obj: A list, set, tuple instance
            level: The current object level
            names: The module and class name to code name mapping

        Yields:
            An iterator of the representation strings.
        """
        if not obj:
            yield str(obj)
            return

        if isinstance(obj, tuple):
            start, end = "(", ")"
        elif isinstance(obj, frozenset):
            start, end = "frozenset({", "})"
        elif isinstance(obj, set):
            start, end = "{", "}"
        else:
            start, end = "[", "]"

        next_level = level + 1
        yield f"{start}\n"
        for val in obj:
            yield spaces * next_level
            yield from self.repr_object(val, next_level, names)
            yield ",\n"

        yield f"{spaces * level}{end}"

    def repr_mapping(
        self, obj: Mapping, level: int, names: dict[tuple[str, str], str]
    ) -> Iterator[str]:
        """Convert a map object to repr code.

        Args:
            obj: A map instance
            level: The current object level
            names: The module and class name to code name mapping

        Yields:
            An iterator of the representation strings.
        """
        if not obj:
            yield str(obj)
            return

        next_level = level + 1
        yield "{\n"
        for key, value in obj.items():
            yield spaces * next_level
            yield from self.repr_object(key, next_level, names)
            yield ": "
            yield from self.repr_object(value, next_level, names)
            yield ",\n"

        yield f"{spaces * level}}}"

    def repr_model(
        self, obj: Any, level: int, names: dict[tuple[str, str], str]
    ) -> Iterator[str]:
        """Convert a data model instance to repr code.

        Args:
            obj: A map instance
            level: The current object level
            names: The module and class name to code name mapping

        Yields:
            An iterator of the representation strings.
        """
        yield f"{self.code_name(type(obj), names)}(\n"

        next_level = level + 1
        index = 0
        for f in self.context.class_type.get_fields(obj):
            if not f.init:
                continue

            value = getattr(obj, f.name)
            default = self.context.class_type.default_value(f, default=unset)
            if default is not unset and (
                (callable(default) and default() == value) or default == value
            ):
                continue

            if index:
                yield f",\n{spaces * next_level}{f.name}="
            else:
                yield f"{spaces * next_level}{f.name}="

            yield from self.repr_object(value, next_level, names)

            index += 1

        yield f"\n{spaces * level})"
