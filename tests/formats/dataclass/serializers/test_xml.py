from dataclasses import dataclass, field
from unittest import TestCase
from xml.etree.ElementTree import QName

from tests.fixtures.books.fixtures import books
from xsdata.formats.dataclass.models.generics import AnyElement
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.serializers.config import SerializerConfig
from xsdata.models.enums import QNames


@dataclass
class Country:
    code: str = field(metadata={"type": "Attribute"})


@dataclass
class Address:
    country: Country | None = field(
        default=None, metadata={"type": "Element", "nillable": True}
    )


class XmlSerializerTests(TestCase):
    def setUp(self) -> None:
        config = SerializerConfig(indent="  ")
        self.serializer = XmlSerializer(config=config)
        super().setUp()

    def test_render(self) -> None:
        result = self.serializer.render(books, ns_map={None: "urn:books"})
        expected = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<books xmlns="urn:books">\n'
            '  <book xmlns="" id="bk001" lang="en">\n'
            "    <author>Hightower, Kim</author>\n"
            "    <title>The First Book</title>\n"
            "    <genre>Fiction</genre>\n"
            "    <price>44.95</price>\n"
            "    <pub_date>2000-10-01</pub_date>\n"
            "    <review>An amazing story of nothing.</review>\n"
            "  </book>\n"
            '  <book xmlns="" id="bk002" lang="en">\n'
            "    <author>Nagata, Suanne</author>\n"
            "    <title>Becoming Somebody</title>\n"
            "    <genre>Biography</genre>\n"
            "    <price>33.95</price>\n"
            "    <pub_date>2001-01-10</pub_date>\n"
            "    <review>A masterpiece of the fine art of gossiping.</review>\n"
            "  </book>\n"
            "</books>\n"
        )

        self.assertEqual(expected, result)

    def test_render_nillable_field_with_attributes_only_type(self) -> None:
        serializer = XmlSerializer(config=SerializerConfig(xml_declaration=False))
        present = serializer.render(Address(country=Country(code="DE")))
        absent = serializer.render(Address())

        self.assertEqual('<Address><country code="DE"/></Address>', present)
        self.assertEqual("<Address/>", absent)
        parser = XmlParser()
        self.assertEqual(
            Country(code="DE"), parser.from_string(present, Address).country
        )
        self.assertIsNone(parser.from_string(absent, Address).country)

    def test_render_nillable_attributes_only_type(self) -> None:
        @dataclass
        class Uid:
            class Meta:
                nillable = True

            val: str = field(metadata={"type": "Attribute"})

        serializer = XmlSerializer(config=SerializerConfig(xml_declaration=False))
        self.assertEqual('<Uid val="1"/>', serializer.render(Uid(val="1")))

    def test_roundtrip_empty_and_nil_strings(self) -> None:
        @dataclass
        class Root:
            one: str | None = field(
                default=None, metadata={"type": "Element", "nillable": True}
            )
            many: list[str | None] = field(
                default_factory=list, metadata={"type": "Element", "nillable": True}
            )

        serializer = XmlSerializer(config=SerializerConfig(xml_declaration=False))
        root = Root(one="", many=["", None, "a"])
        xml = serializer.render(root)

        self.assertEqual(
            "<Root><one/><many/>"
            '<many xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
            'xsi:nil="true"/><many>a</many></Root>',
            xml,
        )
        self.assertEqual(root, XmlParser().from_string(xml, Root))

    def test_roundtrip_empty_and_nil_untyped_elements(self) -> None:
        @dataclass
        class Root:
            many: list[object] = field(
                default_factory=list, metadata={"type": "Element", "nillable": True}
            )

        xml = (
            '<Root xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
            'xmlns:xs="http://www.w3.org/2001/XMLSchema">'
            '<many/><many xsi:type="xs:string"/>'
            '<many xsi:nil="true"/><many xsi:type="xs:string" xsi:nil="true"/></Root>'
        )
        root = XmlParser().from_string(xml, Root)
        self.assertEqual(["", ""], root.many[:2])
        self.assertIsNone(root.many[3])

        serializer = XmlSerializer(config=SerializerConfig(xml_declaration=False))
        nil = (
            '<many xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
            'xsi:nil="true"/>'
        )
        self.assertEqual(
            f"<Root><many/><many/>{nil}{nil}</Root>", serializer.render(root)
        )

    def test_qname_values_on_unqualified_child(self) -> None:
        @dataclass
        class Child:
            code: QName = field(metadata={"type": "Attribute"})
            value: QName = field(metadata={"type": "Text"})

        @dataclass
        class Book:
            class Meta:
                namespace = "urn:books"

            child: Child = field(metadata={"type": "Element", "namespace": ""})

        book = Book(Child(QName("urn:books", "Code"), QName("urn:books", "Value")))
        xml = self.serializer.render(book, ns_map={None: "urn:books"})
        self.assertEqual(book, XmlParser().from_string(xml, Book))

    def test_prefixed_names_in_wildcard_attributes(self) -> None:
        @dataclass
        class Book:
            class Meta:
                namespace = "urn:books"

            code: str = field(metadata={"type": "Attribute"})
            attrs: dict[str, str] = field(metadata={"type": "Attributes"})
            child: object = field(metadata={"type": "Wildcard"})

        name = "{urn:books}Code"
        child = AnyElement(
            qname="{urn:books}child",
            text="",
            attributes={"a": name, QNames.XSI_TYPE: name},
        )
        book = Book(code=name, attrs={"a": name, "b": name}, child=child)
        xml = self.serializer.render(book, ns_map={None: "urn:books"})
        expected = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Book xmlns="urn:books" xmlns:ns1="urn:books"'
            ' code="{urn:books}Code" a="ns1:Code" b="ns1:Code">\n'
            '  <child xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'
            ' a="ns1:Code" xsi:type="Code"/>\n'
            "</Book>\n"
        )
        self.assertEqual(expected, xml)
        self.assertEqual(book, XmlParser().from_string(xml, Book))

    def test_mixed_content_text_after_any_element_with_tail(self) -> None:
        @dataclass
        class Para:
            content: list[object] = field(
                default_factory=list,
                metadata={"type": "Wildcard", "namespace": "##any", "mixed": True},
            )

        para = Para(content=[AnyElement(qname="br", text="", tail="a"), "b"])
        xml = XmlSerializer().render(para)
        expected = '<?xml version="1.0" encoding="UTF-8"?>\n<Para><br/>ab</Para>'
        self.assertEqual(expected, xml)
