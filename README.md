# xsData: typed Python classes for your XML

[![Tests](https://github.com/tefra/xsdata/workflows/tests/badge.svg)](https://github.com/tefra/xsdata/actions)
[![Coverage](https://codecov.io/gh/tefra/xsdata/branch/main/graph/badge.svg)](https://codecov.io/gh/tefra/xsdata)
[![PyPI](https://img.shields.io/pypi/v/xsdata.svg)](https://pypi.org/project/xsdata/)
[![Python versions](https://img.shields.io/pypi/pyversions/xsdata.svg)](https://pypi.org/project/xsdata/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/tefra/xsdata/blob/main/LICENSE)

xsData generates Python dataclasses from XML schemas, and reads and writes XML and JSON
with them. You work with typed objects that your editor understands, not with elements
and strings.

It also generates the classes from WSDL and DTD files. Without a schema, it makes them
from your XML or JSON documents.

## Getting started

Install xsdata and generate the classes of a schema, from a file or a URL:

```console
$ pip install "xsdata[cli,lxml]"
$ xsdata generate https://raw.githubusercontent.com/tefra/xsdata/main/tests/fixtures/xsd/books/schema.xsd --package books
```

You get plain dataclasses, shortened here:

```python
@dataclass(kw_only=True)
class BookForm:
    author: str = field(...)
    title: str = field(...)
    genre: str = field(...)
    price: float = field(...)
    pub_date: XmlDate = field(...)
    review: str = field(...)
    id: str | None = field(...)
    lang: str = field(...)
```

Read a document, change it and write it again:

```python
from books import Books
from xsdata.bindings import XmlParser, XmlSerializer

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

books = XmlParser().from_string(xml.strip(), Books)
print(books.book[0].title, books.book[0].price)
# The First Book 44.95

books.book[0].price = 39.95
print(XmlSerializer().render(books, ns_map={"b": "urn:books"}))
```

## What you can do with it

- **Generate** from
  [XML Schema 1.0 and 1.1, WSDL 1.1, DTD](https://xsdata.readthedocs.io/en/latest/codegen/intro/),
  or from
  [XML and JSON samples](https://xsdata.readthedocs.io/en/latest/codegen/samples_modeling/)
- **Convert** XML to [JSON](https://xsdata.readthedocs.io/en/latest/guides/xml_to_json/)
  or [Parquet](https://xsdata.readthedocs.io/en/latest/guides/xml_to_parquet/), also
  from
  [files that don't fit in memory](https://xsdata.readthedocs.io/en/latest/data_binding/xml_parsing/#big-documents)
- **Call**
  [SOAP services](https://xsdata.readthedocs.io/en/latest/codegen/wsdl_modeling/) with
  typed requests and responses
- **Choose** the
  [names, packages and docstrings](https://xsdata.readthedocs.io/en/latest/codegen/config/)
  of the generated code
- **Use** [pydantic](https://github.com/tefra/xsdata-pydantic) or
  [attrs](https://github.com/tefra/xsdata-attrs) in place of dataclasses
- **Add**
  [`Books.from_xml(...)` and `books.to_json()`](https://xsdata.readthedocs.io/en/latest/guides/model_methods/)
  to the models

Coming from [zeep](https://xsdata.readthedocs.io/en/latest/guides/zeep/),
[PyXB](https://xsdata.readthedocs.io/en/latest/guides/pyxb/),
[generateDS](https://xsdata.readthedocs.io/en/latest/guides/generateds/),
[xmltodict](https://xsdata.readthedocs.io/en/latest/guides/xmltodict/) or
[lxml.objectify](https://xsdata.readthedocs.io/en/latest/guides/lxml_objectify/)? There
is a guide for each.

## Tested with real standards

Every commit is checked against the
[W3C XML Schema 1.1 test suite](https://github.com/tefra/xsdata-w3c-tests) and against
[real-world standards](https://xsdata.readthedocs.io/en/latest/samples/) like NeTEx,
SIRI, UBL, HL7 CDA, AUTOSAR and BPMN.

## Sponsoring

If your company depends on xsData, please consider
[sponsoring it](https://github.com/sponsors/tefra).

## About 27.1

Closes the known gaps in reading, writing and generating code, and it's faster.

Upgrading? The [guide](https://xsdata.readthedocs.io/en/latest/guides/upgrade/) has the
steps and the changes you may notice.
