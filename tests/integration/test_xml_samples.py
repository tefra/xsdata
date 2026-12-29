import importlib
import os
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from click.testing import CliRunner

from tests import root
from xsdata.cli import cli
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.serializers.config import SerializerConfig

os.chdir(root)


class XmlSamplesTests(TestCase):
    def test_round_trip(self) -> None:
        xsi = 'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'
        cases = {
            "empty_and_attribute": ['<a><b x="1"/><b/></a>'],
            "empty_and_child": ["<a><b/><b><c>1</c></b></a>"],
            "empty_in_other_document": ['<a><b x="1"/></a>', "<a><b/></a>"],
            "empty_in_other_parent": ['<a><c><b/></c><d><b x="1"/></d></a>'],
            "leading_zeros": [
                '<a x="01"><b>02</b><c y="1">03</c></a>',
                '<a x="10"><b>20</b><c y="1">30</c></a>',
            ],
            "text_and_attribute": ['<a><b>t</b><b x="1"/></a>'],
            "text_and_children": ["<a><b>t</b><b><c>1</c><c>2</c></b></a>"],
            "mixed": ["<a>x<p>q</p>y<p><c>1</c></p><q>s</q></a>"],
            "nil": [f'<a><b {xsi} xsi:nil="true"/></a>'],
            "nil_and_attribute": [f'<a><b {xsi} x="1" xsi:nil="true"/><b/></a>'],
            "nil_and_text": [f'<a><b {xsi} xsi:nil="true"/><b>3</b></a>'],
            "nil_and_children": [
                f'<a><b {xsi} x="1" xsi:nil="true"/><b><c>1</c><c>2</c></b></a>'
            ],
            "nil_in_other_document": [
                '<a><b x="1"/></a>',
                f'<a><b {xsi} xsi:nil="true"/></a>',
            ],
        }
        config = SerializerConfig(xml_declaration=False)

        for name, documents in cases.items():
            with self.subTest(name=name), TemporaryDirectory() as tmp, chdir(tmp):
                package = f"xml_samples_{name}"
                clazz = self.generate(documents, package)
                context = XmlContext(models_package=package)
                parser = XmlParser(context=context)
                serializer = XmlSerializer(context=context, config=config)

                for document in documents:
                    obj = parser.from_string(document, clazz)
                    self.assertEqual(document, serializer.render(obj).strip())

    def generate(self, documents: list[str], package: str) -> type:
        for index, document in enumerate(documents):
            Path(f"{index}.xml").write_text(document, encoding="utf-8")

        args = ["generate", ".", "--package", package, "-ss", "single-package"]
        result = CliRunner().invoke(cli, args, catch_exceptions=False)
        self.assertEqual(0, result.exit_code, result.output)
        return importlib.import_module(package).A
