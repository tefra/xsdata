from dataclasses import dataclass, field

import pytest

from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.parsers import DictDecoder


@dataclass
class Node:
    child: "Node | None" = field(default=None, metadata={"type": "Element"})


@dataclass
class FirstNode(Node): ...


@dataclass
class SecondNode(Node): ...


class TestPolymorphism:
    @pytest.mark.benchmark(group="Polymorphism")
    def test_decode_nested_subclasses(self, benchmark) -> None:
        data: dict = {}
        for _ in range(6):
            data = {"child": data}

        decoder = DictDecoder(context=XmlContext())
        assert isinstance(benchmark(decoder.decode, data, Node), Node)
