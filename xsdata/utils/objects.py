import math
from decimal import Decimal
from typing import Any
from xml.etree.ElementTree import QName

from xsdata.utils import text


def update(obj: Any, **kwargs: Any) -> None:
    """Update an object from keyword arguments with dotted keys."""

    def attrsetter(obj: Any, attr: str, value: Any) -> None:
        names = attr.split(".")
        last = names.pop()
        for name in names:
            obj = getattr(obj, name)

        setattr(obj, last, value)

    for key, value in kwargs.items():
        attrsetter(obj, key, value)


def literal_value(value: Any) -> str:
    """Return the value for code generation."""
    if isinstance(value, float):
        return str(value) if math.isfinite(value) else f'float("{value}")'

    if isinstance(value, QName):
        return f'QName("{text.escape_string(value.text)}")'

    if isinstance(value, Decimal) and value.is_finite():
        number = int(value)
        if Decimal(number).as_tuple() == value.as_tuple():
            return f"Decimal({number})"

    return repr(value)


def rename_type(code: str, name: str, alias: str) -> str:
    """Use the import alias of the type in the code of a value."""
    return code if alias == name else code.replace(f"{name}(", f"{alias}(", 1)
