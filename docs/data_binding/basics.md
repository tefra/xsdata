# Basics

## Context

All binding metadata is generated and cached in a
[XmlContext][xsdata.formats.dataclass.context.XmlContext] instance. It's recommended to
either reuse the same parser/serializer instance or reuse the context instance.

```python
>>> from xsdata.formats.dataclass.context import XmlContext
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>> from xsdata.formats.dataclass.parsers import JsonParser
>>> from xsdata.formats.dataclass.serializers import XmlSerializer
>>> from xsdata.formats.dataclass.serializers import JsonSerializer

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

Through the [XmlContext][xsdata.formats.dataclass.context.XmlContext] instance you can
provide callables to apply a naming scheme for all models and their fields. This way you
can avoid declaring them for every model, but you have to use the same context whenever
you want to use a parser/serializer.

```python
>>> from dataclasses import dataclass, field
>>> from datetime import date
>>> from xsdata.utils import text
>>> from xsdata.formats.dataclass.context import XmlContext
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

Fields annotated with `typing.NewType` use their underlying runtime type for XML and
JSON binding. This also applies to nested nominal aliases, unions and supported
collections of aliases. The model's annotations are left unchanged; parsed values have
the underlying Python type, just as when calling the `NewType` directly.

```python
>>> from dataclasses import dataclass, field
>>> from typing import NewType
>>> from xsdata.formats.dataclass.parsers import XmlParser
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

The underlying type must still be supported for that XML field kind. A nominal alias
does not make an unsupported container annotation valid.

Aliases with the same supertype cannot be distinguished at runtime. For example, `Speed`
and `Weight` over `float` both resolve to `float` in a union. Using them as separate
choices of a compound field raises `Compound field contains ambiguous types`.

## Parser Config

API: [ParserConfig][xsdata.formats.dataclass.parsers.config.ParserConfig]

### `base_url`

Specifies a base URL when parsing from memory and the parser has to import included
documents. e.g. [XML Inclusions](xml_parsing.md#xml-inclusions)

**Type:** `str | None`

**Default:** `None`

### `process_xinclude`

Enable [XML Inclusions](xml_parsing.md#xml-inclusions) processing. The parser will
follow and retrieve the remote documents.

**Type:** `bool`

**Default:** `False`

### `load_dtd`

Enable loading external dtd with
[LxmlEventHandler][xsdata.formats.dataclass.parsers.handlers.LxmlEventHandler].

**Type:** `bool`

**Default:** `False`

### `resolve_entities`

Enable loading of external reference within XML documents with
[LxmlEventHandler][xsdata.formats.dataclass.parsers.handlers.LxmlEventHandler]. Enabling
this option has security implications: the code becomes vulnerable for External Entity
Injection (XXE).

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
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>> from xsdata.formats.dataclass.parsers.config import ParserConfig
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

Fail if the document includes properties not defined in the model. If it's off, the
parser skips them. In an element with text, like `<help>a <i>b</i> c</help>`, only the
text before the first skipped element is kept.

**Type:** `bool`

**Default:** `True`

### `fail_on_unknown_attributes`

Fail if the document includes attributes not defined in the model, except the `xsi`
ones.

**Type:** `bool`

**Default:** `False`

### `on_skip`

A function the parser calls for each unknown element and attribute it skips. It gets the
class that misses a field, and the path from the element of that class. Only applies to
XML parsing.

```python
>>> from dataclasses import dataclass
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>> from xsdata.formats.dataclass.parsers.config import ParserConfig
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

Fail if a document value can't be correctly converted to python.

**Type:** `bool`

**Default:** `False`

### `fail_on_unexpected_root`

Fail if the root element name doesn't match the target class. Only applies to XML
parsing when you pass the target class.

```pycon
>>> from dataclasses import dataclass
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>> from xsdata.formats.dataclass.parsers.config import ParserConfig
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
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>> from xsdata.formats.dataclass.parsers.config import ParserConfig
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
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>> from xsdata.formats.dataclass.parsers.config import ParserConfig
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

The text encoding for the XML header.

```xml
<?xml version="1.0" encoding="UTF-8"?>
```

**Type**: `str`

**Default:** `"UTF-8"`

### `xml_version`

The XML version number to render `(1.0|1.1)`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
```

**Type**: `str`

**Default:** `"1.0"`

### `xml_declaration`

Renders the XML declaration header.

**Type**: `bool`

**Default:** `True`

### `indent`

Indent output by the given string.

**Type**: `str | None`

**Default:** `None`

### `ignore_default_attributes`

Leave out optional attributes that have their default value, see
[Skip attributes with default values](xml_serializing.md#skip-attributes-with-default-values).

**Type**: `bool`

**Default:** `False`

### `schema_location`

Render a `xsi:schemaLocation` attribute on the root element.

```xml
<root xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://xsdtesting elemS002.xsd"
```

**Type**: `str | None`

**Default:** `None`

### `no_namespace_schema_location`

Render a `xsi:noNamespaceSchemaLocation` attribute on the root element.

```xml
<doc xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="groupB003.xsd">
```

**Type**: `str | None`

**Default:** `None`

### `globalns`

Dictionary containing global variables to extend or overwrite for typing.

When managing a big collection of models, it is sometimes tricky to split them into
multiple python modules. Even more so if they depend on each other. For the models to be
serializable by xsdata, they need to be able to import all other referenced models,
which might not be possible due to circular imports.

One solution to get around this problem is to fence the imports within the python
modules by using [typing.TYPE_CHECKING][] and use this option to manually define the
types.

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
>>> from xsdata.formats.dataclass.serializers import XmlSerializer
>>> from xsdata.formats.dataclass.serializers.config import SerializerConfig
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
