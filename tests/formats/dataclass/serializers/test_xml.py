from unittest import TestCase
from xml.etree.ElementTree import QName

from tests import make
from tests.fixtures.python.books import books
from xsdata.formats.dataclass.models.generics import AnyElement
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.serializers.config import SerializerConfig
from xsdata.models.enums import QNames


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
        Country = make.model("Country", code=make.attribute(str))
        Address = make.model(
            "Address", country=make.element(Country | None, default=None, nillable=True)
        )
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
        Uid = make.model("Uid", meta={"nillable": True}, val=make.attribute(str))

        serializer = XmlSerializer(config=SerializerConfig(xml_declaration=False))
        self.assertEqual('<Uid val="1"/>', serializer.render(Uid(val="1")))

    def test_roundtrip_empty_and_nil_strings(self) -> None:
        Root = make.model(
            "Root",
            one=make.element(str | None, default=None, nillable=True),
            many=make.element(list[str | None], default_factory=list, nillable=True),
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
        Root = make.model(
            "Root", many=make.element(list[object], default_factory=list, nillable=True)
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
        Child = make.model("Child", code=make.attribute(QName), value=make.text(QName))

        Book = make.model(
            "Book",
            meta={"namespace": "urn:books"},
            child=make.element(Child, namespace=""),
        )

        book = Book(Child(QName("urn:books", "Code"), QName("urn:books", "Value")))
        xml = self.serializer.render(book, ns_map={None: "urn:books"})
        self.assertEqual(book, XmlParser().from_string(xml, Book))

    def test_prefixed_names_in_wildcard_attributes(self) -> None:
        Book = make.model(
            "Book",
            meta={"namespace": "urn:books"},
            code=make.attribute(str),
            attrs=make.attributes(dict[str, str]),
            child=make.wildcard(object),
        )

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

    def test_mixed_content_with_text_after_element_tail(self) -> None:
        Para = make.model("Para", content=make.wildcard(list[object], mixed=True))

        first = AnyElement(qname="br", tail="a")
        second = AnyElement(qname="i", tail="c")
        xml = XmlSerializer().render(Para(["x", first, "b", second, "d"]))
        expected = '<?xml version="1.0" encoding="UTF-8"?>\n<Para>x<br/>ab<i/>cd</Para>'
        self.assertEqual(expected, xml)
