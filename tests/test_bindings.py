from unittest import TestCase

from xsdata import bindings
from xsdata.formats.dataclass import parsers, serializers


class BindingsTests(TestCase):
    def test_exports(self) -> None:
        expected = {*parsers.__all__, *serializers.__all__}
        expected |= {"AnyElement", "DerivedElement"}
        expected |= {"ParserConfig", "SerializerConfig", "XmlContext"}
        expected.remove("DictFactory")

        self.assertEqual(expected, set(bindings.__all__))
