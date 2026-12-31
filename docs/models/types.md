# Types

## Important

Dataclasses don't validate values when creating a new instances or assigning values to
fields. Automatic conversion of values to appropriate python data types occurs only
during the parsing process.

The parser handles value/type discrepancies leniently, potentially ignoring the defined
field type hint. When such an error arises, the converter issues a `ConverterWarning`.

If you prefer to treat conversion warnings as exceptions you need to activate the
[ParserConfig.fail_on_converter_warnings](../data_binding/basics.md#fail_on_converter_warnings)
option.

## Collections

The examples use builtin generics and `X | None`. The `typing` aliases, like `List` and
`Optional`, are also supported.

### List

<!-- prettier-ignore-start -->
| Case           | Example                                                                           |
| -------------- | --------------------------------------------------------------------------------- |
| List           | `value: list[str] = field(default_factory=list)`                                  |
| Optional List  | `value: list[str] | None = field(default=None)`                                   |
| List Union     | `value: list[str | int] = field(default_factory=list)`                            |
| Tokens List    | `value: list[str] = field(default_factory=list, metadata={"tokens": True})`       |
| List of Tokens | `value: list[list[str]] = field(default_factory=list, metadata={"tokens": True})` |
<!-- prettier-ignore-end -->

[collections.abc.Sequence][] and [collections.abc.Iterable][] are also supported. The
parser binds them as `list`.

### Tuple

`tuple` can be used in `frozen` dataclasses, for immutable instances.

<!-- prettier-ignore-start -->
| Case            | Example                                                                                        |
| --------------- | ---------------------------------------------------------------------------------------------- |
| Tuple           | `value: tuple[str, ...] = field(default_factory=tuple)`                                        |
| Optional Tuple  | `value: tuple[str, ...] | None = field(default=None)`                                          |
| Tuple Union     | `value: tuple[str | int, ...] = field(default_factory=tuple)`                                  |
| Tokens Tuple    | `value: tuple[str, ...] = field(default_factory=tuple, metadata={"tokens": True})`             |
| Tuple of Tokens | `value: tuple[tuple[str, ...], ...] = field(default_factory=tuple, metadata={"tokens": True})` |
<!-- prettier-ignore-end -->

### Dict

`dict` and [collections.abc.Mapping][] are reserved for `Attributes` type fields, to
capture any undefined attribute. Keys and values must be `str`.

| Case       | Example                                                                                |
| ---------- | -------------------------------------------------------------------------------------- |
| Attributes | `attrs: dict[str, str] = field(default_factory=dict, metadata={"type": "Attributes"})` |

### Union

`typing.Union` is also supported.

<!-- prettier-ignore-start -->
| Case           | Example                                                 |
| -------------- | ------------------------------------------------------- |
| Union          | `value: str | int | float = field()`                    |
| Optional Union | `value: str | int | float | None = field(default=None)` |
<!-- prettier-ignore-end -->

The order of the types doesn't matter, internally the converter sorts the types by
priority:

1. `int`
2. `bool`
3. `float`
4. `Decimal`
5. `datetime`
6. `date`
7. `time`
8. `XmlTime`
9. `XmlDate`
10. `XmlDateTime`
11. `XmlDuration`
12. `XmlPeriod`
13. `QName`
14. `str`

## Standard Types

This is the list of all the supported primitive types.

### Boolean

| Input     | Python  | XML       | JSON    |
| --------- | ------- | --------- | ------- |
| `"true"`  | `True`  | `"true"`  | `true`  |
| `"1"`     | `True`  | `"true"`  | `true`  |
| `"false"` | `False` | `"false"` | `false` |
| `"0"`     | `False` | `"false"` | `false` |

**Python Type**: [bool][]

**XML Type:** [boolean](https://www.w3.org/TR/xmlschema11-2/#boolean)

### Bytes Array

The fields must provide the `format` metadata property.

- `base16` for hexadecimal string
- `base64` for base64 encoded bytes-like object or ASCII strings

**Python Type**: [bytes][]

**XML Types:** [hexBinary](https://www.w3.org/TR/xmlschema11-2/#hexBinary),
[base64Binary](https://www.w3.org/TR/xmlschema11-2/#base64Binary)

Fields of type `object`, e.g. `xs:anyType`, have no `format`. Wrap the value in
[XmlHexBinary][xsdata.models.datatype.XmlHexBinary] or
[XmlBase64Binary][xsdata.models.datatype.XmlBase64Binary] to pick the encoding. The
parser returns them too, for elements with one of these types as their `xsi:type`.

```python
>>> from dataclasses import dataclass, field
>>> from xsdata.formats.dataclass.serializers import XmlSerializer
>>> from xsdata.formats.dataclass.serializers.config import SerializerConfig
>>> from xsdata.models.datatype import XmlBase64Binary, XmlHexBinary
>>>
>>> @dataclass
... class Root:
...     value: list[object] = field(
...         default_factory=list, metadata={"type": "Element"}
...     )
...
>>> config = SerializerConfig(indent="  ", xml_declaration=False)
>>> root = Root(value=[XmlHexBinary(b"xsdata"), XmlBase64Binary(b"xsdata")])
>>> print(XmlSerializer(config=config).render(root))
<Root>
  <value xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:type="xs:hexBinary">787364617461</value>
  <value xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:type="xs:base64Binary">eHNkYXRh</value>
</Root>
<BLANKLINE>

```

### Date, DateTime, Time

The fields must provide the `format` metadata property, a
[strftime](https://docs.python.org/3/library/datetime.html#strftime-and-strptime-format-codes)
pattern.

**Python Types**: [datetime.date][], [datetime.datetime][], [datetime.time][]

### Decimal

**Python Type**: [decimal.Decimal][]

**XML Type:** [decimal](https://www.w3.org/TR/xmlschema11-2/#decimal)

### Float

**Python Type**: [float][]

**XML Types:** [double](https://www.w3.org/TR/xmlschema11-2/#double),
[float](https://www.w3.org/TR/xmlschema11-2/#float)

### Integer

**Python Type**: [int][]

**XML Types:**

- [int](https://www.w3.org/TR/xmlschema11-2/#int)
- [nonPositiveInteger](https://www.w3.org/TR/xmlschema11-2/#nonPositiveInteger)
- [negativeInteger](https://www.w3.org/TR/xmlschema11-2/#negativeInteger)
- [long](https://www.w3.org/TR/xmlschema11-2/#long)
- [integer](https://www.w3.org/TR/xmlschema11-2/#integer)
- [short](https://www.w3.org/TR/xmlschema11-2/#short)
- [byte](https://www.w3.org/TR/xmlschema11-2/#byte)
- [nonNegativeInteger](https://www.w3.org/TR/xmlschema11-2/#nonNegativeInteger)
- [unsignedLong](https://www.w3.org/TR/xmlschema11-2/#unsignedLong)
- [unsignedInt](https://www.w3.org/TR/xmlschema11-2/#unsignedInt)
- [unsignedShort](https://www.w3.org/TR/xmlschema11-2/#unsignedShort)
- [unsignedByte](https://www.w3.org/TR/xmlschema11-2/#unsignedByte)
- [positiveInteger](https://www.w3.org/TR/xmlschema11-2/#positiveInteger)

### Object

**Python Type**: [object][]

**XML Type:** [anySimpleType](https://www.w3.org/TR/xmlschema11-2/#anySimpleType)

### QName

**Python Type**: [xml.etree.ElementTree.QName][]

**XML Types:** [QName](https://www.w3.org/TR/xmlschema11-2/#QName),
[NOTATION](https://www.w3.org/TR/xmlschema11-2/#NOTATION)

### String

**Python Type**: [str][]

**XML Types:**

- [string](https://www.w3.org/TR/xmlschema11-2/#string)
- [anyURI](https://www.w3.org/TR/xmlschema11-2/#anyURI)
- [normalizedString](https://www.w3.org/TR/xmlschema11-2/#normalizedString)
- [token](https://www.w3.org/TR/xmlschema11-2/#token)
- [language](https://www.w3.org/TR/xmlschema11-2/#language)
- [NMTOKEN](https://www.w3.org/TR/xmlschema11-2/#NMTOKEN)
- [NMTOKENS](https://www.w3.org/TR/xmlschema11-2/#NMTOKENS)
- [Name](https://www.w3.org/TR/xmlschema11-2/#Name)
- [NCName](https://www.w3.org/TR/xmlschema11-2/#NCName)
- [ID](https://www.w3.org/TR/xmlschema11-2/#ID)
- [IDREF](https://www.w3.org/TR/xmlschema11-2/#IDREF)
- [IDREFS](https://www.w3.org/TR/xmlschema11-2/#IDREFS)
- [ENTITIES](https://www.w3.org/TR/xmlschema11-2/#ENTITIES)
- [ENTITY](https://www.w3.org/TR/xmlschema11-2/#ENTITY)
- [anyAtomicType](https://www.w3.org/TR/xmlschema11-2/#anyAtomicType)
- [error](https://www.w3.org/TR/xmlschema11-2/#error)

### XmlDate

**Python Type**: [xsdata.models.datatype.XmlDate][]

**XML Type:** [date](https://www.w3.org/TR/xmlschema11-2/#date)

### XmlDateTime

**Python Type**: [xsdata.models.datatype.XmlDateTime][]

**XML Types:** [dateTime](https://www.w3.org/TR/xmlschema11-2/#dateTime),
[dateTimeStamp](https://www.w3.org/TR/xmlschema11-2/#dateTimeStamp)

`XmlDate`, `XmlDateTime` and `XmlTime` convert from and to the python types.

```python
>>> from datetime import datetime, timezone
>>> from xsdata.models.datatype import XmlDate, XmlDateTime
...
>>> XmlDateTime.from_string("2024-01-31T10:00:00Z").to_datetime()
datetime.datetime(2024, 1, 31, 10, 0, tzinfo=datetime.timezone.utc)
>>> XmlDate.from_string("2024-01-31").to_date()
datetime.date(2024, 1, 31)

```

The timezone is written only if the python object has one.

```python
>>> str(XmlDateTime.from_datetime(datetime(2024, 1, 31, 10)))
'2024-01-31T10:00:00'
>>> str(XmlDateTime.from_datetime(datetime(2024, 1, 31, 10, tzinfo=timezone.utc)))
'2024-01-31T10:00:00Z'

```

### XmlDuration

**Python Type**: [xsdata.models.datatype.XmlDuration][]

**XML Types:**

- [duration](https://www.w3.org/TR/xmlschema11-2/#duration)
- [dayTimeDuration](https://www.w3.org/TR/xmlschema11-2/#dayTimeDuration)
- [yearMonthDuration](https://www.w3.org/TR/xmlschema11-2/#yearMonthDuration)

### XmlPeriod

**Python Type**: [xsdata.models.datatype.XmlPeriod][]

**XML Types:**

- [gYearMonth](https://www.w3.org/TR/xmlschema11-2/#gYearMonth)
- [gYear](https://www.w3.org/TR/xmlschema11-2/#gYear)
- [gMonthDay](https://www.w3.org/TR/xmlschema11-2/#gMonthDay)
- [gMonth](https://www.w3.org/TR/xmlschema11-2/#gMonth)
- [gDay](https://www.w3.org/TR/xmlschema11-2/#gDay)

### XmlTime

**Python Type**: [xsdata.models.datatype.XmlTime][]

**XML Type:**: [time](https://www.w3.org/TR/xmlschema11-2/#time)

### Enum

**Python Type**: [enum.Enum][], [enum.StrEnum][], [enum.IntEnum][]

**XML Type:**: [enumeration](https://www.w3.org/TR/xmlschema11-2/#rf-enumeration)

The code generator uses `StrEnum` when every member value is a string, `IntEnum` when
every member value is an integer, and `Enum` for everything else.

## User Types

You can register your own custom types as well as long as they are not dataclasses.

```python
>>> from dataclasses import dataclass, field
>>> from xsdata.formats.converter import Converter, converter
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>> from xsdata.formats.dataclass.serializers import XmlSerializer
...
>>> serializer = XmlSerializer()
>>> serializer.config.indent = "  "
>>> serializer.config.xml_declaration = False
>>>
>>> class TheGoodFloat(float):
...     pass
...
>>> @dataclass
... class Example:
...     good: TheGoodFloat = field(metadata=dict(format="{:.2f}"))
...     bad: float
...
>>> class TheGoodFloatConverter(Converter):
...    def deserialize(self, value: str, **kwargs) -> TheGoodFloat:
...        return round(TheGoodFloat(value), 1)  # Even nicer
...
...    def serialize(self, value: TheGoodFloat, **kwargs) -> str:
...        if kwargs["format"]:
...            return kwargs["format"].format(value)
...        return str(value)
...
>>> converter.register_converter(TheGoodFloat, TheGoodFloatConverter())
>>> output = serializer.render(Example(TheGoodFloat(10.983263748), -9.9827632))
>>> print(output)
<Example>
  <good>10.98</good>
  <bad>-9.9827632</bad>
</Example>
>>> XmlParser().from_string(output)
Example(good=11.0, bad=-9.9827632)

```

### Overriding standard type converters

You can also replace the converter of a standard type. It applies to all the parsers and
serializers of the process.

For example, `XmlDateTime` writes `12:00:01.000` as `12:00:01`. The value is the same,
but signatures and text comparisons can break. This subclass keeps the original text:

```python
>>> from dataclasses import dataclass
>>> from xsdata.formats.converter import converter
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>> from xsdata.formats.dataclass.serializers import XmlSerializer
>>> from xsdata.formats.dataclass.serializers.config import SerializerConfig
>>> from xsdata.models.datatype import XmlDateTime
...
>>> class OriginalDateTime(XmlDateTime):
...     @classmethod
...     def from_string(cls, string):
...         result = super().from_string(string)
...         result.text = string
...         return result
...
...     def __str__(self):
...         return getattr(self, "text", super().__str__())
...
>>> @dataclass
... class Event:
...     start: XmlDateTime
...
>>> standard_converter = converter.type_converter(XmlDateTime)
>>> converter.register_converter(XmlDateTime, OriginalDateTime.from_string)
>>>
>>> event = XmlParser().from_string("<Event>2026-01-01T12:00:01.000Z</Event>", Event)
>>> serializer = XmlSerializer(config=SerializerConfig(xml_declaration=False))
>>> print(serializer.render(event))
<Event>2026-01-01T12:00:01.000Z</Event>
>>> event.start = event.start.replace(year=2027)
>>> print(serializer.render(event))
<Event>2027-01-01T12:00:01Z</Event>
>>>
>>> # Restore the standard converter
>>> converter.register_converter(XmlDateTime, standard_converter)

```

To change only how a type is written, extend its converter. This one writes booleans as
`1` and `0`:

```python
>>> from xsdata.formats.converter import BoolConverter
...
>>> class BitConverter(BoolConverter):
...     def serialize(self, value, **kwargs):
...         return "1" if value else "0"
...
>>> @dataclass
... class Flag:
...     locked: bool
...
>>> standard_converter = converter.type_converter(bool)
>>> converter.register_converter(bool, BitConverter())
>>> print(serializer.render(Flag(locked=True)))
<Flag>1</Flag>
>>>
>>> # Restore the standard converter
>>> converter.register_converter(bool, standard_converter)

```
