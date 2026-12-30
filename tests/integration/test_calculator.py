import os
from unittest import TestCase, mock

from tests import fixtures_dir, root
from tests.fixtures.wsdl.calculator import CalculatorSoapAdd, CalculatorSoapAddOutput
from xsdata.formats.dataclass.client import Client, Config
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.serializers.config import SerializerConfig
from xsdata.formats.dataclass.transports import DefaultTransport

os.chdir(root)


class CalculatorServiceTests(TestCase):
    @mock.patch.object(DefaultTransport, "post")
    def test_client(self, mock_most) -> None:
        url = "http://www.dneonline.com/calculator.asmx"
        request = fixtures_dir.joinpath(
            "wsdl/calculator/CalculatorSoapAddInput.xml"
        ).read_text()
        response = fixtures_dir.joinpath(
            "wsdl/calculator/CalculatorSoapAddOutput.xml"
        ).read_bytes()
        headers = {"content-type": "text/xml", "SOAPAction": "http://tempuri.org/Add"}
        mock_most.return_value = response

        config = Config.from_service(CalculatorSoapAdd)
        serializer = XmlSerializer(config=SerializerConfig(indent="  "))
        client = Client(config=config, serializer=serializer)
        result = client.send({"Body": {"Add": {"intA": 1, "intB": 3}}})

        self.assertIsInstance(result, CalculatorSoapAddOutput)

        mock_most.assert_called_once_with(url, data=request, headers=headers)
