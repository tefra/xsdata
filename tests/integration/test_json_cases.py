from pathlib import Path
from unittest import TestCase

from tests.integration.cases import SchemaCases


class JsonCasesTests(SchemaCases, TestCase):
    kind = "json"

    def sources(self, case: Path, samples: list[Path]) -> list[Path]:
        return samples
