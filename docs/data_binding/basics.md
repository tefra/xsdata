# Basics

## Context

The [XmlContext][xsdata.formats.dataclass.context.XmlContext] builds the metadata of
your models once and keeps it. Reuse the same parser and serializer, or share one
context between them, so that work isn't repeated.

```python
>>> from xsdata.bindings import (
...     JsonParser,
...     JsonSerializer,
...     XmlContext,
...     XmlParser,
...     XmlSerializer,
... )

>>> context = XmlContext()
>>> xml_parser = XmlParser(context=context)
>>> json_parser = JsonParser(context=context)
>>> xml_serializer = XmlSerializer(context=context)
>>> json_serializer = JsonSerializer(context=context)

```

Threads can share a context too. Import all your models before the threads start
parsing, otherwise the context can miss the classes of a module that is still being
imported.

### Global Property Names

The context can also create the names of all the elements and attributes, so you don't
have to set them in every model. Use the same context for all the parsers and
serializers.

```python
>>> from dataclasses import dataclass, field
>>> from datetime import date
>>> from xsdata.utils import text
>>> from xsdata.bindings import XmlContext
...
>>> @dataclass
... class Person:
...
...     first_name: str
...     last_name: str
...     birth_date: date = field(
...         metadata=dict(
...             type="Attribute",
...             format="%Y-%m-%d"
...         )
...     )
...
>>> obj = Person(
...     first_name="Chris",
...     last_name="T",
...     birth_date=date(1986, 9, 25),
... )
...
>>> context = XmlContext(
...     element_name_generator=text.camel_case,
...     attribute_name_generator=text.kebab_case
... )
>>> serializer = XmlSerializer(context=context)
>>> serializer.config.indent = "  "
>>> print(serializer.render(obj))
<?xml version="1.0" encoding="UTF-8"?>
<person birth-date="1986-09-25">
  <firstName>Chris</firstName>
  <lastName>T</lastName>
</person>

```

## NewType Annotations

Fields with a `typing.NewType` are read and written like the type it's based on, also in
unions, in collections and when a `NewType` is based on another one. The parsed values
have the original type, as if you had called the `NewType` yourself.

```python
>>> from dataclasses import dataclass, field
>>> from typing import NewType
>>> from xsdata.bindings import XmlParser
>>> Speed = NewType("Speed", float)
>>> @dataclass
... class Car:
...     speed: Speed = field(metadata={"type": "Attribute"})
>>> car = XmlParser().from_string('<Car speed="100.5"/>', Car)
>>> car.speed
100.5
>>> type(car.speed) is float
True

```

The field has to support the original type.

Two `NewType`s of the same type are the same for xsdata. If `Speed` and `Weight` are
both a `float`, a union of them is a `float`, and a compound field with one choice for
each raises `Compound field contains ambiguous types`.

## Parser Config

API: [ParserConfig][xsdata.formats.dataclass.parsers.config.ParserConfig]

### `base_url`

The base URL for the files that a document includes, when you parse it from memory. See
[XML Inclusions](xml_parsing.md#xml-inclusions).

**Type:** `str | None`

**Default:** `None`

### `process_xinclude`

Load the documents of [XML Inclusions](xml_parsing.md#xml-inclusions), also remote ones.

**Type:** `bool`

**Default:** `False`

### `load_dtd`

Load external DTDs with
[LxmlEventHandler][xsdata.formats.dataclass.parsers.handlers.LxmlEventHandler].

**Type:** `bool`

**Default:** `False`

### `resolve_entities`

Load the external entities of a document with
[LxmlEventHandler][xsdata.formats.dataclass.parsers.handlers.LxmlEventHandler]. Leave it
off for documents you don't trust, they can read your local files (XXE).

When it's off, a document that uses an external entity raises a `ParserError`. Entities
with their text in the document, like `<!ENTITY name "text">`, always work.

**Type:** `bool`

**Default:** `False`

### `class_factory`

Create the objects yourself. The function gets the class and the parsed values of each
object.

For example, a missing required element or attribute normally raises an error. To read
incomplete documents, set these fields to `None`:

```python
>>> from dataclasses import MISSING, dataclass, fields
>>> from xsdata.bindings import ParserConfig, XmlParser
...
>>> @dataclass
... class Person:
...     first_name: str
...     last_name: str
...
>>> def allow_missing(clazz, params):
...     for f in fields(clazz):
...         if f.init and f.default is MISSING and f.default_factory is MISSING:
...             params.setdefault(f.name, None)
...     return clazz(**params)
...
>>> parser = XmlParser(config=ParserConfig(class_factory=allow_missing))
>>> parser.from_string("<Person><first_name>Chris</first_name></Person>", Person)
Person(first_name='Chris', last_name=None)

```

- Type checkers don't know that these fields can be `None`.
- The serializers leave out the missing elements again, but write nillable ones with
  `xsi:nil="true"`.
- This function is for dataclasses, not for pydantic or attrs models.

**Type:** `Callable[[type[T], dict[str, Any]], T] | None`

**Default:** `None`, the class type creates the objects. For dataclasses that's
`cls(**params)`

### `fail_on_unknown_properties`

Fail if the document has elements or properties that the model doesn't. If it's off, the
parser skips them. In an element with text, like `<help>a <i>b</i> c</help>`, only the
text before the first skipped element is kept.

**Type:** `bool`

**Default:** `True`

### `fail_on_unknown_attributes`

Fail if the document has attributes that the model doesn't, except the `xsi` ones.

**Type:** `bool`

**Default:** `False`

### `on_skip`

A function the parser calls for each unknown element and attribute it skips. It gets the
class that misses a field, and the path from the element of that class. Only applies to
XML parsing.

```python
>>> from dataclasses import dataclass
>>> from xsdata.bindings import ParserConfig, XmlParser
...
>>> @dataclass
... class Person:
...     first_name: str
...     last_name: str
...
>>> def report(clazz, path):
...     print(f"{clazz.__name__}: skipped {path}")
...
>>> config = ParserConfig(fail_on_unknown_properties=False, on_skip=report)
>>> parser = XmlParser(config=config)
>>> xml = """
... <Person id="1">
...   <first_name>Bob<nickname/></first_name>
...   <last_name>Smith</last_name>
...   <age>40</age>
... </Person>"""
>>> parser.from_string(xml, Person)
Person: skipped first_name/nickname
Person: skipped age
Person: skipped @id
Person(first_name='Bob', last_name='Smith')

```

- Unknown elements are only skipped if you turn off
  [`fail_on_unknown_properties`](#fail_on_unknown_properties).
- The path has a second name for content inside an element without its own class, like
  `first_name`.
- Names with a namespace look like `{http://example.com}age`.
- The content of a skipped element and `xsi` attributes aren't reported.

**Type:** `Callable[[type, str], None] | None`

**Default:** `None`

### `fail_on_converter_warnings`

Fail if a value can't be converted to the type of its field.

**Type:** `bool`

**Default:** `False`

### `fail_on_unexpected_root`

Fail if the root element name doesn't match the target class. Only applies to XML
parsing when you pass the target class.

```pycon
>>> from dataclasses import dataclass
>>> from xsdata.bindings import ParserConfig, XmlParser
...
>>> @dataclass
... class Person:
...     first_name: str
...
>>> parser = XmlParser(config=ParserConfig(fail_on_unexpected_root=True))
>>> parser.from_string("<Foo><first_name>Bob</first_name></Foo>", Person)
Traceback (most recent call last):
...
xsdata.exceptions.ParserError: Root element `Foo` doesn't match `Person`
line 1

```

**Type:** `bool`

**Default:** `False`

### `globalns`

Same as the [globalns](#globalns_1) of the serializer, for parsing models that fence
their imports with [typing.TYPE_CHECKING][].

```python
>>> from xsdata.bindings import ParserConfig, XmlParser
>>> from tests.fixtures.python.typemapping.city import City
>>> from tests.fixtures.python.typemapping.house import House
>>> from tests.fixtures.python.typemapping.street import Street
>>>
>>> type_map = {"City": City, "Street": Street, "House": House}
>>> parser = XmlParser(config=ParserConfig(globalns=type_map))
>>> parser.from_string("<City><name>footown</name></City>", City)
City(name='footown', streets=[])

```

**Type:** `dict[str, Callable] | None`

**Default:** `None`

### `recover`

Read what it can from broken XML with
[LxmlEventHandler][xsdata.formats.dataclass.parsers.handlers.LxmlEventHandler], instead
of raising a `ParserError`. You can lose data without an error, like the `&` here:

```python
>>> from dataclasses import dataclass
>>> from xsdata.bindings import ParserConfig, XmlParser
...
>>> @dataclass
... class Company:
...     name: str
...     city: str
...
>>> parser = XmlParser(config=ParserConfig(recover=True))
>>> xml = "<Company><name>Black & White</name><city>Athens</city></Company>"
>>> parser.from_string(xml, Company)
Company(name='Black  White', city='Athens')

```

- lxml also refuses some documents that aren't broken, e.g. with a namespace that isn't
  a valid URI, a duplicate `xml:id` or a very long attribute. This option reads those
  too.

**Type:** `bool`

**Default:** `False`

### `huge_tree`

Read texts and attributes over 10 MB with
[LxmlEventHandler][xsdata.formats.dataclass.parsers.handlers.LxmlEventHandler], e.g.
embedded files. Without it they raise a `ParserError`. It also raises the limit for the
element depth, from 256 to at least 2,048.

Leave it off for documents you don't trust. With an old libxml2, a small document can
use up all the memory.

**Type:** `bool`

**Default:** `False`

## Serializer Config

API: [SerializerConfig][xsdata.formats.dataclass.serializers.config.SerializerConfig]

### `encoding`

The encoding of the document, also in its XML declaration.

```xml
<?xml version="1.0" encoding="UTF-8"?>
```

**Type**: `str`

**Default:** `"UTF-8"`

### `xml_version`

The version in the XML declaration, `1.0` or `1.1`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
```

**Type**: `str`

**Default:** `"1.0"`

### `xml_declaration`

Write the XML declaration.

**Type**: `bool`

**Default:** `True`

### `indent`

The string to indent each level with, e.g. two spaces.

**Type**: `str | None`

**Default:** `None`

### `ignore_default_attributes`

Leave out optional attributes that have their default value, see
[Skip attributes with default values](xml_serializing.md#skip-attributes-with-default-values).

**Type**: `bool`

**Default:** `False`

### `schema_location`

Write an `xsi:schemaLocation` attribute on the root element.

```xml
<root xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://xsdtesting elemS002.xsd"
```

**Type**: `str | None`

**Default:** `None`

### `no_namespace_schema_location`

Write an `xsi:noNamespaceSchemaLocation` attribute on the root element.

```xml
<doc xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="groupB003.xsd">
```

**Type**: `str | None`

**Default:** `None`

### `globalns`

The classes that the type hints of your models name, but their modules can't import.

Models in different modules that use each other can't all import each other. Put these
imports behind [typing.TYPE_CHECKING][] and pass the classes with this option.

=== "city.py"

    ```python
    --8<-- "tests/fixtures/python/typemapping/city.py"
    ```

=== "street.py"

    ```python
    --8<-- "tests/fixtures/python/typemapping/street.py"
    ```

=== "house.py"

    ```python
    --8<-- "tests/fixtures/python/typemapping/house.py"
    ```

```python
>>> from xsdata.bindings import SerializerConfig, XmlSerializer
>>> from tests.fixtures.python.typemapping.city import City
>>> from tests.fixtures.python.typemapping.house import House
>>> from tests.fixtures.python.typemapping.street import Street
>>>
>>> city1 = City(name="footown")
>>> street1 = Street(name="foostreet")
>>> house1 = House(number=23)
>>> city1.streets.append(street1)
>>> street1.houses.append(house1)
>>> type_map = {"City": City, "Street": Street, "House": House}
>>> serializer_config = SerializerConfig(indent="  ", globalns=type_map)
>>> xml_serializer = XmlSerializer(config=serializer_config)
>>> serialized_house = xml_serializer.render(city1)
>>> print(serialized_house)
<?xml version="1.0" encoding="UTF-8"?>
<City>
  <name>footown</name>
  <streets>
    <name>foostreet</name>
    <houses>
      <number>23</number>
    </houses>
  </streets>
</City>

```

**Type:** `dict[str, Callable] | None`

**Default:** `None`
