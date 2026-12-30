from unittest import TestCase

from tests import fixtures_dir
from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.parsers import DefinitionsParser
from xsdata.models.wsdl import Definitions, Import


class DefinitionsParserTests(TestCase):
    def setUp(self) -> None:
        self.parser = DefinitionsParser()
        super().setUp()

    def test_complete(self) -> None:
        path = fixtures_dir.joinpath("wsdl/calculator/schema.wsdl").resolve()
        parser = DefinitionsParser(location="here.wsdl")
        definitions = parser.from_path(path, Definitions)

        self.assertIsInstance(definitions, Definitions)
        self.assertEqual(1, len(definitions.services))
        self.assertEqual(2, len(definitions.bindings))
        self.assertEqual(1, len(definitions.port_types))
        self.assertEqual(1, len(definitions.types.schemas))
        self.assertEqual(8, len(definitions.messages))
        self.assertEqual(parser.location, definitions.bindings[0].location)
        for items in (
            definitions.services,
            definitions.bindings,
            definitions.port_types,
            definitions.messages,
        ):
            self.assertEqual(definitions.target_namespace, items[0].target_namespace)

    def test_start_with_unsupported_root(self) -> None:
        parser = DefinitionsParser(location="here.wsdl")
        with self.assertRaises(CodegenError) as cm:
            parser.from_string(
                '<description xmlns="http://www.w3.org/ns/wsdl"/>', Definitions
            )

        self.assertEqual("Unsupported WSDL document", cm.exception.message)
        self.assertEqual(
            {
                "location": "here.wsdl",
                "root": "{http://www.w3.org/ns/wsdl}description",
                "help": "Only WSDL 1.1 definitions are supported",
            },
            cm.exception.meta,
        )

    def test_end_import(self) -> None:
        parser = DefinitionsParser(location="foo/bar.wsdl")
        imp = Import(location="../hello/foo.wsdl")

        parser.end_import(imp)
        self.assertEqual("hello/foo.wsdl", imp.location)

        parser.location = None
        parser.end_import(imp)
        self.assertEqual("hello/foo.wsdl", imp.location)
