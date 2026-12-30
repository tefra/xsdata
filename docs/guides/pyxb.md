---
title: Moving from PyXB to python dataclasses
description:
  PyXB is archived. How to generate dataclasses from the same XML schema with xsdata,
  and what CreateFromDocument, toxml and validation become.
---

# Moving from PyXB

[PyXB](https://github.com/pabigot/pyxb) is archived and its last release is from 2017.
xsdata generates plain python [dataclasses][] from the same schemas.

## Generate the classes

```console
$ # PyXB
$ pyxbgen -u schema.xsd -m books

$ # xsdata
$ pip install "xsdata[cli,lxml]"
$ xsdata generate schema.xsd --package books
```

xsdata uses python names, so `PubDate` becomes `pub_date`. The XML keeps the original
names, see the [conventions](../codegen/config.md) to change them.

## Read, change and write

With PyXB:

```python
import books

doc = books.CreateFromDocument(open("books.xml", "rb").read())
doc.book[0].price = 39.95
xml = doc.toxml("utf-8")
```

With xsdata:

```python
>>> from tests.fixtures.xsd.books import Books
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>> from xsdata.formats.dataclass.serializers import XmlSerializer
...
>>> doc = XmlParser().parse("tests/fixtures/xsd/books/books.xml", Books)
>>> doc.book[0].price = 39.95
>>> xml = XmlSerializer().render(doc, ns_map={"bks": "urn:books"})

```

| PyXB                                    | xsdata                                                                              |
| --------------------------------------- | ----------------------------------------------------------------------------------- |
| `CreateFromDocument(xml)`               | `XmlParser().from_bytes(xml, Books)`                                                |
| `doc.toxml("utf-8")`                    | `XmlSerializer().render(doc).encode()`                                              |
| `BindingDOMSupport.DeclareNamespace()`  | [`ns_map`](../data_binding/xml_serializing.md)                                      |
| `pyxb.binding.datatypes.date`           | [`XmlDate`](../models/types.md), `to_date()` returns a `datetime.date`              |
| `UnrecognizedContentError` when parsing | `ParserError`, see [the FAQ](../faq.md#why-does-parsing-fail-with-unknown-property) |
| `doc.validateBinding()`                 | Validate the XML, see below                                                         |

Create one parser and one serializer and reuse them, they remember the classes they have
seen.

## Validation

PyXB checks a value when you set it, and the whole object when you write it. xsdata
doesn't, it leaves that to other tools:

- A type checker, such as mypy, finds wrong types. A missing required field raises a
  `TypeError` when you create the object.
- `lxml` checks the written XML against the schema:

```python
>>> from lxml import etree
...
>>> schema = etree.XMLSchema(file="tests/fixtures/xsd/books/schema.xsd")
>>> schema.assertValid(etree.fromstring(xml.encode()))

```

`assertValid` raises an error that says what is wrong. Documents you read are not
validated either, see
[how to do it](../faq.md#why-are-invalid-documents-parsed-without-errors).
