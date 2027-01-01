# WSDL Modeling

xsdata supports **WSDL 1.1** with **SOAP 1.1 and SOAP 1.2** bindings. Ports with a plain
HTTP binding are skipped.

In addition to models derived from XML schemas, the code generator also generates
dataclasses for messages and simple classes to describe the unique operations.

If you use zeep today, see [Moving from zeep](../guides/zeep.md).

Make sure you install both the CLI and SOAP requirements.

```console
$ pip install "xsdata[cli,soap]"
```

```console
$ xsdata generate --package calculator http://www.dneonline.com/calculator.asmx?WSDL
```

## Message Model

The message models are no different from XSD-derived classes and include the complete
structure of the `Envelope` wrapper.

```python
--8<-- "tests/fixtures/wsdl/calculator/schema.py:791:829"
```

Services can send headers and fault details that the WSDL doesn't describe. They are in
the `any_element` list of the `Header` and `Detail` classes. If the binding doesn't
describe a `Header`, the envelope gets an optional one. If the operation has no faults,
the detail is a string, or an
[AnyElement][xsdata.formats.dataclass.models.generics.AnyElement] when it has elements
or attributes.

For messages with attachments (`mime:multipartRelated`), only the envelope is generated.
The client doesn't send or read the attachments.

## Operation Class

The [DefinitionsMapper][xsdata.codegen.mappers.DefinitionsMapper] will generate simple
static classes to describe all the unique operations and the binding procedure.

```python
--8<-- "tests/fixtures/wsdl/calculator/schema.py:1303:1309"
```

## SOAP 1.2

The SOAP version comes from the WSDL binding. A `soap12:binding` generates envelopes in
the `http://www.w3.org/2003/05/soap-envelope` namespace, with the SOAP 1.2 fault
structure: `Code`, `Reason`, `Node`, `Role` and `Detail`.

Classes are named after the port type. When a port type has both a SOAP 1.1 and a SOAP
1.2 binding, the SOAP 1.2 classes take the binding name, e.g. `CalculatorSoap12Add`.

```python
--8<-- "tests/fixtures/wsdl/calculator/schema.py:1267:1273"
```

The client reads the version from the input envelope. For SOAP 1.2 it sends the
`application/soap+xml` content type with the soap action as its `action` parameter, and
no `SOAPAction` header.

## Client

The [Client][xsdata.formats.dataclass.client.Client] is a proxy for consuming web
services. The client needs a web service
[Config][xsdata.formats.dataclass.client.Config] with the directives to process requests
and responses.

**You can also optionally provide and override:**

- A [Transport][xsdata.formats.dataclass.transports.Transport] implementation
- An [XmlParser][xsdata.formats.dataclass.parsers.XmlParser] instance
- An [XmlSerializer][xsdata.formats.dataclass.serializers.XmlSerializer] instance

### Creating instances

The client can be initialized from the operation class directly:

```python
>>> from xsdata.formats.dataclass.client import Client
>>> from tests.fixtures.wsdl.calculator import CalculatorSoapAdd
>>> client = Client.from_service(CalculatorSoapAdd)
>>> client.config
Config(style='document', location='http://www.dneonline.com/calculator.asmx', transport='http://schemas.xmlsoap.org/soap/http', soap_action='http://tempuri.org/Add', input=<class 'tests.fixtures.wsdl.calculator.schema.CalculatorSoapAddInput'>, output=<class 'tests.fixtures.wsdl.calculator.schema.CalculatorSoapAddOutput'>, encoding=None)

```

You can also override any properties as needed:

```python
>>> client = Client.from_service(CalculatorSoapAdd, location="http://testurl.com")
>>> client.config
Config(style='document', location='http://testurl.com', transport='http://schemas.xmlsoap.org/soap/http', soap_action='http://tempuri.org/Add', input=<class 'tests.fixtures.wsdl.calculator.schema.CalculatorSoapAddInput'>, output=<class 'tests.fixtures.wsdl.calculator.schema.CalculatorSoapAddOutput'>, encoding=None)

```

Or you can configure the client manually:

```python
config = Config(
    style="document",
    location="",
    transport=TransportTypes.SOAP,
    soap_action="",
    input=None,
    output=None,
)
client = Client(config=config)
```

### Override transport

Initialize the transport with a custom requests session instance:

```python
from requests import Session

transport = DefaultTransport(session=Session())
client = Client(config=config, transport=transport)
```

### Performing Requests

The send method accepts the content of the SOAP body, and adds the envelope. Type
checkers and editors know the type of the response when the client is created from an
operation class.

```python
client = Client.from_service(CalculatorSoapAdd)
client.send(Add(int_a=10, int_b=2))
# CalculatorSoapAddOutput(body=CalculatorSoapAddOutput.Body(add_response=AddResponse(add_result=12)))
```

To send SOAP headers, or when the WSDL requires them, build the whole envelope, an
instance of the config input type:

```python
request = CalculatorSoapAddInput(body=CalculatorSoapAddInput.Body(add=Add(int_a=10, int_b=2)))
client.send(request)
```

A dictionary with raw values works too, when it matches the XML names and structure of
the envelope:

```python
params = {"Body": {"Add": {"intA": 3, "intB": 4}}}
client.send(params)
# CalculatorSoapAddOutput(body=CalculatorSoapAddOutput.Body(add_response=AddResponse(add_result=7)))
```

You can also provide a dictionary of custom headers, although headers required for the
web service to function cannot be overwritten:

```python
client.send(params, headers={"User-Agent": "xsdata"})
```

You need to specify an encoding if you intend to send non-ASCII characters:

```python
client = Client.from_service(CalculatorSoapAdd, encoding="utf-8")
```
