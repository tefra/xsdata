from pathlib import Path
from typing import Any
from unittest import TestCase

from tests.integration.cases import SchemaCases


class WsdlCasesTests(SchemaCases, TestCase):
    kind = "wsdl"
    qname_tags = ("faultcode", "{http://www.w3.org/2003/05/soap-envelope}Value")

    def root_class(self, models: Any, sample: Path) -> Any:
        # Every SOAP message has the same root, the file name says its class
        return getattr(models, sample.name.split(".")[0])
