import inspect
import sys
from dataclasses import field, make_dataclass
from functools import partial
from typing import Any

FIELD_OPTIONS = ("default", "default_factory", "init", "kw_only")


def var(tp: Any, /, **metadata: Any) -> tuple[Any, Any]:
    options = {key: metadata.pop(key) for key in FIELD_OPTIONS if key in metadata}
    return tp, field(metadata=metadata, **options)


element = partial(var, type="Element")
elements = partial(var, type="Elements")
attribute = partial(var, type="Attribute")
attributes = partial(var, type="Attributes")
text = partial(var, type="Text")
wildcard = partial(var, type="Wildcard")
ignored = partial(var, type="Ignore")


def model(
    name: str,
    /,
    *bases: type,
    meta: dict[str, Any] | None = None,
    options: dict[str, Any] | None = None,
    **fields: Any,
) -> Any:
    """Create a dataclass from types, or from the functions above for more options.

    A name with a dot is a nested class: Outer.Inner.
    """
    caller = sys._getframe(1)
    if not caller.f_code.co_flags & inspect.CO_OPTIMIZED:
        raise RuntimeError(
            f"Make {name} in the test that needs it, or in setUp. Outside of a function "
            "it stays loaded, and can turn up in other tests."
        )

    clazz = make_dataclass(
        name,
        [
            (key, *value) if isinstance(value, tuple) else (key, value)
            for key, value in fields.items()
        ],
        bases=bases,
        namespace={"Meta": type("Meta", (), meta)} if meta else {},
        **(options or {}),
    )
    # The string annotations and models_package need the module of the caller
    clazz.__name__ = name.rpartition(".")[2]
    clazz.__module__ = caller.f_globals["__name__"]
    return clazz
