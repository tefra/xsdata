import os
import subprocess
import sys
from unittest import TestCase, skipIf

from tests import root


class LazyImportsTests(TestCase):
    @skipIf(sys.version_info < (3, 15), "Lazy imports need Python 3.15")
    def test_default_xml_classes_without_lxml(self) -> None:
        script = (
            "import sys; sys.modules['lxml'] = None\n"
            "from xsdata.formats.dataclass.parsers import handlers\n"
            "from xsdata.formats.dataclass.serializers import writers\n"
            "print(handlers.default_handler().__name__)\n"
            "print(writers.DEFAULT_XML_WRITER.__name__)"
        )
        output = subprocess.run(
            [sys.executable, "-X", "lazy_imports=all", "-c", script],
            capture_output=True,
            text=True,
            env={**os.environ, "PYTHONPATH": str(root)},
        )
        self.assertEqual("", output.stderr)
        self.assertEqual("XmlEventHandler\nXmlEventWriter\n", output.stdout)
