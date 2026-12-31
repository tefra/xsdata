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
[generateDS](https://xsdata.readthedocs.io/en/latest/guides/generateds/) or
[xmltodict](https://xsdata.readthedocs.io/en/latest/guides/xmltodict/)? There is a guide
for each.

## Fast is nice, correct is better

Every commit is checked against the
[W3C XML Schema 1.1 test suite](https://github.com/tefra/xsdata-w3c-tests) and against
[real-world standards](https://xsdata.readthedocs.io/en/latest/samples/) like NeTEx,
SIRI, UBL, HL7 CDA, AUTOSAR and BPMN.

## Sponsoring

If your company depends on xsData, please consider
[sponsoring it](https://github.com/sponsors/tefra).

## Changelog: 26.12 (2026-12-13)

**Security**

- Refuse to write downloaded schemas outside the output directory
  ([#1258](https://github.com/tefra/xsdata/pull/1258))
- Validate module and type names in generated imports
  ([#1258](https://github.com/tefra/xsdata/pull/1258))
- Reject invalid XML attribute names in the serializer
  ([#1258](https://github.com/tefra/xsdata/pull/1258))
- Limit XML element depth to 256 in the native parser
  ([GHSA-g7h9-vrv6-3pxw](https://github.com/tefra/xsdata/security/advisories/GHSA-g7h9-vrv6-3pxw))

**Fixes**

- Reject signs and whitespace in fixed-width date/time fields
  ([#1257](https://github.com/tefra/xsdata/pull/1257))
- Split choice branches only below the shared choice
  ([#1216](https://github.com/tefra/xsdata/pull/1216))
- Pass child tails only to mixed content parents
  ([#1260](https://github.com/tefra/xsdata/pull/1260))
- Move partial escapes to the next wrapped line
  ([#1253](https://github.com/tefra/xsdata/pull/1253))
- Serialize float subclasses as numeric literals
  ([#1254](https://github.com/tefra/xsdata/pull/1254))
- Match primitive subclasses to their base type in compound fields
  ([#1261](https://github.com/tefra/xsdata/pull/1261))
- Require ASCII digits in the year and fractional seconds
  ([#1262](https://github.com/tefra/xsdata/pull/1262))
- Reject timezone offsets outside -14:00..+14:00
  ([#1264](https://github.com/tefra/xsdata/pull/1264))
- Require ASCII digits and a dot in xs:duration
  ([#1265](https://github.com/tefra/xsdata/pull/1265))
- Reject an empty fraction and strip whitespace around xs:duration values
  ([#1267](https://github.com/tefra/xsdata/pull/1267))
