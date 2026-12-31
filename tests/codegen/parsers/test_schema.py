import sys
from pathlib import Path
from unittest import TestCase, mock

from xsdata.codegen.parsers.schema import SchemaParser
from xsdata.models.enums import FormType, Mode, Namespace
from xsdata.models.xsd import (
    All,
    Any,
    AnyAttribute,
    Attribute,
    AttributeGroup,
    ComplexContent,
    ComplexType,
    DefaultOpenContent,
    Element,
    Extension,
    Group,
    Import,
    Include,
    OpenContent,
    Override,
    Redefine,
    Restriction,
    Schema,
    Sequence,
    SimpleContent,
)


class SchemaParserTests(TestCase):
    def setUp(self) -> None:
        self.parser = SchemaParser()
        super().setUp()

    def test_complete(self) -> None:
        xsd = """<?xml version="1.0" encoding="utf-8"?>
        <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
            <xs:simpleType name="CountryType">
                <xs:annotation>
                  <xs:documentation>
                    <keyword>country</keyword>
                  </xs:documentation>
                </xs:annotation>
              </xs:simpleType>
            </xs:schema>"""

        schema = self.parser.from_string(xsd, Schema)
        expected_namespaces = {
            "xlink": "http://www.w3.org/1999/xlink",
            "xml": "http://www.w3.org/XML/1998/namespace",
            "xs": "http://www.w3.org/2001/XMLSchema",
            "xsi": "http://www.w3.org/2001/XMLSchema-instance",
        }

        self.assertIsInstance(schema, Schema)

        self.assertEqual(expected_namespaces, schema.simple_types[0].ns_map)
        self.assertEqual(2, schema.simple_types[0].index)
        self.assertEqual(3, schema.simple_types[0].annotations[0].index)
        self.assertEqual(
            4, schema.simple_types[0].annotations[0].documentations[0].index
        )

    def test_parse_recovers_from_small_mistakes(self) -> None:
        xsd = """
        <?xml version="1.0"?>
        <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
          <xs:element name="a"/>
        </xs:schema>"""

        schema = self.parser.from_string(xsd, Schema)
        self.assertEqual("a", schema.elements[0].name)

    def test_parse_keeps_the_defaults_of_the_schema(self) -> None:
        xsd = """
        <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
          elementFormDefault="qualified" attributeFormDefault="unqualified"
          defaultAttributes="tns:attr">
          <xs:annotation><xs:appinfo><schema/></xs:appinfo></xs:annotation>
        </xs:schema>"""

        self.parser.from_string(xsd, Schema)

        self.assertEqual("qualified", self.parser.element_form)
        self.assertEqual("unqualified", self.parser.attribute_form)
        self.assertEqual("tns:attr", self.parser.default_attributes)

    def test_set_schema_forms(self) -> None:
        override = Override(elements=[Element()], attributes=[Attribute()])
        schema = Schema(
            elements=[Element()], attributes=[Attribute()], overrides=[override]
        )

        self.parser.set_schema_forms(schema)

        for container in (schema, override):
            self.assertEqual(FormType.QUALIFIED, container.elements[0].form)
            self.assertEqual(FormType.QUALIFIED, container.attributes[0].form)

    def test_set_schema_namespaces(self) -> None:
        schema = Schema()

        self.parser.set_schema_namespaces(schema)
        self.assertIsNone(schema.target_namespace)

        self.parser.target_namespace = "bar"
        self.parser.set_schema_namespaces(schema)
        self.assertEqual("bar", schema.target_namespace)

        schema.target_namespace = "foo"
        self.parser.set_schema_namespaces(schema)
        self.assertEqual("foo", schema.target_namespace)

    def test_set_namespace_map(self) -> None:
        schema = Schema()
        ns_map = {}

        self.parser.set_namespace_map(schema, ns_map)

        expected = {
            "xlink": "http://www.w3.org/1999/xlink",
            "xml": "http://www.w3.org/XML/1998/namespace",
            "xs": "http://www.w3.org/2001/XMLSchema",
            "xsi": "http://www.w3.org/2001/XMLSchema-instance",
        }
        self.assertEqual(expected, schema.ns_map)

        self.parser.set_namespace_map(schema, None)
        self.assertEqual(expected, schema.ns_map)

        ns_map = {"foo": "bar", "not": "http://www.w3.org/2001/XMLSchema"}
        schema = Schema()
        expected = {
            "foo": "bar",
            "xlink": "http://www.w3.org/1999/xlink",
            "xml": "http://www.w3.org/XML/1998/namespace",
            "not": "http://www.w3.org/2001/XMLSchema",
            "xsi": "http://www.w3.org/2001/XMLSchema-instance",
        }

        self.parser.set_namespace_map(schema, ns_map)
        self.assertEqual(expected, schema.ns_map)

        foo = []
        self.parser.set_namespace_map(foo, ns_map)
        self.assertFalse(hasattr(foo, "ns_map"))

    def test_add_default_imports(self) -> None:
        schema = Schema()
        schema.imports.append(Import(namespace="foo"))

        self.parser.add_default_imports(schema)
        self.assertEqual(1, len(schema.imports))

        xsi = Namespace.XSI.uri
        schema.ns_map["foo"] = xsi
        self.parser.add_default_imports(schema)
        self.assertEqual(2, len(schema.imports))
        self.assertEqual(Import(namespace=xsi), schema.imports[0])

    @mock.patch.object(SchemaParser, "resolve_local_path")
    @mock.patch.object(SchemaParser, "resolve_path")
    def test_resolve_schemas_locations(
        self, mock_resolve_path, mock_resolve_local_path
    ) -> None:
        schema = Schema()
        self.parser.resolve_schemas_locations(schema)

        self.parser.location = Path.cwd()

        mock_resolve_path.side_effect = lambda x: Path.cwd().joinpath(x)
        mock_resolve_local_path.side_effect = lambda x, y: Path.cwd().joinpath(x)

        schema.overrides.append(Override(schema_location="o1"))
        schema.overrides.append(Override(schema_location="o2"))
        schema.redefines.append(Redefine(schema_location="r1"))
        schema.redefines.append(Redefine(schema_location="r2"))
        schema.includes.append(Include(schema_location="i1"))
        schema.includes.append(Include(schema_location="i2"))
        schema.imports.append(Import(schema_location="i3", namespace="ns_i3"))
        schema.imports.append(Import(schema_location="i4", namespace="ns_i4"))

        self.parser.resolve_schemas_locations(schema)

        mock_resolve_path.assert_has_calls(
            [
                mock.call("o1"),
                mock.call("o2"),
                mock.call("r1"),
                mock.call("r2"),
                mock.call("i1"),
                mock.call("i2"),
            ]
        )

        mock_resolve_local_path.assert_has_calls(
            [mock.call("i3", "ns_i3"), mock.call("i4", "ns_i4")]
        )

        for sub in schema.included():
            self.assertEqual(Path.cwd().joinpath(sub.location), sub.location)

    def test_resolve_path(self) -> None:
        self.assertIsNone(self.parser.resolve_path("foo"))
        iam = Path(__file__)

        self.parser.location = iam.as_uri()
        self.assertIsNone(self.parser.resolve_path(""))
        self.assertIsNone(self.parser.resolve_path(None))

        actual = self.parser.resolve_path(iam.name)
        self.assertEqual(iam.as_uri(), actual)

    def test_resolve_local_path(self) -> None:
        self.assertIsNone(self.parser.resolve_local_path("foo", "bar"))
        self.assertIsNone(self.parser.resolve_local_path("foo", None))
        self.assertIsNone(self.parser.resolve_local_path(None, None))
        self.assertIsNone(self.parser.resolve_local_path(None, "bar"))

        self.assertEqual(
            Namespace.XSI.location,
            self.parser.resolve_local_path(None, Namespace.XSI.uri),
        )

        iam = Path(__file__)
        self.parser.location = iam.as_uri()
        self.assertEqual(iam.as_uri(), self.parser.resolve_local_path(iam.name, None))
        self.assertEqual(
            "http://something",
            self.parser.resolve_local_path("http://something", Namespace.XSI.uri),
        )
        self.assertEqual(
            iam.parent.parent.joinpath("xsi.xsd").as_uri(),
            self.parser.resolve_local_path("../xsi.xsd", Namespace.XSI.uri),
        )

    def test_end_attribute(self) -> None:
        attribute = Attribute()

        self.parser.end_attribute(attribute)
        self.assertIsNone(attribute.form)

        self.parser.attribute_form = "qualified"
        self.parser.end_attribute(attribute)
        self.assertEqual(FormType.QUALIFIED, attribute.form)

        obj = Element()
        self.parser.end_attribute(obj)
        self.assertIsNone(obj.form)

    def test_end_complex_type(self) -> None:
        complex_type = ComplexType()
        not_complex_type = Element()

        self.parser.end_complex_type(not_complex_type)
        self.parser.end_complex_type(complex_type)

        self.assertEqual(0, len(complex_type.attribute_groups))
        self.assertIsNone(complex_type.open_content)

        self.parser.default_attributes = "tns:attrs"
        self.parser.end_complex_type(complex_type)

        expected = AttributeGroup(ref="tns:attrs")
        self.assertEqual([expected], complex_type.attribute_groups)
        self.assertIsNone(complex_type.open_content)

        default_open_content = DefaultOpenContent(applies_to_empty=False)
        self.parser.default_open_content = default_open_content
        self.parser.end_complex_type(complex_type)
        self.assertIsNone(complex_type.open_content)

        default_open_content.applies_to_empty = True
        complex_type.simple_content = SimpleContent()
        self.parser.end_complex_type(complex_type)
        self.assertIsNone(complex_type.open_content)

        complex_type.simple_content = None
        complex_type.complex_content = ComplexContent()
        self.parser.end_complex_type(complex_type)
        self.assertIsNone(complex_type.open_content)

        complex_type.complex_content = None
        complex_type.open_content = OpenContent()
        self.parser.end_complex_type(complex_type)
        self.assertIsNot(default_open_content, complex_type.open_content)

        complex_type.open_content = None
        default_open_content.applies_to_empty = False
        complex_type.sequence = Sequence(elements=[Element()])
        self.parser.end_complex_type(complex_type)
        self.assertIs(default_open_content, complex_type.open_content)

    def test_end_default_open_content(self) -> None:
        default_open_content = DefaultOpenContent()

        self.parser.end_default_open_content(default_open_content)
        self.assertIs(default_open_content, self.parser.default_open_content)

        default_open_content.any = Any()
        self.parser.end_default_open_content(default_open_content)
        self.assertEqual(1, default_open_content.any.index)

        default_open_content.mode = Mode.SUFFIX
        self.parser.end_default_open_content(default_open_content)
        self.assertEqual(sys.maxsize, default_open_content.any.index)

        obj = ComplexType()
        self.parser.end_default_open_content(obj)
        self.assertIsNone(obj.open_content)

    def test_end_Element(self) -> None:
        obj = Element()
        self.parser.end_element(obj)
        self.assertIsNone(obj.form)

        self.parser.element_form = "qualified"
        self.parser.end_element(obj)
        self.assertEqual(FormType.QUALIFIED, obj.form)

        obj = Attribute()
        self.parser.end_element(obj)
        self.assertIsNone(obj.form)

    def test_end_complex_content(self) -> None:
        content = ComplexContent(extension=Extension())
        self.parser.end_complex_content(content)
        self.assertIsNone(content.extension.open_content)

        schema = self.parser.from_string(
            """<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
              <xs:defaultOpenContent><xs:any/></xs:defaultOpenContent>
              <xs:simpleType name="simple">
                <xs:annotation><xs:appinfo><complexContent/></xs:appinfo></xs:annotation>
                <xs:restriction base="xs:string"/>
              </xs:simpleType>
              <xs:complexType name="text">
                <xs:simpleContent><xs:extension base="simple"/></xs:simpleContent>
              </xs:complexType>
              <xs:complexType name="extended">
                <xs:complexContent><xs:extension base="text"/></xs:complexContent>
              </xs:complexType>
              <xs:complexType name="restricted">
                <xs:complexContent><xs:restriction base="text"/></xs:complexContent>
              </xs:complexType>
              <xs:complexType name="own">
                <xs:complexContent>
                  <xs:extension base="text"><xs:openContent mode="none"/></xs:extension>
                </xs:complexContent>
              </xs:complexType>
              <xs:complexType name="with_elements">
                <xs:complexContent>
                  <xs:restriction base="text">
                    <xs:sequence><xs:element name="a"/></xs:sequence>
                  </xs:restriction>
                </xs:complexContent>
              </xs:complexType>
            </xs:schema>"""
        )
        default = schema.default_open_content
        text, extended, restricted, own, with_elements = schema.complex_types

        self.assertIsNone(schema.simple_types[0].restriction.open_content)
        self.assertIsNone(text.simple_content.extension.open_content)
        self.assertTrue(
            extended.complex_content.extension.open_content.any.needs_content
        )
        self.assertFalse(default.any.needs_content)
        self.assertIsNone(restricted.complex_content.restriction.open_content)
        self.assertEqual(Mode.NONE, own.complex_content.extension.open_content.mode)
        self.assertIs(default, with_elements.complex_content.restriction.open_content)

        default.applies_to_empty = True
        self.parser.end_complex_content(ComplexContent())
        self.parser.end_complex_content(restricted.complex_content)
        self.assertIs(default, restricted.complex_content.restriction.open_content)

    def test_apply_defaults_to_redefines_once(self) -> None:
        schema = self.parser.from_string(
            """<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
                defaultAttributes="common">
              <xs:redefine><xs:complexType name="a"/></xs:redefine>
              <xs:complexType name="b"/>
            </xs:schema>"""
        )

        for container in (schema.redefines[0], schema):
            groups = container.complex_types[0].attribute_groups
            self.assertEqual(["common"], [group.ref for group in groups])

    def test_end_open_content(self) -> None:
        open_content = OpenContent()
        open_content.any = Any()

        self.parser.end_open_content(open_content)
        self.assertEqual(0, open_content.any.index)

        open_content.mode = Mode.SUFFIX
        self.parser.end_open_content(open_content)
        self.assertEqual(sys.maxsize, open_content.any.index)

        obj = All(any=Any())
        self.parser.end_open_content(obj)
        self.assertEqual(0, obj.any.index)

    @mock.patch.object(SchemaParser, "resolve_schemas_locations")
    @mock.patch.object(SchemaParser, "add_default_imports")
    @mock.patch.object(SchemaParser, "set_schema_namespaces")
    @mock.patch.object(SchemaParser, "set_schema_forms")
    def test_end_schema(
        self,
        mock_set_schema_forms,
        mock_set_schema_namespaces,
        mock_add_default_imports,
        mock_resolve_schemas_locations,
    ) -> None:
        schema = Schema()
        schema.elements.append(Element())
        schema.elements.append(Element())
        schema.elements.append(Element())

        self.parser.end_schema(schema)

        for el in schema.elements:
            self.assertEqual(1, el.min_occurs)
            self.assertEqual(1, el.max_occurs)

        self.parser.end_schema(ComplexType())

        mock_set_schema_forms.assert_called_once_with(schema)
        mock_set_schema_namespaces.assert_called_once_with(schema)
        mock_add_default_imports.assert_called_once_with(schema)
        mock_resolve_schemas_locations.assert_called_once_with(schema)

    def test_has_elements(self) -> None:
        restriction = Restriction()
        restriction.sequence = Sequence()
        restriction.sequence.any_attribute = AnyAttribute()

        self.assertFalse(self.parser.has_elements(restriction))

        restriction.sequence.elements.append(Element())
        self.assertTrue(self.parser.has_elements(restriction))

        restriction.sequence.elements.clear()
        restriction.sequence.groups.append(Group())
        self.assertTrue(self.parser.has_elements(restriction))
