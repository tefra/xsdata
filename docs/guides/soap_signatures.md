---
title: Sign SOAP messages in Python with WS-Security
description:
  Sign the body of a SOAP request with an X.509 certificate in Python, with xsdata for
  the typed messages and signxml for the WS-Security signature.
---

# Sign SOAP messages

Some services want the body of each message signed with your certificate, as described
in WS-Security. xsdata creates the message, and
[signxml](https://github.com/XML-Security/signxml) signs it before it's sent.

```console
$ pip install "xsdata[cli,lxml,soap]" signxml
```

The `calculator` package is generated from a WSDL, see
[WSDL Modeling](../codegen/wsdl_modeling.md).

```python
from pathlib import Path

from lxml import etree
from signxml import CanonicalizationMethod, SignatureConstructionMethod, XMLSigner
from xsdata.formats.dataclass.client import Client, T

OASIS = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss"
WSU = f"{OASIS}-wssecurity-utility-1.0.xsd"
X509 = f"{OASIS}-x509-token-profile-1.0#X509v3"
SECURITY = f"""
<wsse:Security xmlns:wsse="{OASIS}-wssecurity-secext-1.0.xsd" xmlns:wsu="{WSU}">
  <wsse:BinarySecurityToken wsu:Id="cert" ValueType="{X509}"
    EncodingType="{OASIS}-soap-message-security-1.0#Base64Binary">%s</wsse:BinarySecurityToken>
  <ds:KeyInfo xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
    <wsse:SecurityTokenReference>
      <wsse:Reference URI="#cert" ValueType="{X509}"/>
    </wsse:SecurityTokenReference>
  </ds:KeyInfo>
</wsse:Security>"""


def sign(xml, key, cert):
    envelope = etree.fromstring(xml)
    body = envelope.find("{*}Body")
    body.set(f"{{{WSU}}}Id", "body")
    header = envelope.find("{*}Header")
    if header is None:
        header = etree.Element(body.tag.replace("Body", "Header"))
        envelope.insert(0, header)

    lines = [line for line in cert.splitlines() if "-----" not in line]
    security = etree.fromstring(SECURITY % "".join(lines))
    header.append(security)
    signer = XMLSigner(
        method=SignatureConstructionMethod.detached,
        c14n_algorithm=CanonicalizationMethod.EXCLUSIVE_XML_CANONICALIZATION_1_0,
    )
    signature = signer.sign(
        envelope,
        key=key,
        reference_uri="#body",
        key_info=security[1],
    )
    security.append(signature)
    return etree.tostring(envelope)


class SignedClient(Client[T]):
    key = Path("key.pem").read_text()
    cert = Path("cert.pem").read_text()

    def prepare_payload(self, obj):
        payload = super().prepare_payload(obj)
        data = payload if isinstance(payload, bytes) else payload.encode()
        return sign(data, self.key, self.cert)
```

Use it like any other client:

```python
from calculator import CalculatorSoapAdd

client = SignedClient.from_service(CalculatorSoapAdd)
```

- Only the body is signed. If the service also wants a signed timestamp, add it to the
  header, and its id to `reference_uri`.
- The signature of the response isn't checked.
