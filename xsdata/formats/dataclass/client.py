from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Any, Generic, Protocol, TypeVar, overload

from xsdata.exceptions import ClientValueError
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.parsers import DictDecoder, XmlParser
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.transports import DefaultTransport, Transport
from xsdata.models.enums import Namespace

T = TypeVar("T")
T_co = TypeVar("T_co", covariant=True)


class Service(Protocol[T_co]):
    """A generated service class with an output message."""

    @property
    def output(self) -> type[T_co]:
        """The output class."""


@dataclass(frozen=True)
class Config(Generic[T]):
    """Service configuration class.

    Attributes:
        style: The binding style
        location: The service endpoint url
        transport: The transport namespace
        soap_action: The soap action
        input: The input class
        output: The output class
    """

    style: str
    location: str
    transport: str
    soap_action: str
    input: type
    output: type[T]
    encoding: str | None = None

    @classmethod
    def from_service(cls, obj: Any, **kwargs: Any) -> Config[Any]:
        """Instantiate from a generated service class.

        Args:
            obj: The service class
            **kwargs: Override the service class properties
                style: The binding style
                location: The service endpoint url
                transport: The transport namespace
                soap_action: The soap action
                input: The input class
                output: The output class

        Returns:
            A new config instance.
        """
        params = {
            f.name: kwargs[f.name] if f.name in kwargs else getattr(obj, f.name, None)
            for f in fields(cls)
        }

        return cls(**params)  # type: ignore


class TransportTypes:
    """Transport types."""

    SOAP = "http://schemas.xmlsoap.org/soap/http"
    SOAP12 = "http://www.w3.org/2003/05/soap/bindings/HTTP/"


class Client(Generic[T]):
    """A wsdl client.

    Args:
        config: The service config instance
        transport: The transport instance
        parser: The xml parser instance
        serializer: The xml serializer instance
    """

    __slots__ = "config", "parser", "serializer", "transport"

    def __init__(
        self,
        config: Config[T],
        transport: Transport | None = None,
        parser: XmlParser | None = None,
        serializer: XmlSerializer | None = None,
    ):
        """Initialize the client."""
        self.config = config
        self.transport = transport or DefaultTransport()

        if not serializer and not parser:
            context = XmlContext()
            serializer = XmlSerializer(context=context)
            parser = XmlParser(context=context)
        elif not serializer:
            assert parser is not None
            serializer = XmlSerializer(context=parser.context)
        elif not parser:
            parser = XmlParser(context=serializer.context)

        self.parser = parser
        self.serializer = serializer

    @overload
    @classmethod
    def from_service(cls, obj: type[Service[T_co]], **kwargs: Any) -> Client[T_co]: ...

    @overload
    @classmethod
    def from_service(cls, obj: type, **kwargs: Any) -> Client[Any]: ...

    @classmethod
    def from_service(cls, obj: type, **kwargs: Any) -> Client[Any]:
        """Instantiate client from a service class.

        Args:
            obj: The service class
            **kwargs: Override the service class properties
                style: The binding style
                location: The service endpoint url
                transport: The transport namespace
                soap_action: The soap action
                input: The input class
                output: The output class

        Returns:
            A new client instance.
        """
        return cls(config=Config.from_service(obj, **kwargs))

    def send(self, obj: Any, headers: dict | None = None) -> T:
        """Build and send a request for the input object.

        ```py
        params = {"Body": {"Add": {"intA": 3, "intB": 4}}}
        res = client.send(params)
        ```
        Is equivalent with:

        ```py
        body = CalculatorSoapAddInput.Body(add=Add(int_a=3, int_b=4))
        req = CalculatorSoapAddInput(body=body)
        res = client.send(req)
        ```

        The content of the soap body is enough, when the envelope
        has no required headers:

        ```py
        res = client.send(Add(int_a=3, int_b=4))
        ```

        Args:
            obj: The request model instance, the content of its soap body
                or a pure dictionary
            headers: Additional headers to pass to the transport

        Returns:
            The response model instance.
        """
        data = self.prepare_payload(obj)
        headers = self.prepare_headers(headers or {})
        response = self.transport.post(self.config.location, data=data, headers=headers)
        return self.parser.from_bytes(response, self.config.output)

    def prepare_headers(self, headers: dict) -> dict:
        """Prepare the request headers.

        It merges the custom user headers with the necessary headers
        to accommodate the service class configuration. SOAP 1.2
        envelopes carry the soap action in the content type.

        Raises:
            ClientValueError: If the service transport type is not supported.
        """
        result = headers.copy()
        if self.config.transport in (TransportTypes.SOAP, TransportTypes.SOAP12):
            meta = self.serializer.context.build(self.config.input)
            soap12 = meta.namespace == Namespace.SOAP12_ENV.uri
            result["content-type"] = "application/soap+xml" if soap12 else "text/xml"
            if self.config.encoding:
                result["content-type"] += f"; charset={self.config.encoding}"
            if self.config.soap_action and soap12:
                result["content-type"] += f'; action="{self.config.soap_action}"'
            elif self.config.soap_action:
                result["SOAPAction"] = self.config.soap_action
        else:
            raise ClientValueError(
                f"Unsupported binding transport: `{self.config.transport}`"
            )

        return result

    def prepare_payload(self, obj: Any) -> str | bytes:
        """Prepare and serialize the payload to be sent.

        If the obj is a pure dictionary or the content of the soap body,
        it will be converted first to a request model instance.

        Args:
            obj: The request model instance, the content of its soap body
                or a pure dictionary

        Returns:
            The serialized request body content as string or bytes.

        Raises:
            ClientValueError: If the config input type doesn't match the given object.
        """
        if isinstance(obj, dict):
            decoder = DictDecoder(context=self.serializer.context)
            obj = decoder.decode(obj, self.config.input)
        elif not isinstance(obj, self.config.input):
            obj = self.wrap_body(obj)

        result = self.serializer.render(obj)
        if self.config.encoding:
            return result.encode(self.config.encoding)

        return result

    def wrap_body(self, obj: Any) -> Any:
        """Wrap the content of the soap body in a request model instance.

        Args:
            obj: The content of the soap body

        Returns:
            The request model instance.

        Raises:
            ClientValueError: If the object doesn't fit in the body.
        """
        build = self.serializer.context.build
        meta = build(self.config.input)
        # The soap header always precedes the body
        body = meta.get_element_vars()[-1]
        part = build(body.types[0], meta.namespace).get_element_vars()[0]
        if not isinstance(obj, tuple(part.types)):
            raise ClientValueError(
                f"Invalid input service type, "
                f"expected `{self.config.input.__name__}` "
                f"got `{type(obj).__name__}`"
            )

        content = body.types[0](**{part.name: obj})
        return self.config.input(**{body.name: content})
