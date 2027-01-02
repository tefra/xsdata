---
title: Moving from lxml.objectify to typed python dataclasses
description:
  Replace lxml.objectify with dataclasses made from your schema or your XML files, with
  fixed types and fields that your editor knows.
---

# Moving from lxml.objectify

[lxml.objectify](https://lxml.de/objectify.html) reads XML as python objects and guesses
the type of each value from its text. xsdata generates [dataclasses][] from your schema
or your XML files, so each field has one type, and your editor and mypy know it.

## Generate the classes

From a schema:

```console
$ pip install "xsdata[cli,lxml]"
$ xsdata generate schema.xsd --package books
```

Without a schema, use a folder with a few of your XML files:

```console
$ xsdata generate samples/ --package books
```

xsdata only knows what is in the [samples](../codegen/samples_modeling.md). Include a
file with two or more items for each list, and files with the optional elements.

## Read

With lxml.objectify:

```python
from lxml import objectify

doc = objectify.parse("books.xml").getroot()
for book in doc["{}book"]:
    print(book.get("id"), book.price)
```

With xsdata:

```python
>>> from tests.fixtures.xsd.books import Books
>>> from xsdata.bindings import XmlParser
...
>>> doc = XmlParser().parse("tests/fixtures/xsd/books/books.xml", Books)
>>> for book in doc.book:
...     print(book.id, book.price)
bk001 44.95
bk002 33.95

```

Attributes are fields too, and you don't need the namespace: `"{}book"` is there because
`book` has none and its parent does.

## Types

| In the XML                   | lxml.objectify      | xsdata, with the type in the schema  |
| ---------------------------- | ------------------- | ------------------------------------ |
| `<code>007</code>`           | `7`                 | `"007"` for `xs:string`              |
| `<total>1.10</total>`        | `1.1`, a float      | `Decimal("1.10")` for `xs:decimal`   |
| `<date>2000-10-01</date>`    | `"2000-10-01"`      | `XmlDate(2000, 10, 1)` for `xs:date` |
| `<name>true</name>`          | `True`              | `"true"` for `xs:string`             |
| An optional element, missing | An `AttributeError` | `None`                               |
| A list without items         | An `AttributeError` | `[]`                                 |

## Change and write

```python
>>> from xsdata.bindings import SerializerConfig, XmlSerializer
...
>>> del doc.book[1:]
>>> doc.book[0].price = 39.95
...
>>> serializer = XmlSerializer(config=SerializerConfig(indent="  "))
>>> print(serializer.render(doc, ns_map={"brk": "urn:books"}))
<?xml version="1.0" encoding="UTF-8"?>
<brk:books xmlns:brk="urn:books">
  <book id="bk001" lang="en">
    <author>Hightower, Kim</author>
    <title>The First Book</title>
    <genre>Fiction</genre>
    <price>39.95</price>
    <pub_date>2000-10-01</pub_date>
    <review>An amazing story of nothing.</review>
  </book>
</brk:books>

```

| lxml.objectify                                      | xsdata                                                                      |
| --------------------------------------------------- | --------------------------------------------------------------------------- |
| `objectify.fromstring(xml)`                         | `XmlParser().from_bytes(xml, Books)`                                        |
| `etree.tostring(doc)`                               | `XmlSerializer().render(doc).encode()`                                      |
| `book.get("id")`                                    | `book.id`                                                                   |
| `doc["{}book"].title`, of the first book            | `doc.book[0].title`                                                         |
| `book.price`, for `<price currency="EUR">5</price>` | `book.price.value`                                                          |
| `objectify.E.book(...)`                             | `BookForm(...)`                                                             |
| `objectify.deannotate(doc)`                         | Not needed                                                                  |
| `doc.xpath(...)`                                    | [Write to an lxml tree](../data_binding/tree_serializing.md) first          |
| `objectify.makeparser(schema=...)`                  | [Validate first](../faq.md#why-are-invalid-documents-parsed-without-errors) |

## Move one part at a time

The parser also reads an objectify element, so the rest of your code can stay as it is:

```python
>>> from copy import deepcopy
>>> from lxml import objectify
>>> from tests.fixtures.xsd.books import BookForm
...
>>> root = objectify.parse("tests/fixtures/xsd/books/books.xml").getroot()
>>> book = XmlParser().parse(deepcopy(root["{}book"][0]), BookForm)
>>> book.title
'The First Book'

```

The parser empties the element it reads. Without the copy, the book would be missing
when you write the objectify document.

## What behaves differently

- An element that the class doesn't have raises a `ParserError`, and so does a missing
  required element. To skip unknown elements, turn off
  [`fail_on_unknown_properties`](../data_binding/basics.md#fail_on_unknown_properties).
- Comments, and attributes that the class doesn't have, are not kept when you write the
  document back. Pass [`ns_map`](../data_binding/xml_serializing.md) to keep the
  prefixes.
- Elements are written in the order of the schema. If different elements can repeat in
  any order, generate the classes with
  [`--compound-fields`](../codegen/config.md#compoundfields) to keep it.
