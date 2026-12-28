[![image](https://github.com/tefra/xsdata/raw/main/docs/logo.svg)](https://xsdata.readthedocs.io/)

# Naive XML Bindings for python

[![image](https://github.com/tefra/xsdata/workflows/tests/badge.svg)](https://github.com/tefra/xsdata/actions)
[![image](https://readthedocs.org/projects/xsdata/badge)](https://xsdata.readthedocs.io/)
[![image](https://codecov.io/gh/tefra/xsdata/branch/main/graph/badge.svg)](https://codecov.io/gh/tefra/xsdata)
[![image](https://www.codefactor.io/repository/github/tefra/xsdata/badge)](https://www.codefactor.io/repository/github/tefra/xsdata)
[![image](https://img.shields.io/pypi/pyversions/xsdata.svg)](https://pypi.org/pypi/xsdata/)
[![image](https://img.shields.io/pypi/v/xsdata.svg)](https://pypi.org/pypi/xsdata/)

---

xsData is a complete data binding library for python allowing developers to access and
use XML and JSON documents as simple objects rather than using DOM.

The code generator supports XML schemas, DTD, WSDL definitions, XML & JSON documents. It
produces simple dataclasses with type hints and simple binding metadata.

The included XML and JSON parser/serializer are highly optimized and adaptable, with
multiple handlers and configuration properties.

xsData puts correctness first. Every commit is checked against the
[W3C XML Schema 1.1 test suite](https://github.com/tefra/xsdata-w3c-tests) and against
real-world standards like NeTEx, UBL and AUTOSAR in the
[samples](https://github.com/tefra/xsdata-samples) repository.

## Getting started

```console
$ # Install all dependencies
$ pip install xsdata[cli,lxml,soap]
```

```console
$ # Generate models
$ xsdata generate tests/fixtures/books/schema.xsd --package tests.fixtures.books
```

```python
>>> from tests.fixtures.books import Books
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>>
>>> parser = XmlParser()
>>> books = parser.parse("tests/fixtures/books/books.xml", Books)
>>> books.book[0]
BookForm(author='Hightower, Kim', title='The First Book', genre='Fiction', price=44.95, pub_date=XmlDate(2000, 10, 1), review='An amazing story of nothing.', id='bk001', lang='en')
```

Check the [documentation](https://xsdata.readthedocs.io) for more ✨✨✨

## Features

**Code Generator**

- XML Schemas 1.0 & 1.1
- WSDL 1.1 definitions with SOAP 1.1 and 1.2 bindings
- DTD external definitions
- Directly from XML and JSON Documents
- Extensive configuration to customize output
- Pluggable code writer for custom output formats

**Default Output**

- Pure python dataclasses with metadata
- Type hints with support for forward references and unions
- Enumerations and inner classes
- Support namespace qualified elements and attributes

**Data Binding**

- XML and JSON parser, serializer
- PyCode serializer
- Handlers and Writers based on lxml and native xml python
- Support wildcard elements and attributes
- Support xinclude statements and unknown properties
- Customize behaviour through config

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
