from pathlib import Path
from unittest import TestCase

from tests.integration.cases import SchemaCases


class XmlCasesTests(SchemaCases, TestCase):
    kind = "xml"

    def sources(self, case: Path, samples: list[Path]) -> list[Path]:
        return samples
