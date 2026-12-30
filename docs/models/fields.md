# Fields

The [dataclasses][] fields come with a useful metadata mapping that is provided as a
third-party extension mechanism. This mechanism is used by xsdata to support advance xml
features.

## Metadata

The generator also adds the schema restrictions and documentation to the metadata, e.g.
`min_occurs`, `max_occurs`, `min_length`, `max_length`, `length`, `pattern`,
`min_inclusive`, `max_exclusive`, `total_digits`, `white_space` and `doc`. They are
informative only, data binding ignores them. The restrictions can be left out with
[IgnoreRestrictions](../codegen/config.md#ignorerestrictions).

### `name`

The local name of the XML/JSON field.

```python
>>> from dataclasses import dataclass, field
>>> from xsdata.formats.dataclass.serializers import XmlSerializer
>>>
>>> serializer = XmlSerializer()
>>> serializer.config.indent = "  "
>>> serializer.config.xml_declaration = False
>>>
>>> @dataclass
... class Root:
...     first: str = field(metadata={"name": "one"})
...     second: str = field(metadata={"name": "two"})
...
>>> root = Root(first="xml", second="json")
>>> print(serializer.render(root))
<Root>
  <one>xml</one>
  <two>json</two>
</Root>

```

**Type:** `str`

**Default:** `The field name`

### `namespace`

The namespace name of the XML element or attribute.

```python
>>> @dataclass
... class Root:
...     attr: str = field(metadata={"type": "Attribute", "namespace": "a"})
...     child: str = field(metadata={"type": "Element", "namespace": "c"})
...
>>> print(serializer.render(Root(attr="a", child="c")))
<Root xmlns:ns0="a" ns0:attr="a">
  <ns1:child xmlns:ns1="c">c</ns1:child>
</Root>

```

**Type:** `str`

**Default:** `None`

### `empty_value`

The value of an element with empty content, from the schema default or fixed value
constraint. The field default still applies when the element is absent.

```python
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>>
>>> @dataclass
... class Root:
...     first: None | int = field(default=None, metadata={"empty_value": "1"})
...     second: None | int = field(default=None, metadata={"empty_value": "2"})
...
>>> XmlParser().from_string("<Root><first/></Root>", Root)
Root(first=1, second=None)

```

**Type:** `str`

**Default:** `None`

### `nillable`

Specify if the field has to be present in the serialized result even when it doesn't
have any meaningful content. The serializer skips the field, if its default value is
`None` and it's not marked as `required`.

```python
>>> @dataclass
... class Root:
...     first: None | str = field(metadata={"nillable": True})
...     second: None | str = field(metadata={"nillable": True}, default=None)
...
>>> print(serializer.render(Root(first=None)))
<Root>
  <first xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:nil="true"/>
</Root>

```

The parser binds a nil element with a class type to an object without any content, to
keep its attributes and to tell it apart from an absent element, which is `None`.

```python
>>> @dataclass
... class Limit:
...     value: None | int = field(metadata={"nillable": True})
...     reason: None | str = field(default=None, metadata={"type": "Attribute"})
...
>>> @dataclass
... class Volume:
...     limit: None | Limit = field(default=None, metadata={"nillable": True})
...
>>> xsi = "http://www.w3.org/2001/XMLSchema-instance"
>>> xml = f'<Volume xmlns:xsi="{xsi}"><limit xsi:nil="true" reason="unknown"/></Volume>'
>>> XmlParser().from_string(xml, Volume)
Volume(limit=Limit(value=None, reason='unknown'))
>>> XmlParser().from_string("<Volume/>", Volume)
Volume(limit=None)

```

The element is still `None`, if its class has only attributes, or requires content that
doesn't accept `None`.

An empty string is written as an empty element and only `None` as a nil one. The object
of an empty element is the same as the one of a nil element, if its class has only
optional elements, so both are written with `xsi:nil="true"`.

**Type:** `bool`

**Default:** `False`

### `required`

Specify if an attribute has to always be present in the serialized result, in all other
XML Types this attribute is ignored.

```python
>>> @dataclass
... class Root:
...     att: str = field(default="here", metadata={"type": "Attribute", "required": True})
...
>>> print(serializer.render(Root()))
<Root att="here"/>

```

**Type:** `bool`

**Default:** `False`

### `sequence`

Fields with the same sequence number are rendered sequentially.

```python
>>> @dataclass
... class Root:
...     a: list[int] = field(metadata={"sequence": 1})
...     b: int = field(metadata={"sequence": 1})
...     c: list[int] = field(metadata={"sequence": 1})
...
>>> root = Root(a=[1, 2, 3], b=4, c=[6, 7, 8])
>>> print(serializer.render(root))
<Root>
  <a>1</a>
  <b>4</b>
  <c>6</c>
  <a>2</a>
  <c>7</c>
  <a>3</a>
  <c>8</c>
</Root>

```

**Type:** `int | None`

**Default:** `None`

### `tokens`

Specify if the field value is a whitespace concatenated sequence.

```python
>>> @dataclass
... class Root:
...     child: list[int] = field(metadata={"type": "Element", "tokens": True})
...
>>> root = Root([1, 2, 3])
>>> print(serializer.render(root))
<Root>
  <child>1 2 3</child>
</Root>

```

**Type:** `bool`

**Default:** `False`

### `id`

Specify if the field value is an `xs:ID`. The parser and the serializer ignore it, see
[ID References](../data_binding/id_references.md) for how to use it.

**Type:** `bool`

**Default:** `False`

### `idref`

Specify if the field value is an `xs:IDREF`, or an `xs:IDREFS` together with `tokens`.
The parser and the serializer ignore it, see
[ID References](../data_binding/id_references.md) for how to use it.

**Type:** `bool`

**Default:** `False`

### `format`

The field format option for types like datetime, or bytes.

```python
>>> import datetime
>>>
>>> @dataclass
... class Root:
...     base16: bytes = field(metadata={"format": "base16"})
...     base64: bytes = field(metadata={"format": "base64"})
...     date: datetime.date = field(metadata=dict(format="%d/%m/%Y"))
...
>>> root = Root(
...     base16="xsdata".encode(),
...     base64="xsdata".encode(),
...     date=datetime.date(2024, 1, 15)
...  )
>>> print(serializer.render(root))
<Root>
  <base16>787364617461</base16>
  <base64>eHNkYXRh</base64>
  <date>15/01/2024</date>
</Root>

```

**Type:** `str`

**Default:** `None`

### `type`

The type property changes how a field should behave during data binding.

#### Text

Represents a xml value node.

```python
>>> @dataclass
... class Root:
...     value: str = field(metadata={"type": "Text"}, default="abc")
...
>>> print(serializer.render(Root()))
<Root>abc</Root>

```

#### Element

Represents a xml element node.

```python
>>> @dataclass
... class Root:
...     value: str = field(metadata={"type": "Element"}, default="abc")
...
>>> print(serializer.render(Root()))
<Root>
  <value>abc</value>
</Root>

```

#### Attribute

Represents a xml attribute.

```python
>>> @dataclass
... class Root:
...     value: str = field(metadata={"type": "Attribute"}, default="abc")
...
>>> print(serializer.render(Root()))
<Root value="abc"/>

```

#### Elements

Elements type represents repeatable choice elements. It's more commonly referred as
`Compound Fields`.

```python
>>> @dataclass
... class Root:
...     value: list[str | int | bool] = field(
...         metadata={
...             "type": "Elements",
...             "choices": (
...                 {"name": "string", "type": str},
...                 {"name": "integer", "type": int},
...                 {"name": "bool", "type": bool}
...             )
...         }
...     )
...
>>> root = Root(value=[1, True, "a", "b", True])
>>> print(serializer.render(root))
<Root>
  <integer>1</integer>
  <bool>true</bool>
  <string>a</string>
  <string>b</string>
  <bool>true</bool>
</Root>

```

**Choice elements properties**

| Property        | Type | Description                                                        |
| --------------- | ---- | ------------------------------------------------------------------ |
| name            | str  | The local name of the XML/JSON field.                              |
| type            | type | The type hint.                                                     |
| nillable        | bool | Specify if the choice has to be serialized when it has no content. |
| empty_value     | str  | The value of the element when its content is empty.                |
| wildcard        | bool | Wildcard element to match any xml string.                          |
| tokens          | bool | Specify if the choice value is a whitespace concatenated sequence. |
| id              | bool | Specify if the choice value is an `xs:ID`.                         |
| idref           | bool | Specify if the choice value is an `xs:IDREF` or `xs:IDREFS`.       |
| namespace       | str  | The namespace name of the XML element.                             |
| format          | str  | The value format for types like datetime, or bytes.                |
| default         | Any  | Default value.                                                     |
| default_factory | Any  | Default value factory.                                             |

!!! Warning

    A compound field can not contain ambiguous types because it's impossible to infer the
    element from the actual value.

    The xml context will raise an error. The solution is to introduce intermediate
    simple types or subclasses per element. This will resolve xml roundtrips but
    it will not work for certain json roundtrips.

    The value of an untyped choice, e.g. `object`, that looks like the value of another
    choice is parsed as an `AnyElement` or a `DerivedElement`, to keep the element name.

    The serializers raise an error for a value that matches no choice. A wildcard choice
    takes any object, if it allows the namespace of its element.

#### Wildcard

This type represents `xs:any` elements or elements with type `xs:AnyType`.

This type optionally can have a list of acceptable choices similar to compound fields,
otherwise during binding the parsers will try to find a suitable model automatically, if
everything fails, the parser will use the generic `AnyElement`.

Wildcards can have a normal uri namespace or use one of xml schema generics.

- `##any`: element from any namespace is allowed
- `##other`: element from any namespace other than the target namespace
- `##local`: element must come from no namespace
- `##targetNamespace`: element from the target namespace can be present
- `!uri`: element from any namespace other than the given one

An element without a namespace doesn't match `##other` or `!uri`, combine them with
`##local` to allow it, e.g. `##other ##local`.

The target namespace is the one of the schema that declares the field, see
[`target_namespace`](classes.md#target_namespace), and defaults to the namespace of the
parent.

```python
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>>
>>> @dataclass
... class Root:
...     any: object = field(metadata={"type": "Wildcard"})
...
>>> xml = '<Root><child a="b">foo</child></Root>'
>>> parser = XmlParser()
>>> parser.from_string(xml, clazz=Root)
Root(any=AnyElement(qname='child', text='foo', tail=None, children=[], attributes={'a': 'b'}))

```

#### Attributes

This type represents `xs:anyAttribute` elements and can practically absorb any attribute
that it is not defined in the class, but it has to be defined as a dictionary.

Similar to Wildcard, this type can have a normal uri namespace or use one of xml schema
generics.

- `##any`: attributes from any namespace is allowed
- `##other`: attributes from any namespace other than the target namespace
- `##local`: attributes must come from no namespace
- `##targetNamespace`: attributes from the target namespace can be present
- `!uri`: attributes from any namespace other than the given one

An attribute without a namespace doesn't match `##other` or `!uri` either.

```python
>>> @dataclass
... class Root:
...     known: int = field(metadata={"type": "Attribute"})
...     attrs: dict = field(metadata={"type": "Attributes"})
...
>>> xml = '<Root known="1" unknown="2" />'
>>> xml = '<Root known="1" unknown="2" />'
>>> parser.from_string(xml, clazz=Root)
Root(known=1, attrs={'unknown': '2'})

```

#### Ignore

This type will force the binding context to ignore the field. Make sure your field is
declared with `init=False` or with a default value otherwise data binding will fail.

```python
>>> @dataclass
... class Root:
...     index: int = field(default_factory=int, metadata={"type": "Ignore"})
...
>>> print(serializer.render(Root()))
<Root/>

```

### `wrapper`

The element name to wrap a single or a collection of elements or primitives, in order to
avoid having a dedicated wrapper class.

```python
>>> @dataclass
... class Library:
...     books: list[str] = field(
...         metadata={
...             "wrapper": "Books",
...             "name": "Title",
...             "type": "Element",
...         }
...     )
...
>>> obj = Library(
...     books = [
...         "python for beginners",
...         "beautiful xml",
...     ]
... )
>>>
>>> print(serializer.render(obj))
<Library>
  <Books>
    <Title>python for beginners</Title>
    <Title>beautiful xml</Title>
  </Books>
</Library>

```

**Type:** `str | None`

**Default:** `None`

### `mixed`

Specifies whether the field supports mixed content. The flag is indented for `Wildcard`
types and indicates that the parser should attempt to grab any text/tail content from
the xml element.

```python
>>> @dataclass
... class Root:
...     content: object = field(metadata={"type": "Wildcard", "mixed": True})
...
>>> xml = '<Root><p>Paragraph</p> Tail</Root>'
>>> parser.from_string(xml, clazz=Root)
Root(content=[AnyElement(qname='p', text='Paragraph', tail=' Tail', children=[], attributes={})])

```

**Type:** `bool`

**Default:** `False`

### `pattern`

The `xs:pattern` of the schema, translated to a python regular expression. It matches
the whole value and works with [re][] and with the default engine of pydantic.

| XSD             | Python                    |
| --------------- | ------------------------- |
| `[A-Z]{3}`      | `^(?:[A-Z]{3})$`          |
| `[a-z-[aeiou]]` | `^(?:[b-df-hj-np-tv-z])$` |
| `\p{L}+`        | `^(?:[^\W\d_]+)$`         |

It never rejects a valid value, but it can accept a few invalid ones, to keep the
patterns short: `.` also accepts a carriage return, `\w` some rare punctuation and
`\p{L}` some numbers that aren't digits, e.g. `½`.

A pattern that isn't valid in XSD is left out with a warning.

**Type:** `str`

### `process_contents`

Specifies how `Wildcard` fields should behave, when they don't have a predefined list of
choices. If `strict` is enabled, binding context will try to auto-locate a class that
matches the qualified name, of the xml element, before trying using the
[`AnyElement`][xsdata.formats.dataclass.models.generics.AnyElement] generic.

**Type:** `strict | skip`

**Default:** `strict`
