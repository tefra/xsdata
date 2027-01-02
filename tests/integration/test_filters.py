import importlib
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.etree.ElementTree import canonicalize

from click.testing import CliRunner

from tests import fixtures_dir
from xsdata.cli import cli
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.parsers.handlers import LxmlEventHandler, XmlEventHandler
from xsdata.formats.dataclass.serializers import XmlSerializer


class FiltersTests(TestCase):
    def test_actions(self) -> None:
        case = fixtures_dir.joinpath("xsd/filters")
        config = case.joinpath(".xsdata.xml").read_text(encoding="utf-8")
        source = case.joinpath("sample.xml").read_text(encoding="utf-8")
        ignored = (
            '<geo:point unit="m"><geo:x>1</geo:x></geo:point>',
            "<geo:label><geo:value>four</geo:value></geo:label>",
            "<center><geo:x>2</geo:x></center>",
            "<geo:label><geo:value>A</geo:value></geo:label>",
            "<geo:label><geo:value>L</geo:value></geo:label>",
        )
        outputs = {"exclude": source, "ignore": source}
        for xml in ignored:
            self.assertIn(xml, source)
            outputs["ignore"] = outputs["ignore"].replace(xml, "")

        runs = (
            ("exclude", "--compound-fields"),
            ("ignore", "--compound-fields"),
            ("ignore", "--no-compound-fields"),
        )
        for action, option in runs:
            with (
                self.subTest(action=action, option=option),
                TemporaryDirectory() as tmp,
                chdir(tmp),
            ):
                package = f"filters_{action}{option[1:].replace('-', '_')}"
                Path("config.xml").write_text(config.replace("exclude", action))
                args = ["generate", str(case.joinpath("schema.xsd")), option]
                args.extend(["--config", "config.xml", "--package", package])
                result = CliRunner().invoke(cli, args, catch_exceptions=False)
                self.assertEqual(0, result.exit_code, result.output)

                models = importlib.import_module(package)
                self.assertEqual(
                    ["Area", "City", "Place", "Root", "ShapeType", "Text", "Unit"],
                    sorted(models.__all__),
                )
                for handler in (LxmlEventHandler, XmlEventHandler):
                    ns_map: dict[str | None, str] = {}
                    parser = XmlParser(handler=handler)
                    obj = parser.from_string(source, models.Root, ns_map)
                    actual = XmlSerializer().render(obj, ns_map)
                    self.assertEqual(
                        canonicalize(outputs[action]), canonicalize(actual)
                    )
