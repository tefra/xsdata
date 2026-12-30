from collections.abc import Iterator
from typing import Any

from xsdata.utils.namespaces import is_ncname


def index_ids(root, context) -> dict[str, Any]:
    ids = {}
    refs = set()
    for value, parent, var in walk(root, context):
        if not isinstance(value, str) or not is_ncname(value):
            continue

        if var.id:
            if value in ids:
                raise ValueError(f"Duplicate ID: {value}")
            ids[value] = parent
        elif var.idref:
            refs.add(value)

    unknown = refs - ids.keys()
    if unknown:
        raise ValueError(f"Unknown IDs: {sorted(unknown)}")

    return ids


def walk(value, context, namespace=None, parent=None, var=None) -> Iterator[tuple]:
    if isinstance(value, (list, tuple)):
        for item in value:
            yield from walk(item, context, namespace, parent, var)
    elif context.class_type.is_model(value):
        meta = context.build(type(value), namespace)
        for var in meta.get_all_vars():
            child = getattr(value, var.name)
            yield from walk(child, context, meta.namespace, value, var)
    else:
        yield value, parent, var
