---
title: Moving from generateDS to python dataclasses
description:
  Generate short, typed dataclasses from an XML schema with xsdata, and what the parse,
  export and subclass features of generateDS become.
---

# Moving from generateDS

[generateDS](http://www.davekuhlman.org/generateDS.html) writes the code to read and
write XML into every class. xsdata generates plain [dataclasses][] with type hints, and
one parser and serializer for all of them. For the small books schema of this page
that's about 100 lines instead of 1,500.

## Generate the classes

```console
$ # generateDS
$ generateDS -o books.py schema.xsd

$ # xsdata
$ pip install "xsdata[cli,lxml]"
$ xsdata generate schema.xsd --package books
```

## Read, change and write

With generateDS:

```python
import sys
import books

doc = books.parse("books.xml", silence=True)
doc.get_book()[0].set_price(39.95)
doc.export(sys.stdout, 0, name_="books", namespacedef_='xmlns:brk="urn:books"')
```

With xsdata:

```python
>>> import sys
>>> from tests.fixtures.xsd.books import Books
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>> from xsdata.formats.dataclass.serializers import XmlSerializer
>>> from xsdata.formats.dataclass.serializers.config import SerializerConfig
...
>>> doc = XmlParser().parse("tests/fixtures/xsd/books/books.xml", Books)
>>> del doc.book[1:]
>>> doc.book[0].price = 39.95
...
>>> serializer = XmlSerializer(config=SerializerConfig(indent="  "))
>>> serializer.write(sys.stdout, doc, ns_map={"brk": "urn:books"})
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

| generateDS                     | xsdata                                                                 |
| ------------------------------ | ---------------------------------------------------------------------- |
| `parse("books.xml")`           | `XmlParser().parse("books.xml", Books)`                                |
| `parseString(xml)`             | `XmlParser().from_bytes(xml, Books)`                                   |
| `doc.export(file, 0)`          | `XmlSerializer().write(file, doc)`                                     |
| `get_price()`, `set_price()`   | `price`                                                                |
| `datetime.date`                | [`XmlDate`](../models/types.md), `to_date()` returns a `datetime.date` |
| Subclass files, made with `-s` | [Extensions](../codegen/config.md#extension-settings)                  |

## What behaves differently

- An element that isn't in the schema raises a `ParserError`. generateDS skips it, and
  so does xsdata with
  [`fail_on_unknown_properties`](../data_binding/basics.md#fail_on_unknown_properties)
  off.
- The namespaces are written for you, `ns_map` only picks the prefixes.
- Values aren't checked when you write them. Use a type checker, and
  [lxml](../faq.md#why-are-invalid-documents-parsed-without-errors) to validate the XML.
