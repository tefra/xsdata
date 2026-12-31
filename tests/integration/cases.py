import importlib
from contextlib import chdir
from functools import partial
from json import loads
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from warnings import catch_warnings, simplefilter
from xml.etree.ElementTree import canonicalize

from click.testing import CliRunner

from tests import fixtures_dir, root
from xsdata.cli import cli
from xsdata.exceptions import ConverterWarning
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.parsers import JsonParser, XmlParser
from xsdata.formats.dataclass.parsers.handlers import LxmlEventHandler, XmlEventHandler
from xsdata.formats.dataclass.serializers import (
    JsonSerializer,
    PycodeSerializer,
    XmlSerializer,
)
from xsdata.formats.dataclass.serializers.writers import LxmlEventWriter, XmlEventWriter
from xsdata.utils.testing import filter_none


class SchemaCases:
    """Generate each case of a kind, and read and write its documents."""

    kind: str
    qname_tags: tuple[str, ...] = ()

    def test_round_trip(self) -> None:
        cases = sorted(fixtures_dir.glob(f"{self.kind}/[!_]*/"))
        self.assertTrue(cases, "The folder has no cases")
        for case in cases:
            name = case.name
            with self.subTest(name=name), TemporaryDirectory() as tmp, chdir(tmp):
                samples = [*case.glob("[!.]*.xml"), *case.glob("*.json")]
                self.assertTrue(samples, "The case has no documents")
                package = f"case_{self.kind}_{name}"
                sources = self.sources(case, samples)
                self.generate(case, sources, package)
                # Other tests import the committed models before they are updated
                if case.joinpath("__init__.py").exists():
                    committed = f"tests.fixtures.{self.kind}.{name}"
                    with chdir(root):
                        self.generate(case, sources, committed)

                models = importlib.import_module(package)
                context = XmlContext(models_package=package)
                for sample in samples:
                    clazz = self.root_class(models, sample)
                    if sample.suffix == ".json":
                        self.assert_json(sample, clazz, context)
                    else:
                        self.assert_xml(sample, clazz, context)

    def sources(self, case: Path, samples: list[Path]) -> list[Path]:
        return [case.joinpath(f"schema.{self.kind}")]

    def root_class(self, models: Any, sample: Path) -> Any:
        return None

    def generate(self, case: Path, sources: list[Path], package: str) -> None:
        args = ["generate", *map(str, sources), "--package", package]
        config = case.joinpath(".xsdata.xml")
        if config.exists():
            args.extend(["--config", str(config)])

        result = CliRunner().invoke(cli, args, catch_exceptions=False)
        self.assertEqual(0, result.exit_code, result.output)
        self.assertNotIn("Unknown config option", result.output)

    def assert_json(self, sample: Path, clazz: Any, context: XmlContext) -> None:
        obj = JsonParser(context=context).from_path(sample, clazz)
        actual = loads(JsonSerializer(context=context).render(obj))
        expected = loads(sample.read_text(encoding="utf-8"))
        self.assertEqual(filter_none(expected), filter_none(actual))

    def assert_xml(self, sample: Path, clazz: Any, context: XmlContext) -> None:
        for handler, writer in (
            (LxmlEventHandler, LxmlEventWriter),
            (XmlEventHandler, XmlEventWriter),
        ):
            serializer = XmlSerializer(context=context, writer=writer)
            ns_map: dict[str | None, str] = {}
            with catch_warnings():
                simplefilter("error", ConverterWarning)
                parser = XmlParser(context=context, handler=handler)
                obj = parser.from_path(sample, clazz, ns_map)

            xml = serializer.render(obj, ns_map)
            source = sample.read_text(encoding="utf-8").strip()
            canonical = partial(
                canonicalize,
                strip_text="\n" in source,
                rewrite_prefixes=True,
                qname_aware_tags=self.qname_tags,
            )
            self.assertEqual(canonical(source), canonical(xml))

            namespace: dict[str, Any] = {}
            exec(PycodeSerializer(context=context).render(obj), namespace)
            self.assertEqual(xml, serializer.render(namespace["obj"], ns_map))
