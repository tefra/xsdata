from pathlib import Path
from typing import Any
from unittest import TestCase

from lxml import etree

from tests.integration.cases import SchemaCases
from xsdata.formats.dataclass.context import XmlContext


class XsdCasesTests(SchemaCases, TestCase):
    kind = "xsd"

    def assert_xml(self, sample: Path, clazz: Any, context: XmlContext) -> None:
        schema = etree.parse(sample.with_name("schema.xsd"))
        # lxml can't load XSD 1.1
        if schema.getroot().get("version") != "1.1":
            etree.XMLSchema(schema).assertValid(etree.parse(sample))

        super().assert_xml(sample, clazz, context)
