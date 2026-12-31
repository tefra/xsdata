# XML Serializing

```python
>>> from xsdata.formats.dataclass.context import XmlContext
>>> from xsdata.formats.dataclass.serializers import XmlSerializer
>>> from xsdata.formats.dataclass.serializers.config import SerializerConfig

>>> config = SerializerConfig(indent="  ")
>>> context = XmlContext()
>>> serializer = XmlSerializer(context=context, config=config)

```

## Return as string

```python
>>> from tests.fixtures.xsd.books import Books, BookForm
...
>>> books = Books(
...     book=[
...         BookForm(
...             id="bk001",
...             author="Hightower, Kim",
...             title="The First Book",
...             genre="Fiction",
...             price=44.95,
...             pub_date="2000-10-01",
...             review="An amazing story of nothing.",
...         )
...     ]
... )
...
>>> print(serializer.render(books))
<?xml version="1.0" encoding="UTF-8"?>
<ns0:books xmlns:ns0="urn:books">
  <book id="bk001" lang="en">
    <author>Hightower, Kim</author>
    <title>The First Book</title>
    <genre>Fiction</genre>
    <price>44.95</price>
    <pub_date>2000-10-01</pub_date>
    <review>An amazing story of nothing.</review>
  </book>
</ns0:books>

```

## Write to file-like objects

Open the file with the encoding of the [serializer config](basics.md#encoding),
otherwise some systems use another one and characters like `«` are corrupted.

```python
>>> from pathlib import Path
...
>>> path = Path("output.xml")
>>> with path.open("w", encoding="utf-8") as fp:
...     serializer.write(fp, books)
...
>>> print(path.read_text())
<?xml version="1.0" encoding="UTF-8"?>
<ns0:books xmlns:ns0="urn:books">
  <book id="bk001" lang="en">
    <author>Hightower, Kim</author>
    <title>The First Book</title>
    <genre>Fiction</genre>
    <price>44.95</price>
    <pub_date>2000-10-01</pub_date>
    <review>An amazing story of nothing.</review>
  </book>
</ns0:books>

>>> path.unlink()

```

## Custom namespace prefixes

```python
>>> print(serializer.render(books, ns_map={"bk": "urn:books"}))
<?xml version="1.0" encoding="UTF-8"?>
<bk:books xmlns:bk="urn:books">
  <book id="bk001" lang="en">
    <author>Hightower, Kim</author>
    <title>The First Book</title>
    <genre>Fiction</genre>
    <price>44.95</price>
    <pub_date>2000-10-01</pub_date>
    <review>An amazing story of nothing.</review>
  </book>
</bk:books>

```

Namespaces that are not in the `ns_map` get a generated prefix, like `ns0`, on every
element that needs it. Add all of them to declare each one once, on the root element.

To write a document with its original prefixes, capture them while parsing.

```python
>>> from xsdata.formats.dataclass.parsers import XmlParser
...
>>> ns_map = {}
>>> parsed = XmlParser().parse("tests/fixtures/xsd/books/books.xml", Books, ns_map=ns_map)
>>> ns_map
{'brk': 'urn:books'}
>>> print(serializer.render(parsed, ns_map=ns_map).splitlines()[1])
<brk:books xmlns:brk="urn:books">

```

## Default namespace

```python
>>> print(serializer.render(books, ns_map={None: "urn:books"}))
<?xml version="1.0" encoding="UTF-8"?>
<books xmlns="urn:books">
  <book xmlns="" id="bk001" lang="en">
    <author>Hightower, Kim</author>
    <title>The First Book</title>
    <genre>Fiction</genre>
    <price>44.95</price>
    <pub_date>2000-10-01</pub_date>
    <review>An amazing story of nothing.</review>
  </book>
</books>

```

## Skip attributes with default values

If an attribute has a default or fixed value in the schema, a document without it means
the same as one with that value. The parser gives you the default in both cases, and the
serializer always writes it. A document you parse and write again can get attributes it
didn't have, but its meaning stays the same.

```python
>>> from dataclasses import dataclass, field
...
>>> @dataclass
... class Note:
...     locked: bool = field(default=False, metadata={"type": "Attribute"})
...
>>> note = XmlParser().from_string("<Note/>", Note)
>>> note.locked
False
>>> print(serializer.render(note))
<?xml version="1.0" encoding="UTF-8"?>
<Note locked="false"/>

```

Use `ignore_default_attributes` to leave out all the optional attributes that have their
default value, also the ones that were in the document.

```python
>>> from xsdata.formats.dataclass.serializers.config import SerializerConfig
...
>>> serializer = XmlSerializer(config=SerializerConfig(
...     indent="  ",
...     xml_declaration=False,
...     ignore_default_attributes=True,
...     schema_location="urn books.xsd",
...     no_namespace_schema_location=None,
... ))
>>> print(serializer.render(books))
<ns0:books xmlns:ns0="urn:books" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="urn books.xsd">
  <book id="bk001">
    <author>Hightower, Kim</author>
    <title>The First Book</title>
    <genre>Fiction</genre>
    <price>44.95</price>
    <pub_date>2000-10-01</pub_date>
    <review>An amazing story of nothing.</review>
  </book>
</ns0:books>

```

## Alternative writers

There are two writers based on lxml and native python that may vary in performance in
some cases. Their output is the same, except with indentation enabled: inside mixed
content, lxml replaces whitespace-only text with the indentation and the native writer
keeps it.

XML doesn't allow most control characters, such as `\x02`. The lxml writer raises an
error for them, the native writer doesn't check and writes an invalid document.

!!! Hint

    If you installed xsdata with lxml the default writer is set to
    [`LxmlEventWriter`][xsdata.formats.dataclass.serializers.writers.LxmlEventWriter] otherwise
    [`XmlEventWriter`][xsdata.formats.dataclass.serializers.writers.XmlEventWriter] will be used.

```python

>>> from xsdata.formats.dataclass.serializers.writers import XmlEventWriter
>>> from xsdata.formats.dataclass.serializers.writers import LxmlEventWriter
...
>>> serializer = XmlSerializer(config=config, writer=XmlEventWriter)
>>> serializer = XmlSerializer(config=config, writer=LxmlEventWriter)

```

## Write large documents

The [`LxmlEventWriter`][xsdata.formats.dataclass.serializers.writers.LxmlEventWriter]
builds the whole tree in memory before it writes anything. The
[`XmlEventWriter`][xsdata.formats.dataclass.serializers.writers.XmlEventWriter] writes
each element as soon as it's ready, so its memory use stays flat however big the
document gets.

To write a document that doesn't fit in memory, use the `XmlEventWriter` and fill the
repeated fields with generators. The serializer consumes each generator once, while
writing.

```python
>>> import sys
...
>>> def generate_books():
...     for index in range(1, 3):
...         yield BookForm(
...             id=f"bk00{index}",
...             author="Hightower, Kim",
...             title=f"Book {index}",
...             genre="Fiction",
...             price=44.95,
...             pub_date="2000-10-01",
...             review="An amazing story of nothing.",
...         )
...
>>> serializer = XmlSerializer(config=config, writer=XmlEventWriter)
>>> serializer.write(sys.stdout, Books(book=generate_books()))
<?xml version="1.0" encoding="UTF-8"?>
<ns0:books xmlns:ns0="urn:books">
  <book id="bk001" lang="en">
    <author>Hightower, Kim</author>
    <title>Book 1</title>
    <genre>Fiction</genre>
    <price>44.95</price>
    <pub_date>2000-10-01</pub_date>
    <review>An amazing story of nothing.</review>
  </book>
  <book id="bk002" lang="en">
    <author>Hightower, Kim</author>
    <title>Book 2</title>
    <genre>Fiction</genre>
    <price>44.95</price>
    <pub_date>2000-10-01</pub_date>
    <review>An amazing story of nothing.</review>
  </book>
</ns0:books>

```

!!! Hint

    Type checkers reject a generator on these fields, because they are annotated as
    `list`, or `Sequence` with `--generic-collections`. The serializer accepts any
    iterable at runtime, so silence the checker at the call site.

## Working with wildcards

One of the xml schema traits is to support any extensions with wildcards.

```xml
    <xs:complexType name="MetadataType" mixed="false">
        <xs:sequence>
            <xs:any namespace="##any" minOccurs="0" maxOccurs="unbounded"/>
        </xs:sequence>
        <xs:anyAttribute namespace="##other" processContents="lax"/>
    </xs:complexType>
```

The generator will roughly create this class for you.

```python
>>> from dataclasses import dataclass
>>> from dataclasses import field
...
>>> @dataclass
... class MetadataType:
...     any_element: list[object] = field(
...         default_factory=list,
...         metadata={
...              "type": "Wildcard",
...              "namespace": "##any",
...          }
...     )
...     other_attributes: dict[str, str] = field(
...          default_factory=dict,
...          metadata={
...              "type": "Attributes",
...              "namespace": "##other",
...          }
...      )

```

### Generics

xsdata comes with two generic models that are used during parsing and you can also use
to generate any custom xml element.

- [`AnyElement`][xsdata.formats.dataclass.models.generics.AnyElement]: Used to represent
  any xml structure, resembles a DOM Element
- [`DerivedElement`][xsdata.formats.dataclass.models.generics.DerivedElement]: Wrapper
  for type substitution elements eg `<b xsi:type="a">...</b>`

```python
>>> from xsdata.formats.dataclass.models.generics import AnyElement
>>> from xsdata.formats.dataclass.models.generics import DerivedElement
...
>>> obj = MetadataType(
...     any_element=[
...         AnyElement(
...             qname="bar",
...             children=[
...                 AnyElement(qname="first", text="1st", attributes={"a": "1"}),
...                 AnyElement(qname="second", text="2nd", attributes={"b": "2"}),
...                 AnyElement(qname="{http://xsdata}third", text="2nd", attributes={"b": "2"}),
...                 DerivedElement(
...                     qname="fourth",
...                     value=MetadataType(other_attributes={"c": "3"})
...                 )
...             ]
...         )
...     ]
... )
>>> print(serializer.render(obj))
<?xml version="1.0" encoding="UTF-8"?>
<MetadataType>
  <bar>
    <first a="1">1st</first>
    <second b="2">2nd</second>
    <ns0:third xmlns:ns0="http://xsdata" b="2">2nd</ns0:third>
    <fourth xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" c="3" xsi:type="MetadataType"/>
  </bar>
</MetadataType>

```

The `xsi:type` of a simple value depends on the value. Set the `type` to choose another
one.

```python
>>> number = DerivedElement(qname="a", value=5, type="{http://www.w3.org/2001/XMLSchema}long")
>>> print(serializer.render(MetadataType(any_element=[number])))
<?xml version="1.0" encoding="UTF-8"?>
<MetadataType>
  <a xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:type="xs:long">5</a>
</MetadataType>

```

Use a `DerivedElement` for the root as well, to give it another name than its class.

```python
>>> print(serializer.render(DerivedElement(qname="{urn:books}library", value=books)))
<?xml version="1.0" encoding="UTF-8"?>
<ns0:library xmlns:ns0="urn:books" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:type="ns0:books">
  <book id="bk001" lang="en">
    <author>Hightower, Kim</author>
    <title>The First Book</title>
    <genre>Fiction</genre>
    <price>44.95</price>
    <pub_date>2000-10-01</pub_date>
    <review>An amazing story of nothing.</review>
  </book>
</ns0:library>

```

### Raw XML

A string in a wildcard field is written as escaped text. To insert XML you already have
as a string, parse it into an `AnyElement` first. Comments and processing instructions
are dropped.

```python
>>> from xsdata.formats.dataclass.parsers.tree import TreeParser
...
>>> element = TreeParser().from_string('<foo a="1"><bar>text</bar></foo>')
>>> print(serializer.render(MetadataType(any_element=[element])))
<?xml version="1.0" encoding="UTF-8"?>
<MetadataType>
  <foo a="1">
    <bar>text</bar>
  </foo>
</MetadataType>

```

### Mixed content

For mixed content with known choices you can skip wrapping your instances with a generic
model. During data binding xsdata will try first to match one of the qualified choices.

```python
>>> @dataclass
... class Beta:
...     class Meta:
...         name = "beta"
...
>>> @dataclass
... class Alpha:
...     class Meta:
...         name = "alpha"
...
>>> @dataclass
... class Doc:
...     class Meta:
...         name = "doc"
...
...     content: list[object] = field(
...         default_factory=list,
...         metadata={
...             "type": "Wildcard",
...             "namespace": "##any",
...             "mixed": True,
...             "choices": (
...                 {
...                     "name": "a",
...                     "type": Alpha,
...                     "namespace": "",
...                 },
...                 {
...                     "name": "b",
...                     "type": Beta,
...                     "namespace": "",
...                 },
...             ),
...         }
...     )
...
>>> obj = Doc(
...     content=[
...         Alpha(),
...         Beta(),
...     ]
... )
...
>>> print(serializer.render(obj))
<?xml version="1.0" encoding="UTF-8"?>
<doc>
  <a/>
  <b/>
</doc>

```

Plain strings in the list are text, written in the order they appear. Indentation only
adds whitespace where there's no text, so the text stays the same.

```python
>>> obj = Doc(content=["Hello ", Alpha(), " world", Beta()])
>>> print(serializer.render(obj))
<?xml version="1.0" encoding="UTF-8"?>
<doc>Hello <a/> world<b/>
</doc>

```
