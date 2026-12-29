---
title: Moving from zeep to typed SOAP clients
description:
  Call SOAP services from Python with typed requests and responses. How zeep calls,
  timeouts, faults, WS-Security and async translate to xsdata.
---

# Moving from zeep

[zeep](https://docs.python-zeep.org) reads the WSDL when your program runs and builds
the types in memory. xsdata generates python classes from the WSDL once, and you commit
them with your code.

- Editors complete the fields of requests and responses.
- Type checkers find wrong names and types before you run anything.
- Your program doesn't load the WSDL.

## The same call

With zeep:

```python
import zeep

client = zeep.Client("http://www.dneonline.com/calculator.asmx?WSDL")
client.service.Add(intA=3, intB=4)
# 7
```

With xsdata, generate the classes first:

```console
$ pip install xsdata[cli,lxml,soap]
$ xsdata generate --package calculator http://www.dneonline.com/calculator.asmx?WSDL
```

There is one class per operation, with the name of the port type first:

```python
from calculator import Add, CalculatorSoapAdd, CalculatorSoapAddInput
from xsdata.formats.dataclass.client import Client

client = Client.from_service(CalculatorSoapAdd)
request = CalculatorSoapAddInput(
    body=CalculatorSoapAddInput.Body(add=Add(int_a=3, int_b=4))
)
response = client.send(request)
response.body.add_response.add_result
# 7
```

`response` is a `CalculatorSoapAddOutput`, also for your editor. You build and get the
whole SOAP envelope, zeep hides it.

A dictionary with the names of the WSDL works too, without the type checks:

```python
client.send({"Body": {"Add": {"intA": 3, "intB": 4}}})
```

## Timeouts, authentication and proxies

Both use a `requests` session, so your session setup stays the same. The default timeout
is 30 seconds, in zeep it's 300.

```python
from requests import Session
from xsdata.formats.dataclass.transports import DefaultTransport

session = Session()
session.auth = ("user", "password")
client.transport = DefaultTransport(timeout=300, session=session)
```

To call another server, e.g. for tests, use
`Client.from_service(CalculatorSoapAdd, location="https://test.example.com")`.

## Faults

zeep raises a `Fault`. xsdata returns it in the body:

```python
response = client.send(request)
if response.body.fault:
    raise RuntimeError(response.body.fault.faultstring)
```

## SOAP headers and WS-Security

Headers that the WSDL describes are generated like the body, with typed fields. If it
describes none, the header accepts any element. This is the header zeep sends for
`wsse=UsernameToken("user", "password")`:

```python
>>> from tests.fixtures.calculator import Add, CalculatorSoapAdd, CalculatorSoapAddInput
>>> from xsdata.formats.dataclass.client import Client
>>> from xsdata.formats.dataclass.models.generics import AnyElement
...
>>> WSS = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss"
>>> WSSE = f"{WSS}-wssecurity-secext-1.0.xsd"
>>> password_type = f"{WSS}-username-token-profile-1.0#PasswordText"
...
>>> token = AnyElement(
...     qname=f"{{{WSSE}}}UsernameToken",
...     children=[
...         AnyElement(qname=f"{{{WSSE}}}Username", text="user"),
...         AnyElement(
...             qname=f"{{{WSSE}}}Password",
...             text="password",
...             attributes={"Type": password_type},
...         ),
...     ],
... )
>>> security = AnyElement(qname=f"{{{WSSE}}}Security", children=[token])
>>> request = CalculatorSoapAddInput(
...     header=CalculatorSoapAddInput.Header(any_element=[security]),
...     body=CalculatorSoapAddInput.Body(add=Add(int_a=3, int_b=4)),
... )
>>> client = Client.from_service(CalculatorSoapAdd)
>>> "<ns1:Username>user</ns1:Username>" in client.prepare_payload(request)
True

```

### Signed messages

If your service wants the body signed with a certificate, sign the envelope before it's
sent. [signxml](https://github.com/XML-Security/signxml) does the signing,
`pip install signxml`.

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
client = SignedClient.from_service(CalculatorSoapAdd)
```

- Only the body is signed. If the service also wants a signed timestamp, add it to the
  header, and its id to `reference_uri`.
- The signature of the response isn't checked, zeep does that for you.

## Async

There is no async client, but it only takes a few lines with an async HTTP library, such
as [httpx](https://www.python-httpx.org):

```python
import httpx
from xsdata.formats.dataclass.client import Client, T


async def send(http: httpx.AsyncClient, client: Client[T], request: object) -> T:
    response = await http.post(
        client.config.location,
        content=client.prepare_payload(request),
        headers=client.prepare_headers({}),
    )
    if response.status_code != 500:  # a fault has a body to parse
        response.raise_for_status()
    return client.parser.from_bytes(response.content, client.config.output)
```

Create the client with `encoding="utf-8"` if you send non-ASCII characters.

## What to check first

- Only WSDL 1.1 with SOAP 1.1 and 1.2 is supported.
- xsdata doesn't check the values you set, use a type checker.

See [WSDL Modeling](../codegen/wsdl_modeling.md) for all the client options.
