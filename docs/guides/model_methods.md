---
title: Add from_xml, to_xml, from_json and to_json to python dataclasses
description:
  Read and write XML and JSON with methods on your generated dataclasses, like
  Books.from_xml(xml) and books.to_json(), with one small class and xsdata extensions.
---

# Add from_xml and to_json to your models

```python
books = Books.from_xml(xml)
books.to_json()
```

The generated classes are plain [dataclasses][] without methods. With an
[extension](../codegen/config.md#extension-settings) they all get the ones you write,
and keep them when you generate the classes again.

## Write the methods

Save this as `mixin.py`, next to your package:

```python
from typing import Self

from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.parsers import JsonParser, XmlParser
from xsdata.formats.dataclass.serializers import JsonSerializer, XmlSerializer

context = XmlContext()


class ModelMixin:
    @classmethod
    def from_xml(cls, source: str) -> Self:
        return XmlParser(context=context).from_string(source, cls)

    def to_xml(self, ns_map: dict | None = None) -> str:
        return XmlSerializer(context=context).render(self, ns_map)

    @classmethod
    def from_json(cls, source: str) -> Self:
        return JsonParser(context=context).from_string(source, cls)

    def to_json(self) -> str:
        return JsonSerializer(context=context).render(self)
```

All the methods share one `context`. It remembers the fields of each class, so only the
first call has to look them up.

## Generate the classes

Create the configuration:

```console
$ pip install "xsdata[cli,lxml]"
$ xsdata init-config
```

Replace the empty `<Extensions/>` in `.xsdata.xml` with:

```xml
<Extensions>
  <Extension type="class" class=".*" import="mixin.ModelMixin" prepend="false" applyIfDerived="false"/>
</Extensions>
```

```console
$ xsdata generate schema.xsd --package books
```

## Use them

```python
from books import Books

xml = """
<b:books xmlns:b="urn:books">
  <book id="bk001">
    <author>Hightower, Kim</author>
    <title>The First Book</title>
    <genre>Fiction</genre>
    <price>44.95</price>
    <pub_date>2000-10-01</pub_date>
    <review>An amazing story of nothing.</review>
  </book>
</b:books>"""

books = Books.from_xml(xml.strip())
books.book[0].price = 39.95

print(books.to_json())
print(books.to_xml(ns_map={"b": "urn:books"}))

assert Books.from_json(books.to_json()) == books
```

Editors and type checkers know that `Books.from_xml` returns a `Books`.

- To read files, use `from_path` in place of `from_string`. It follows the encoding of
  the document.
- For [pydantic models](https://github.com/tefra/xsdata-pydantic), import the context,
  the parsers and the serializers from `xsdata_pydantic.bindings`.
- To write indented output or skip unknown elements, pass a
  [`SerializerConfig`](../data_binding/basics.md#serializer-config) or a
  [`ParserConfig`](../data_binding/basics.md#parser-config) in the mixin.
- Enumerations don't get the methods.
- To add them to some classes only, change the `class` pattern.
