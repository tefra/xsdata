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
