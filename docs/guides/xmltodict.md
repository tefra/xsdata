---
title: Moving from xmltodict to typed python dataclasses
description:
  Replace the dictionaries of xmltodict with dataclasses made from your schema or your
  XML files, with real types, and lists that are always lists.
---

# Moving from xmltodict

[xmltodict](https://github.com/martinblech/xmltodict) turns XML into dictionaries of
strings. xsdata generates [dataclasses][] and fills them in, so your editor knows the
fields, a price is a number, and a list is a list also when it has one item.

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

With xmltodict:

```python
import xmltodict

with open("books.xml", "rb") as file:
    doc = xmltodict.parse(file)

books = doc["brk:books"]["book"]
if not isinstance(books, list):
    books = [books]

for book in books:
    print(book["@id"], float(book["price"]))
```

With xsdata:

```python
>>> from tests.fixtures.xsd.books import Books
>>> from xsdata.formats.dataclass.parsers import XmlParser
...
>>> doc = XmlParser().parse("tests/fixtures/xsd/books/books.xml", Books)
>>> for book in doc.book:
...     print(book.id, book.price)
bk001 44.95
bk002 33.95

```

The names have no `@` or namespace prefix, so the code still works when a document uses
another prefix.

## Change and write

```python
>>> from xsdata.formats.dataclass.serializers import XmlSerializer
>>> from xsdata.formats.dataclass.serializers.config import SerializerConfig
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

| xmltodict                        | xsdata                                                            |
| -------------------------------- | ----------------------------------------------------------------- |
| `parse(xml)`                     | `XmlParser().from_string(xml, Books)`                             |
| `unparse(doc, pretty=True)`      | `XmlSerializer(config=SerializerConfig(indent="  ")).render(doc)` |
| `book["@id"]`                    | `book.id`                                                         |
| `force_list=("book",)`           | Not needed                                                        |
| `item_depth` and `item_callback` | [`iterparse`](../data_binding/xml_parsing.md#big-documents)       |
| `json.dumps(parse(xml))`         | [Convert XML to JSON](xml_to_json.md)                             |
| A plain dictionary               | [`DictEncoder().encode(doc)`](../data_binding/dict_encoding.md)   |

## What behaves differently

- An element that the class doesn't have raises a `ParserError`. To skip it, turn off
  [`fail_on_unknown_properties`](../data_binding/basics.md#fail_on_unknown_properties).
- xmltodict groups elements by name, so `<a/><b/><a/>` is written back as
  `<a/><a/><b/>`. xsdata keeps the order of the document if you generate the classes
  with [`--compound-fields`](../codegen/config.md#compoundfields).
