---
title: Convert XML to JSON in python with a schema
description:
  Convert XML to JSON and back with python. The schema decides the types, so numbers,
  booleans and lists are right, also when a list has one item.
---

# Convert XML to JSON

XML has no types, so a converter that only sees the document can't know if `44.95` is a
number, or if one `<book>` is a list. xsdata takes that from the schema.

```console
$ pip install "xsdata[cli,lxml]"
$ xsdata generate schema.xsd --package books
```

No schema? [Generate the classes from sample files](../codegen/samples_modeling.md).

## XML to JSON

```python
>>> from tests.fixtures.xsd.books import Books
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>> from xsdata.formats.dataclass.serializers import JsonSerializer
>>> from xsdata.formats.dataclass.serializers.config import SerializerConfig
...
>>> xml = """
... <b:books xmlns:b="urn:books">
...   <book id="bk001">
...     <author>Hightower, Kim</author>
...     <title>The First Book</title>
...     <genre>Fiction</genre>
...     <price>44.95</price>
...     <pub_date>2000-10-01</pub_date>
...     <review>An amazing story of nothing.</review>
...   </book>
... </b:books>"""
>>> books = XmlParser().from_string(xml.strip(), Books)
>>> json_text = JsonSerializer(config=SerializerConfig(indent="  ")).render(books)
>>> print(json_text)
{
  "book": [
    {
      "author": "Hightower, Kim",
      "title": "The First Book",
      "genre": "Fiction",
      "price": 44.95,
      "pub_date": "2000-10-01",
      "review": "An amazing story of nothing.",
      "id": "bk001",
      "lang": "en"
    }
  ]
}

```

| Schema                         | JSON                                    |
| ------------------------------ | --------------------------------------- |
| `xs:int`, `xs:integer`         | Number                                  |
| `xs:float`, `xs:double`        | Number                                  |
| `xs:decimal`                   | String, `"2.50"`, so no digits are lost |
| `xs:boolean`                   | `true` or `false`                       |
| `xs:date`, `xs:dateTime`       | String, as in the XML                   |
| `maxOccurs` above 1, `xs:list` | List, also with one item                |
| Optional and missing           | `null`                                  |

- Attributes and elements are both plain keys. The name of the root element and the
  namespaces aren't in the JSON, they are in the classes.
- To leave out the `null` values, use
  [`DictFactory.FILTER_NONE`](../data_binding/json_serializing.md#custom-dict-factory).

## JSON to XML

The same classes read the JSON and write the XML.

```python
>>> from xsdata.formats.dataclass.parsers import JsonParser
>>> from xsdata.formats.dataclass.serializers import XmlSerializer
...
>>> same = JsonParser().from_string(json_text, Books)
>>> same == books
True
>>> xml = XmlSerializer().render(same, ns_map={"b": "urn:books"})

```

## Big files to JSON Lines

`iterparse` reads one record at a time, so the memory stays low. Write each one on its
own line:

```python
from books import BookForm
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.serializers import JsonSerializer

serializer = JsonSerializer()
with open("books.jsonl", "w") as file:
    for book in XmlParser().iterparse("books.xml", BookForm, "book"):
        serializer.write(file, book)
        file.write("\n")
```
