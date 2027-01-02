# Fields

The `metadata` of the [dataclasses][] fields tells xsdata how to read and write them.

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
>>> from xsdata.bindings import XmlSerializer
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

The namespace of the XML element or attribute.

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
>>> from xsdata.bindings import XmlParser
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

Write the element with `xsi:nil="true"` when the value is `None`. If the field has the
default `None` and isn't marked as `required`, the element is left out.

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

Always write an attribute, also when it has its default value and
[`ignore_default_attributes`](../data_binding/basics.md#ignore_default_attributes) is
on. A required [nillable](#nillable) element without a value is written with
`xsi:nil="true"`.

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

Fields with the same sequence number are written in turns, one value of each at a time.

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

The value is a list, written as one text with spaces between the items.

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

The field value is an `xs:ID`. The parser and the serializer ignore it, see
[ID References](../data_binding/id_references.md) for how to use it.

**Type:** `bool`

**Default:** `False`

### `idref`

The field value is an `xs:IDREF`, or an `xs:IDREFS` together with `tokens`. The parser
and the serializer ignore it, see [ID References](../data_binding/id_references.md) for
how to use it.

**Type:** `bool`

**Default:** `False`

### `format`

The format of the value, for types like `datetime` and `bytes`.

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

Which part of the XML the field is.

#### Text

The text of the element.

```python
>>> @dataclass
... class Root:
...     value: str = field(metadata={"type": "Text"}, default="abc")
...
>>> print(serializer.render(Root()))
<Root>abc</Root>

```

#### Element

A child element.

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

An attribute.

```python
>>> @dataclass
... class Root:
...     value: str = field(metadata={"type": "Attribute"}, default="abc")
...
>>> print(serializer.render(Root()))
<Root value="abc"/>

```

#### Elements

One field for several elements, in the order of the document. The docs call it a
compound field.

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

| Property        | Type | Description                                                       |
| --------------- | ---- | ----------------------------------------------------------------- |
| name            | str  | The local name of the XML/JSON field.                             |
| type            | type | The type hint.                                                    |
| nillable        | bool | Write the element with `xsi:nil="true"` when the value is `None`. |
| empty_value     | str  | The value of the element when its content is empty.               |
| wildcard        | bool | Match any element.                                                |
| tokens          | bool | The value is a list, written with spaces between the items.       |
| id              | bool | The value is an `xs:ID`.                                          |
| idref           | bool | The value is an `xs:IDREF` or `xs:IDREFS`.                        |
| namespace       | str  | The namespace of the XML element.                                 |
| format          | str  | The format of the value, for types like `datetime` and `bytes`.   |
| default         | Any  | Default value.                                                    |
| default_factory | Any  | Default value factory.                                            |

!!! Warning

    Two choices can't have the same type, the value doesn't say which element it is. The
    context raises an error for them. Give each element its own simple type or subclass.
    XML then keeps the elements, JSON can still mix up some of them.

    The value of an untyped choice, e.g. `object`, that looks like the value of another
    choice is parsed as an `AnyElement` or a `DerivedElement`, to keep the element name.

    The serializers raise an error for a value that matches no choice. A wildcard choice
    takes any object, if it allows the namespace of its element.

#### Wildcard

Any element, for `xs:any` and for elements with the type `xs:anyType`.

The parser looks for a class with the name of the element, and uses the generic
`AnyElement` if there is none. A wildcard can also have `choices`, like a compound
field, they are tried first.

The `namespace` is a normal URI or one of these:

- `##any`: elements of any namespace
- `##other`: elements of any namespace except the target namespace
- `##local`: elements without a namespace
- `##targetNamespace`: elements of the target namespace
- `!uri`: elements of any namespace except this one

An element without a namespace doesn't match `##other` or `!uri`, combine them with
`##local` to allow it, e.g. `##other ##local`.

The target namespace is the one of the schema that declares the field, see
[`target_namespace`](classes.md#target_namespace), and defaults to the namespace of the
parent.

```python
>>> from xsdata.bindings import XmlParser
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

All the attributes that don't have their own field, for `xs:anyAttribute`. The field has
to be a dictionary.

The `namespace` is a normal URI or one of these:

- `##any`: attributes of any namespace
- `##other`: attributes of any namespace except the target namespace
- `##local`: attributes without a namespace
- `##targetNamespace`: attributes of the target namespace
- `!uri`: attributes of any namespace except this one

An attribute without a namespace doesn't match `##other` or `!uri` either.

```python
>>> @dataclass
... class Root:
...     known: int = field(metadata={"type": "Attribute"})
...     attrs: dict = field(metadata={"type": "Attributes"})
...
>>> xml = '<Root known="1" unknown="2" />'
>>> parser.from_string(xml, clazz=Root)
Root(known=1, attrs={'unknown': '2'})

```

#### Ignore

xsdata skips the field. It needs `init=False` or a default value, otherwise the parsers
can't create the object.

```python
>>> @dataclass
... class Root:
...     index: int = field(default_factory=int, metadata={"type": "Ignore"})
...
>>> print(serializer.render(Root()))
<Root/>

```

Add a `name`, a `namespace` or both to skip an element of an XML document. The parser
fails on all the other unknown elements, and the skipped ones aren't written again.

```python
>>> @dataclass
... class Root:
...     known: int = field(metadata={"type": "Element"})
...     big: None = field(default=None, metadata={"type": "Ignore", "name": "big"})
...
>>> parser.from_string("<Root><known>1</known><big><a>2</a></big></Root>", Root)
Root(known=1, big=None)

```

The generator writes these fields for the
[filters](../codegen/config.md#filter-settings) with the action `ignore`.

### `wrapper`

The name of an element around the values, so it doesn't need its own class.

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

Keep the text between the elements too. It's for `Wildcard` fields.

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

How the parser reads the elements of a `Wildcard` field without `choices`. With `strict`
it looks for a class with the name of the element first, with `skip` it always uses the
generic [`AnyElement`][xsdata.formats.dataclass.models.generics.AnyElement].

**Type:** `strict | skip`

**Default:** `strict`
