import os
import subprocess
import sys
import tempfile
from contextlib import chdir
from pathlib import Path
from unittest import TestCase, mock

from click.testing import CliRunner

from tests import root
from xsdata.cli import cli

SHAPES = """
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:complexType name="Shape"/>
  <xs:complexType name="Circle">
    <xs:complexContent>
      <xs:extension base="Shape">
        <xs:attribute name="radius" type="xs:int"/>
      </xs:extension>
    </xs:complexContent>
  </xs:complexType>
  <xs:element name="Drawing">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="shape" type="Shape" minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
"""

SCRIPT = """
import sys
from models import Drawing
from xsdata.formats.dataclass.parsers import XmlParser

XmlParser().from_string("<Drawing><shape/></Drawing>", Drawing)
print("models.circle" in sys.modules)

from models import *
source = (
    '<Drawing xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
    '<shape xsi:type="Circle" radius="1"/></Drawing>'
)
print(XmlParser().from_string(source, Drawing))
"""


class LazyImportsTests(TestCase):
    def test_classes_are_imported_on_first_use(self) -> None:
        with tempfile.TemporaryDirectory() as folder, chdir(folder):
            Path("shapes.xsd").write_text(SHAPES)
            args = ["generate", "shapes.xsd", "-p", "models", "-ss", "clusters"]
            with (
                mock.patch.dict(sys.modules),
                mock.patch.object(sys, "path", list(sys.path)),
            ):
                result = CliRunner().invoke(cli, [*args, "--lazy-imports"])

            self.assertIsNone(result.exception, result.output)
            output = subprocess.run(
                [sys.executable, "-c", SCRIPT],
                capture_output=True,
                text=True,
                env={**os.environ, "PYTHONPATH": f"{folder}{os.pathsep}{root}"},
            )

        self.assertEqual("", output.stderr)
        self.assertEqual("False\nDrawing(shape=Circle(radius=1))\n", output.stdout)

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
