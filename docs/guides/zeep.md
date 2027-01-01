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
$ pip install "xsdata[cli,lxml,soap]"
$ xsdata generate --package calculator http://www.dneonline.com/calculator.asmx?WSDL
```

There is one class per operation, with the name of the port type first:

```python
from calculator import Add, CalculatorSoapAdd
from xsdata.formats.dataclass.client import Client

client = Client.from_service(CalculatorSoapAdd)
response = client.send(Add(int_a=3, int_b=4))
response.body.add_response.add_result
# 7
```

`response` is a `CalculatorSoapAddOutput`, also for your editor. It's the whole SOAP
envelope, zeep hides it. You only build the envelope of the request to
[send SOAP headers](#soap-headers-and-ws-security).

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
response = client.send(Add(int_a=3, int_b=4))
if response.body.fault:
    raise RuntimeError(response.body.fault.faultstring)
```

## SOAP headers and WS-Security

Headers that the WSDL describes are generated like the body, with typed fields. The
header accepts any other element in `any_element`. For
`wsse=UsernameToken("user", "password")` in zeep, use
[`username_token`][xsdata.formats.dataclass.wsse.username_token]:

```python
from calculator import Add, CalculatorSoapAddInput
from xsdata.formats.dataclass.wsse import username_token

request = CalculatorSoapAddInput(
    header=CalculatorSoapAddInput.Header(
        any_element=[username_token("user", "password")]
    ),
    body=CalculatorSoapAddInput.Body(add=Add(int_a=3, int_b=4)),
)
client.send(request)
```

The password is sent as plain text, so only use it with `https`.

To sign the messages with a certificate, see [Sign SOAP messages](soap_signatures.md).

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
