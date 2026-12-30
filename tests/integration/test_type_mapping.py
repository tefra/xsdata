from unittest import TestCase

from tests.fixtures.python.typemapping.city import City
from tests.fixtures.python.typemapping.house import House
from tests.fixtures.python.typemapping.street import Street
from tests.fixtures.python.typemapping.villa import Estate, Villa
from xsdata.formats.dataclass.models.generics import DerivedElement
from xsdata.formats.dataclass.parsers import JsonParser, XmlParser
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.serializers import (
    JsonSerializer,
    PycodeSerializer,
    XmlSerializer,
)
from xsdata.formats.dataclass.serializers.config import SerializerConfig


class TypeMappingTests(TestCase):
    def test_type_mapping(self) -> None:
        city1 = City(name="footown")
        street1 = Street(name="foostreet")
        house1 = House(number=23)
        city1.streets.append(street1)
        street1.houses.append(house1)

        type_mapping = {"City": City, "Street": Street, "House": House}
        serializer_config = SerializerConfig(globalns=type_mapping)

        json_serializer = JsonSerializer(config=serializer_config)
        xml_serializer = XmlSerializer(config=serializer_config)
        pycode_serializer = PycodeSerializer()

        for model in (city1, street1, house1):
            json_serializer.render(model)
            xml_serializer.render(model)
            pycode_serializer.render(model)

    def test_type_mapping_with_derived_types(self) -> None:
        villa = Villa(number=23, city=City(name="footown"))
        content = "<number>23</number><city><name>footown</name></city>"
        xsi = 'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:type="Villa"'
        cases = (
            (
                Street(name="foostreet", houses=[villa]),
                f"<Street><name>foostreet</name>"
                f"<houses {xsi}>{content}</houses></Street>",
            ),
            (
                Estate(wildcard=[DerivedElement(qname="home", value=villa)]),
                f"<Estate><home {xsi}>{content}</home></Estate>",
            ),
            (
                Estate(compound=[villa]),
                f"<Estate><Villa>{content}</Villa></Estate>",
            ),
        )
        config = SerializerConfig(
            xml_declaration=False,
            globalns={"City": City, "Street": Street, "House": House},
        )

        for obj, expected in cases:
            with self.subTest(expected=expected):
                # A new context, the metadata of the previous one is cached
                serializer = XmlSerializer(config=config)
                self.assertEqual(expected, serializer.render(obj).strip())

    def test_type_mapping_with_parsers(self) -> None:
        city = City(name="footown")
        villa = Villa(number=23, city=city)
        street = Street(name="foostreet", houses=[House(number=1), villa])
        estate = Estate(home=city)
        type_mapping = {"City": City, "Street": Street, "House": House}
        serializer = XmlSerializer(config=SerializerConfig(globalns=type_mapping))

        for obj, fail_on_unexpected_root in (
            (street, True),
            (street, False),
            (estate, False),
        ):
            with self.subTest(obj=obj, fail=fail_on_unexpected_root):
                config = ParserConfig(
                    globalns=type_mapping,
                    fail_on_unexpected_root=fail_on_unexpected_root,
                )
                xml = serializer.render(obj)
                parsed = XmlParser(config=config).from_string(xml, type(obj))
                self.assertEqual(obj, parsed)

        config = ParserConfig(globalns=type_mapping)
        for obj, clazz in ((villa, Villa), (villa, None), (estate, Estate)):
            with self.subTest(obj=obj, clazz=clazz):
                data = JsonSerializer(config=serializer.config).render(obj)
                parsed = JsonParser(config=config).from_string(data, clazz)
                self.assertEqual(obj, parsed)
