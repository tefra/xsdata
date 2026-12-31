import io
import os
import pickle
import tempfile
from pathlib import Path
from unittest import mock

from toposort import CircularDependencyError

from tests import fixtures_dir
from xsdata import __version__
from xsdata.codegen.container import ClassContainer
from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.mappers import (
    DefinitionsMapper,
    DictMapper,
    DtdMapper,
    ElementMapper,
    SchemaMapper,
)
from xsdata.codegen.parsers import DefinitionsParser, DtdParser
from xsdata.codegen.transformer import ResourceTransformer
from xsdata.codegen.utils import ClassUtils
from xsdata.codegen.writer import CodeWriter
from xsdata.formats.dataclass.models.generics import AnyElement
from xsdata.formats.dataclass.parsers import TreeParser
from xsdata.models.config import GeneratorConfig
from xsdata.models.enums import FormType
from xsdata.models.wsdl import Binding, Definitions, Types
from xsdata.models.xsd import (
    All,
    Element,
    Group,
    Import,
    Include,
    Override,
    Schema,
)
from xsdata.utils.testing import ClassFactory, DtdFactory, FactoryTestCase


class ResourceTransformerTests(FactoryTestCase):
    def setUp(self) -> None:
        config = GeneratorConfig()
        self.transformer = ResourceTransformer(config=config)
        super().setUp()

    @mock.patch.object(ResourceTransformer, "process_classes")
    @mock.patch.object(ResourceTransformer, "process_sources")
    @mock.patch.object(ResourceTransformer, "get_cache_file")
    def test_process_from_cache(
        self, mock_get_cache_file, mock_process_sources, mock_process_classes
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = Path(tmpdir).joinpath("foo.cache")
            classes = ClassFactory.list(2)
            processed = {"https://xsdata/a.xsd": "changed"}
            cache.write_bytes(pickle.dumps((classes, processed)))

            mock_get_cache_file.return_value = cache
            uris = ["a.xml", "b.xml"]

            self.transformer.process(uris, cache=True)

            self.assertEqual(classes, self.transformer.classes)
            self.assertEqual(0, mock_process_sources.call_count)
            mock_process_classes.assert_called_once_with()

    @mock.patch.object(ResourceTransformer, "process_classes")
    @mock.patch.object(ResourceTransformer, "process_sources")
    @mock.patch.object(ResourceTransformer, "get_cache_file")
    def test_process_with_cache(
        self, mock_get_cache_file, mock_process_sources, mock_process_classes
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = Path(tmpdir).joinpath("foo.cache")
            classes = ClassFactory.list(2)
            self.transformer.classes = classes
            mock_get_cache_file.return_value = cache
            uris = ["a.xml", "b.xml"]

            self.transformer.process(uris, cache=True)
            self.assertEqual(1, mock_process_sources.call_count)

            self.assertEqual((classes, {}), pickle.loads(cache.read_bytes()))
            mock_process_classes.assert_called_once_with()

    @mock.patch.object(CodeWriter, "write")
    @mock.patch.object(ResourceTransformer, "get_cache_file")
    def test_process_with_cache_keeps_references(
        self, mock_get_cache_file, mock_write
    ) -> None:
        uris = [fixtures_dir.joinpath("wsdl/hello/schema.wsdl").as_uri()]
        with tempfile.TemporaryDirectory() as tmpdir:
            mock_get_cache_file.return_value = Path(tmpdir).joinpath("foo.cache")
            for _ in range(2):
                transformer = ResourceTransformer(config=GeneratorConfig())
                transformer.process(uris, cache=True)

        first, second = mock_write.call_args_list
        self.assertEqual(first, second)

    @mock.patch.object(ResourceTransformer, "process_classes")
    @mock.patch.object(ResourceTransformer, "get_cache_file")
    def test_process_with_cache_and_changed_sources(
        self, mock_get_cache_file, _
    ) -> None:
        xsd = '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">{}</xs:schema>'
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        main = root.joinpath("main.xsd")
        main.write_text(xsd.format('<xs:include schemaLocation="part.xsd"/>'))
        mock_get_cache_file.return_value = root.joinpath("foo.cache")

        def process() -> list[str]:
            transformer = ResourceTransformer(config=GeneratorConfig())
            transformer.process([main.as_uri()], cache=True)
            return [obj.name for obj in transformer.classes]

        self.assertEqual([], process())
        for name in ("a", "b"):
            element = f'<xs:element name="{name}" type="xs:string"/>'
            root.joinpath("part.xsd").write_text(xsd.format(element))
            self.assertEqual([name], process())

        with mock.patch.object(ResourceTransformer, "process_sources") as mock_sources:
            self.assertEqual(["b"], process())
            mock_sources.assert_not_called()

        root.joinpath("part.xsd").unlink()
        self.assertEqual([], process())

    @mock.patch.object(ResourceTransformer, "process_classes")
    def test_process_with_circular_dependencies_error(
        self, mock_process_classes
    ) -> None:
        mock_process_classes.side_effect = CircularDependencyError({})
        with self.assertRaises(CodegenError):
            self.transformer.process([])

    @mock.patch("xsdata.codegen.transformer.logger.warning")
    @mock.patch.object(ResourceTransformer, "process_classes")
    def test_process_with_module_not_found_error(
        self, mock_process_classes, mock_warning
    ) -> None:
        mock_process_classes.side_effect = ModuleNotFoundError({})
        self.transformer.process([])
        mock_warning.assert_called_once_with(
            "Module not found on imports validation, please report it."
        )

    @mock.patch.object(ResourceTransformer, "convert_schema")
    @mock.patch.object(ResourceTransformer, "convert_definitions")
    @mock.patch.object(ResourceTransformer, "parse_definitions")
    def test_process_definitions(
        self,
        mock_parse_definitions,
        mock_convert_definitions,
        mock_convert_schema,
    ) -> None:
        uris = [
            "http://xsdata/services.wsdl",
            "http://xsdata/abstractServices.wsdl",
            "http://xsdata/notfound.wsdl",
        ]
        fist_def = Definitions(types=Types(schemas=[Schema(), Schema()]))
        second_def = Definitions(bindings=[Binding()])
        mock_parse_definitions.side_effect = [fist_def, second_def, None]
        self.transformer.process_definitions(uris)

        mock_convert_schema.assert_has_calls([mock.call(x) for x in fist_def.schemas])
        mock_parse_definitions.assert_has_calls(
            [mock.call(uris[0], namespace=None), mock.call(uris[1], namespace=None)]
        )
        mock_convert_definitions.assert_called_once_with(fist_def)

    def test_process_schemas_compiles_chameleons_per_namespace(self) -> None:
        tmpdir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        xs = 'xmlns:xs="http://www.w3.org/2001/XMLSchema"'
        tmpdir.joinpath("common.xsd").write_text(
            f'<xs:schema {xs}><xs:simpleType name="CS">'
            '<xs:restriction base="xs:token"/></xs:simpleType></xs:schema>'
        )
        for name in ("a", "b"):
            tmpdir.joinpath(f"{name}.xsd").write_text(
                f'<xs:schema {xs} targetNamespace="urn:{name}">'
                '<xs:include schemaLocation="common.xsd"/></xs:schema>'
            )
        uris = [tmpdir.joinpath(x).as_uri() for x in ("a.xsd", "b.xsd", "common.xsd")]

        self.transformer.process_schemas(sorted(uris))

        self.assertEqual(
            ["{urn:a}CS", "{urn:b}CS"],
            sorted(x.qname for x in self.transformer.classes),
        )

    @mock.patch("xsdata.codegen.transformer.opener.open")
    def test_process_schemas_loads_http_and_https_once(self, mock_open) -> None:
        xs = 'xmlns:xs="http://www.w3.org/2001/XMLSchema"'
        files = {
            "https://a.com/common.xsd": (
                f'<xs:schema {xs}><xs:include schemaLocation="https://a.com/main.xsd"/>'
                '<xs:element name="a"/></xs:schema>'
            ),
            "http://a.com/main.xsd": (
                f'<xs:schema {xs} targetNamespace="urn:a">'
                '<xs:include schemaLocation="http://a.com/common.xsd"/>'
                '<xs:include schemaLocation="http://a.com/https_only.xsd"/>'
                '<xs:include schemaLocation="https://a.com/https_only.xsd"/>'
                '<xs:element name="b"/></xs:schema>'
            ),
            "https://a.com/https_only.xsd": (
                f'<xs:schema {xs}><xs:element name="c"/></xs:schema>'
            ),
        }

        def open_uri(uri: str) -> io.BytesIO:
            if uri not in files:
                raise OSError
            return io.BytesIO(files[uri].encode())

        mock_open.side_effect = open_uri

        self.transformer.process_schemas(list(files)[:2])

        self.assertEqual(
            [*list(files)[:2], "http://a.com/https_only.xsd", list(files)[2]],
            [args.args[0] for args in mock_open.call_args_list],
        )
        self.assertEqual(
            ["{urn:a}a", "{urn:a}c", "{urn:a}b"],
            [obj.qname for obj in self.transformer.classes],
        )

    def test_process_schemas_import_without_namespace(self) -> None:
        tmpdir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        xs = 'xmlns:xs="http://www.w3.org/2001/XMLSchema"'
        shared = tmpdir / "shared.xsd"
        shared.write_text(
            f'<xs:schema {xs}><xs:complexType name="Record"/>'
            '<xs:element name="item" type="Record"/></xs:schema>'
        )
        main = tmpdir / "main.xsd"
        main.write_text(
            f'<xs:schema {xs} targetNamespace="urn:main" xmlns="urn:main">'
            '<xs:import schemaLocation="shared.xsd"/>'
            '<xs:complexType name="Record"/>'
            '<xs:element name="item" type="Record"/>'
            '<xs:element name="root"><xs:complexType><xs:sequence>'
            '<xs:element xmlns="" ref="item"/><xs:element ref="item"/>'
            "</xs:sequence></xs:complexType></xs:element></xs:schema>"
        )

        self.transformer.process_schemas([shared.as_uri(), main.as_uri()])

        classes = {obj.qname: obj for obj in self.transformer.classes}
        self.assertEqual(5, len(self.transformer.classes))
        self.assertEqual("", classes["Record"].namespace)
        self.assertEqual("", classes["item"].namespace)
        self.assertEqual("Record", classes["item"].extensions[0].type.qname)
        self.assertEqual(
            [("item", ""), ("{urn:main}item", "urn:main")],
            [(a.types[0].qname, a.namespace) for a in classes["{urn:main}root"].attrs],
        )

    @mock.patch.object(ClassUtils, "reduce_classes")
    @mock.patch.object(ElementMapper, "map")
    @mock.patch.object(TreeParser, "from_bytes")
    @mock.patch.object(ResourceTransformer, "load_resource")
    def test_process_xml_documents(
        self, mock_load_resource, mock_from_bytes, mock_map, mock_reduce_classes
    ) -> None:
        uris = ["foo/a.xml", "foo/b.xml", "foo/c.xml"]
        resources = [b"a", None, b"c"]
        elements = [AnyElement(), AnyElement()]

        classes_a = ClassFactory.list(2)
        classes_c = ClassFactory.list(3)

        mock_load_resource.side_effect = resources
        mock_from_bytes.side_effect = elements
        mock_map.side_effect = [classes_a, classes_c]
        mock_reduce_classes.return_value = classes_a + classes_c

        self.transformer.process_xml_documents(uris)

        self.assertEqual(5, len(self.transformer.classes))

        mock_from_bytes.assert_has_calls(
            [mock.call(resources[0]), mock.call(resources[2])]
        )
        mock_map.assert_has_calls([mock.call(x, "foo") for x in elements])
        mock_reduce_classes.assert_called_once_with(classes_a + classes_c)

    @mock.patch("xsdata.codegen.transformer.logger.warning")
    @mock.patch.object(ClassUtils, "reduce_classes")
    @mock.patch.object(DictMapper, "map")
    @mock.patch.object(ResourceTransformer, "load_resource")
    def test_process_json_documents(
        self, mock_load_resource, mock_map, mock_reduce_classes, mock_warning
    ) -> None:
        uris = ["foo/a.json", "foo/b.json", "foo/c.json", "bar.json"]
        resources = [b'{"foo": 1}', None, b'[{"foo": true}]', b"notjson"]

        classes_a = ClassFactory.list(2)
        classes_c = ClassFactory.list(3)

        mock_load_resource.side_effect = resources
        mock_map.side_effect = [classes_a, classes_c]
        mock_reduce_classes.return_value = classes_a + classes_c

        self.transformer.config.output.package = "some.books"
        self.transformer.process_json_documents(uris)

        self.assertEqual(5, len(self.transformer.classes))

        mock_map.assert_has_calls(
            [
                mock.call({"foo": 1}, "books", "foo"),
                mock.call({"foo": True}, "books", "foo"),
            ]
        )
        mock_reduce_classes.assert_called_once_with(classes_a + classes_c)
        mock_warning.assert_called_once_with(
            "JSON load failed for file: %s", uris[3], exc_info=mock.ANY
        )

    @mock.patch.object(DtdMapper, "map")
    @mock.patch.object(DtdParser, "parse")
    @mock.patch.object(ResourceTransformer, "load_resource")
    def test_process_dtds(self, mock_load_resource, mock_parse, mock_map) -> None:
        uris = ["foo/a.dtd", "foo/b.dtd", "foo/c.dtd"]
        resources = [b"a", None, b"c"]
        dtds = DtdFactory.list(2)

        classes_a = ClassFactory.list(2)
        classes_c = ClassFactory.list(3)

        mock_load_resource.side_effect = resources
        mock_parse.side_effect = dtds
        mock_map.side_effect = [classes_a, classes_c]

        self.transformer.process_dtds(uris)

        self.assertEqual(5, len(self.transformer.classes))

        mock_parse.assert_has_calls(
            [
                mock.call(resources[0], location=uris[0]),
                mock.call(resources[2], location=uris[2]),
            ]
        )
        mock_map.assert_has_calls(
            [
                mock.call(dtds[0]),
                mock.call(dtds[1]),
            ]
        )

    @mock.patch("xsdata.codegen.transformer.logger.info")
    @mock.patch.object(CodeWriter, "write")
    @mock.patch.object(ResourceTransformer, "analyze_classes")
    def test_process_classes(
        self,
        mock_analyze_classes,
        mock_writer_write,
        mock_logger_into,
    ) -> None:
        schema_classes = ClassFactory.list(3)
        analyzer_classes = ClassFactory.list(2)
        mock_analyze_classes.return_value = analyzer_classes

        self.transformer.classes = schema_classes
        self.transformer.process_classes()

        mock_analyze_classes.assert_called_once_with(schema_classes)
        mock_writer_write.assert_called_once_with(analyzer_classes)
        mock_logger_into.assert_has_calls(
            [
                mock.call("Analyzer input: %d main and %d inner classes", 3, 0),
                mock.call("Analyzer output: %d main and %d inner classes", 2, 0),
            ]
        )

    @mock.patch.object(ResourceTransformer, "convert_schema")
    @mock.patch.object(ResourceTransformer, "parse_schema")
    def test_process_schema_ignores_empty_schema(
        self,
        mock_parse_schema,
        mock_convert_schema,
    ) -> None:
        mock_parse_schema.return_value = None
        uri = "http://xsdata/services.xsd"
        namespace = "fooNS"

        self.transformer.process_schema(uri, namespace)
        self.assertEqual(0, mock_convert_schema.call_count)

    @mock.patch.object(ResourceTransformer, "generate_classes")
    @mock.patch.object(ResourceTransformer, "process_schema")
    def test_convert_schema(self, mock_process_schema, mock_generate_classes) -> None:
        schema = Schema(target_namespace="thug", location="main")
        schema.includes.append(Include(location="foo"))
        schema.overrides.append(Override())
        schema.imports.append(Import(location="bar", namespace="urn:other"))
        schema.imports.append(Import(location="fails"))

        mock_generate_classes.return_value = ClassFactory.list(2)

        self.transformer.convert_schema(schema)

        self.assertEqual(2, len(self.transformer.classes))
        mock_process_schema.assert_has_calls(
            [
                mock.call("bar", "urn:other"),
                mock.call("fails", ""),
                mock.call("foo", "thug"),
            ]
        )

    def test_apply_overridden_defaults(self) -> None:
        root = '<schema xmlns="http://www.w3.org/2001/XMLSchema" elementFormDefault='
        self.transformer.sources = {
            "http://a": f"""{root}"qualified">
                <redefine schemaLocation="http://b"><group name="first"/></redefine>
            </schema>""".encode(),
            "http://b": f"""{root}"unqualified">
                <override schemaLocation="http://c"/>
                <group name="first"/>
            </schema>""".encode(),
            "http://c": f"""{root}"unqualified">
                <include schemaLocation="https://a"/>
                <include schemaLocation="http://missing"/>
                <group name="last"/>
                <complexType name="new"/>
            </schema>""".encode(),
        }
        groups = [
            Group(name=name, all=All(elements=[Element()]))
            for name in ("first", "last", "new")
        ]
        override = Override(location="https://a", groups=groups)
        schema = Schema(element_form_default=FormType.QUALIFIED)

        self.transformer.apply_overridden_defaults(override, schema)

        self.assertEqual(
            [FormType.QUALIFIED, FormType.UNQUALIFIED, FormType.QUALIFIED],
            [group.all.elements[0].form for group in groups],
        )

    @mock.patch.object(DefinitionsMapper, "map")
    def test_convert_definitions(self, mock_definitions_map) -> None:
        classes = ClassFactory.list(2)
        mock_definitions_map.return_value = classes
        definitions = Definitions(location="foo")

        self.transformer.convert_definitions(definitions)
        self.assertEqual(classes, self.transformer.classes)

    @mock.patch("xsdata.codegen.transformer.logger.info")
    @mock.patch.object(ResourceTransformer, "count_classes")
    @mock.patch.object(SchemaMapper, "map")
    def test_generate_classes(
        self, mock_mapper_map, mock_count_classes, mock_logger_info
    ) -> None:
        schema = Schema(location="edo.xsd")
        classes = ClassFactory.list(2)

        mock_mapper_map.return_value = classes
        mock_count_classes.return_value = 2, 4
        self.transformer.generate_classes(schema)

        mock_mapper_map.assert_called_once_with(schema)
        mock_logger_info.assert_has_calls(
            [
                mock.call("Compiling schema %s", schema.location),
                mock.call("Builder: %d main and %d inner classes", 2, 4),
            ]
        )

    def test_parse_schema(self) -> None:
        uri = (
            Path(__file__).parent.joinpath("../fixtures/xsd/books/schema.xsd").as_uri()
        )
        schema = self.transformer.parse_schema(uri, "foo.bar")
        self.assertIsInstance(schema, Schema)
        self.assertEqual(2, len(schema.complex_types))
        self.assertIsNone(self.transformer.parse_schema(uri, "foo.bar"))  # Once
        self.assertIsNone(self.transformer.parse_schema(uri, None))  # Same namespace

    @mock.patch.object(ResourceTransformer, "process_schema")
    @mock.patch.object(Definitions, "merge")
    @mock.patch.object(DefinitionsParser, "from_bytes")
    @mock.patch.object(ResourceTransformer, "load_resource")
    def test_parse_definitions(
        self,
        mock_load_resource,
        mock_definitions_parser,
        mock_definitions_merge,
        mock_process_schema,
    ) -> None:
        def_one = Definitions(
            imports=[
                Import(),
                Import(location="file://sub.wsdl"),
                Import(location="file://sub.wsdl"),
                Import(location="file://types.xsd"),
            ]
        )
        def_two = Definitions()

        mock_load_resource.side_effect = ["a", "b", None]
        mock_definitions_parser.side_effect = [def_one, def_two]
        actual = self.transformer.parse_definitions("main.wsdl", "fooNS")

        self.assertEqual(def_one, actual)
        mock_definitions_merge.assert_called_once_with(def_two)
        mock_process_schema.assert_called_once_with("file://types.xsd")

    @mock.patch("xsdata.codegen.opener.open")
    def test_parse_definitions_with_circular_imports(self, mock_open) -> None:
        template = (
            '<definitions xmlns="http://schemas.xmlsoap.org/wsdl/">'
            '<import location="{}"/><message name="{}"/></definitions>'
        )
        files = {
            "http://a.com/?wsdl=one": template.format("?wsdl=two", "one"),
            "http://a.com/?wsdl=two": template.format("?wsdl=one", "two"),
        }
        mock_open.side_effect = lambda uri: io.BytesIO(files[uri].encode())

        actual = self.transformer.parse_definitions("http://a.com/?wsdl=one", None)

        self.assertEqual(["one", "two"], [msg.name for msg in actual.messages])

    @mock.patch("xsdata.codegen.transformer.logger.debug")
    def test_load_resource(self, mock_debug) -> None:
        path = Path(__file__).as_uri()

        result = self.transformer.load_resource(path)

        self.assertIn(path, self.transformer.processed)
        self.assertTrue(len(result) > 0)

        result = self.transformer.load_resource(path)
        self.assertIsNone(result)
        mock_debug.assert_called_once_with("Skipping already processed: %s", path)

    def test_classify_resource(self) -> None:
        self.assertEqual(0, self.transformer.classify_resource("file://notexists"))
        self.assertEqual(1, self.transformer.classify_resource("a.xsd"))
        self.assertEqual(2, self.transformer.classify_resource("a.wsdl"))
        self.assertEqual(2, self.transformer.classify_resource("a?wsdl"))
        self.assertEqual(3, self.transformer.classify_resource("a.dtd"))
        self.assertEqual(4, self.transformer.classify_resource("a.xml"))
        self.assertEqual(5, self.transformer.classify_resource("a.json"))

    def test_classify_resource_from_content(self) -> None:
        xsd = '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"/>'
        wsdl = '<definitions xmlns="http://schemas.xmlsoap.org/wsdl/"/>'
        bpmn = "http://www.omg.org/spec/BPMN/20100524/MODEL"
        dtd = "<!ELEMENT a (#PCDATA)>"
        cases = {
            f"{xsd}<!-- </a> -->": 1,
            f'<?xml version="1.0" encoding="gb2312"?>{xsd}': 1,
            wsdl: 2,
            dtd: 3,
            f'<definitions xmlns="{bpmn}"></definitions>': 4,
            '<schema xmlns="http://purl.oclc.org/dsdl/schematron"></schema>': 4,
            f"<!DOCTYPE a [{dtd}]><a/>": 4,
            "</foobar>  \n": 4,
            '\n{"a": 1}  \n': 5,
            '[{"a": 1}]': 5,
            "aaa\n": 0,
        }
        path = Path(self.enterContext(tempfile.TemporaryDirectory()), "file")
        contents = [(text.encode(), expected) for text, expected in cases.items()]
        contents.append(("<a>é</a>".encode("latin-1"), 4))
        contents.append((xsd.encode("utf-16"), 1))

        for content, expected in contents:
            with self.subTest(content=content):
                path.write_bytes(content)
                self.transformer.preloaded.clear()
                actual = self.transformer.classify_resource(path.as_uri())
                self.assertEqual(expected, actual)

    @mock.patch("xsdata.codegen.transformer.logger.warning")
    def test_load_resource_missing(self, mock_warning) -> None:
        uri = Path.cwd().joinpath("foo/bar.xsd").as_uri()
        result = self.transformer.process([uri])
        self.assertIsNone(result)

        mock_warning.assert_called_once_with("Resource not found %s", uri)

    def test_count_classes(self) -> None:
        classes = ClassFactory.list(
            2, inner=ClassFactory.list(2, inner=ClassFactory.list(3))
        )

        self.assertEqual((2, 16), self.transformer.count_classes(classes))

    @mock.patch.object(ClassContainer, "process")
    def test_analyze_classes(self, mock_process) -> None:
        classes = ClassFactory.list(2)

        result = self.transformer.analyze_classes(classes)
        self.assertEqual(2, len(result))
        mock_process.assert_called_once()

    def test_get_cache_file(self) -> None:
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(Path, "home", return_value=home))

        uris = ["a.xml", "b.json"]
        self.transformer.config.output.package = "foo"
        actual = self.transformer.get_cache_file(uris)
        cache_dir = home.joinpath(".cache", "xsdata")
        expected = cache_dir.joinpath(
            f"{__version__}.17ff687884d0bdf094e524e44f352ad0.cache"
        )

        self.assertEqual(expected, actual)
        if os.name == "posix":
            self.assertEqual(0o700, cache_dir.stat().st_mode & 0o777)
