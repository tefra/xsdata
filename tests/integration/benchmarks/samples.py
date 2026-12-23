import importlib
import os
from pathlib import Path

import pytest
from lxml import etree

from tests import root


def samples_path() -> Path:
    """Return the xsdata-samples checkout, skip the benchmark if there is none."""
    path = os.environ.get("XSDATA_SAMPLES")
    if path:
        return Path(path).resolve(strict=True)

    sibling = root.parent.joinpath("xsdata-samples")
    if not sibling.exists():
        pytest.skip("Clone xsdata-samples next to xsdata or set XSDATA_SAMPLES")

    return sibling


def load_model(module: str, name: str) -> type:
    return getattr(importlib.import_module(module), name)


def trim(source: Path, limits: dict[str, int]) -> bytes:
    """Return the document with up to the given number of siblings per tag."""
    tree = etree.parse(source)
    for tag, limit in limits.items():
        for parent in {el.getparent() for el in tree.iter(f"{{*}}{tag}")}:
            for extra in parent.findall(f"{{*}}{tag}")[limit:]:
                parent.remove(extra)

    return etree.tostring(tree)
