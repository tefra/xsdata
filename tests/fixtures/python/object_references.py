from typing import Any

from tests.fixtures.python.id_references import index_ids, walk
from xsdata.formats.converter import Converter, converter


class Ref:
    """A reference to an object, or only its ID until link_refs finds the object."""

    def __init__(self, target: Any) -> None:
        self.target = target

    @property
    def id(self) -> str:
        return self.target if isinstance(self.target, str) else self.target.id

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Ref) and self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)

    def __repr__(self) -> str:
        return f"Ref({self.id!r})"


class RefConverter(Converter):
    def deserialize(self, value: Any, **kwargs: Any) -> Ref:
        return Ref(value.strip())

    def serialize(self, value: Ref, **kwargs: Any) -> str:
        return value.id


converter.register_converter(Ref, RefConverter())


def link_refs(root, context) -> None:
    ids = index_ids(root, context)
    for value, _, _ in walk(root, context):
        if isinstance(value, Ref):
            if value.id not in ids:
                raise ValueError(f"Unknown ID: {value.id}")
            value.target = ids[value.id]
