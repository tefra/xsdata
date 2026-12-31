import json
from unittest import TestCase

from tests import make
from xsdata.formats.dataclass.context import XmlContext
from xsdata.utils.debug import convert


class DebugTests(TestCase):
    def test_convert_context_cache(self) -> None:
        Child = make.model("Child", value=make.element(str))
        Owner = make.model("Owner", meta={"namespace": "urn:o"}, child=Child)
        context = XmlContext()
        context.build_recursive(Owner)

        result = json.loads(json.dumps(convert(context.cache)))

        self.assertEqual(
            {
                "tests.utils.test_debug.Owner": "{urn:o}Owner",
                "['tests.utils.test_debug.Child', 'urn:o']": "{urn:o}Child",
            },
            {key: meta["qname"] for key, meta in result.items()},
        )
