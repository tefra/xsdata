from functools import partial

import pytest

from tests import make
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.parsers import DictDecoder
from xsdata.formats.dataclass.parsers.config import ParserConfig


class TestPolymorphism:
    @pytest.mark.benchmark(group="Polymorphism")
    def test_decode_nested_subclasses(self, benchmark) -> None:
        Node = make.model("Node", child=make.element("Node | None", default=None))
        _FirstNode = make.model("FirstNode", Node)
        _SecondNode = make.model("SecondNode", Node)
        data: dict = {}
        for _ in range(6):
            data = {"child": data}

        decoder = DictDecoder(
            config=ParserConfig(globalns={"Node": Node}), context=XmlContext()
        )
        assert isinstance(benchmark(decoder.decode, data, Node), Node)

    @pytest.mark.benchmark(group="Polymorphism")
    def test_decode_empty_lists(self, benchmark) -> None:
        names = partial(make.element, list[str], default_factory=list)
        Node = make.model("Node", a=names(), b=names())
        child = partial(make.element, Node | None, default=None)
        FirstNode = make.model("FirstNode", Node, child=child(), c=names())
        _SecondNode = make.model("SecondNode", Node, child=child(), d=names())
        _ThirdNode = make.model("ThirdNode", FirstNode, e=names())
        Nodes = make.model("Nodes", node=make.element(list[Node], default_factory=list))
        data: dict = {"a": [], "b": []}
        for _ in range(3):
            data = {"a": [], "b": [], "child": data, "c": []}

        decoder = DictDecoder(context=XmlContext())
        result = benchmark(decoder.decode, {"node": [data] * 10}, Nodes)
        assert {type(node) for node in result.node} == {FirstNode}
