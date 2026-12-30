from unittest import TestCase

from tests.fixtures.wsdl.calculator import Add, CalculatorSoapAddInput
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.wsse import WSSE, username_token


class WsseTests(TestCase):
    def test_username_token(self) -> None:
        request = CalculatorSoapAddInput(
            header=CalculatorSoapAddInput.Header(
                any_element=[username_token("me", "a<b")]
            ),
            body=CalculatorSoapAddInput.Body(add=Add(int_a=3, int_b=4)),
        )
        result = XmlSerializer().render(request, {"wsse": WSSE})

        self.assertIn(
            ":Header><wsse:Security><wsse:UsernameToken>"
            "<wsse:Username>me</wsse:Username>"
            '<wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/'
            'oasis-200401-wss-username-token-profile-1.0#PasswordText">a&lt;b'
            "</wsse:Password></wsse:UsernameToken></wsse:Security></",
            result,
        )
