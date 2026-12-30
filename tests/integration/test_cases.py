import importlib
from contextlib import chdir
from json import loads
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest import TestCase
from xml.etree.ElementTree import canonicalize

from click.testing import CliRunner
from lxml import etree

from tests import fixtures_dir, root
from xsdata.cli import cli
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


class CasesTests(TestCase):
    def test_round_trip(self) -> None:
        cases = [
            (kind, case)
            for kind in ("dtd", "json", "wsdl", "xml", "xsd")
            for case in sorted(fixtures_dir.glob(f"{kind}/[!_]*/"))
        ]
        for kind, case in cases:
            name = case.name
            committed = case.joinpath("__init__.py").exists()
            with (
                self.subTest(kind=kind, name=name),
                TemporaryDirectory() as tmp,
                chdir(root if committed else tmp),
            ):
                samples = [*case.glob("[!.]*.xml"), *case.glob("*.json")]
                self.assertTrue(samples, "The case has no documents")
                schema = case.joinpath(f"schema.{kind}")
                sources = samples if kind in ("xml", "json") else [schema]
                package = f"case_{kind}_{name}"
                if committed:
                    package = f"tests.fixtures.{kind}.{name}"

                models = self.generate(case, sources, package)
                context = XmlContext(models_package=package)

                for sample in samples:
                    # Every SOAP message has the same root, the file name says its class
                    clazz = None
                    if kind == "wsdl":
                        clazz = getattr(models, sample.name.split(".")[0])

                    if sample.suffix == ".json":
                        self.assert_json(sample, clazz, context)
                    else:
                        self.assert_xml(sample, clazz, context)

    def generate(self, case: Path, sources: list[Path], package: str) -> Any:
        args = ["generate", *map(str, sources), "--package", package]
        config = case.joinpath(".xsdata.xml")
        if config.exists():
            args.extend(["--config", str(config)])

        result = CliRunner().invoke(cli, args, catch_exceptions=False)
        self.assertEqual(0, result.exit_code, result.output)
        return importlib.import_module(package)

    def assert_json(self, sample: Path, clazz: Any, context: XmlContext) -> None:
        obj = JsonParser(context=context).from_path(sample, clazz)
        actual = loads(JsonSerializer(context=context).render(obj))
        expected = loads(sample.read_text(encoding="utf-8"))
        self.assertEqual(filter_none(expected), filter_none(actual))

    def assert_xml(self, sample: Path, clazz: Any, context: XmlContext) -> None:
        schema = sample.with_name("schema.xsd")
        if schema.exists():
            etree.XMLSchema(etree.parse(schema)).assertValid(etree.parse(sample))

        for handler, writer in (
            (LxmlEventHandler, LxmlEventWriter),
            (XmlEventHandler, XmlEventWriter),
        ):
            serializer = XmlSerializer(context=context, writer=writer)
            obj = XmlParser(context=context, handler=handler).from_path(sample, clazz)
            xml = serializer.render(obj)
            self.assertEqual(
                canonicalize(from_file=sample, strip_text=True, rewrite_prefixes=True),
                canonicalize(xml, strip_text=True, rewrite_prefixes=True),
            )

            namespace: dict[str, Any] = {}
            exec(PycodeSerializer(context=context).render(obj), namespace)
            self.assertEqual(xml, serializer.render(namespace["obj"]))
