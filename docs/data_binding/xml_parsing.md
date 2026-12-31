# XML Parsing

```python
>>> from xsdata.formats.dataclass.parsers import XmlParser
...
>>> parser = XmlParser()

```

You can also pass a [config](basics.md#parser-config), and a
[context](basics.md#context) to share with other parsers and serializers.

```python
>>> from xsdata.formats.dataclass.context import XmlContext
>>> from xsdata.formats.dataclass.parsers.config import ParserConfig
...
>>> parser = XmlParser(context=XmlContext(), config=ParserConfig())

```

## Filenames

```python
>>> from tests.fixtures.xsd.books import Books
...
>>> books = parser.parse("tests/fixtures/xsd/books/books.xml", Books)
>>> books.book[0]
BookForm(author='Hightower, Kim', title='The First Book', genre='Fiction', price=44.95, pub_date=XmlDate(2000, 10, 1), review='An amazing story of nothing.', id='bk001', lang='en')

```

## File-like objects

```python
>>> with open("tests/fixtures/xsd/books/books.xml", "rb") as fp:
...     books = parser.parse(fp, Books)

```

Text streams work too, the encoding in their XML declaration is ignored.

## String

```python
>>> from pathlib import Path
...
>>> xml_string = Path("tests/fixtures/xsd/books/books.xml").read_text(encoding="utf-8")
>>> books = parser.from_string(xml_string, Books)

```

The string is already decoded, so the encoding in its XML declaration is ignored.

## Bytes

```python
>>> from pathlib import Path
...
>>> xml_bytes = Path("tests/fixtures/xsd/books/books.xml").read_bytes()
>>> books = parser.from_bytes(xml_bytes, Books)

```

## pathlib.Path

```python
>>> from pathlib import Path
...
>>> file_path = Path("tests/fixtures/xsd/books/books.xml")
>>> books = parser.from_path(file_path, Books)

```

## Element trees

Parse an element or a tree to change the document first, or to pick the element to start
from. The tree has to come from the same library as the
[handler](#alternative-handlers).

With [`lxml`][] and
[`LxmlEventHandler`][xsdata.formats.dataclass.parsers.handlers.LxmlEventHandler]:

```python
>>> from lxml import etree
>>> from tests.fixtures.xsd.books import BookForm
>>> from xsdata.formats.dataclass.parsers.handlers import LxmlEventHandler
...
>>> parser = XmlParser(handler=LxmlEventHandler)
>>> tree = etree.parse("tests/fixtures/xsd/books/books.xml")
>>> parser.parse(tree.find(".//book"), BookForm).title
'The First Book'

```

With [`xml.etree`][xml.etree.ElementTree] and
[`XmlEventHandler`][xsdata.formats.dataclass.parsers.handlers.XmlEventHandler]:

```python
>>> from xml.etree import ElementTree
>>> from xsdata.formats.dataclass.parsers.handlers import XmlEventHandler
...
>>> parser = XmlParser(handler=XmlEventHandler)
>>> tree = ElementTree.parse("tests/fixtures/xsd/books/books.xml")
>>> parser.parse(tree.find(".//book[2]"), BookForm).title
'Becoming Somebody'

```

!!! Warning

    To save memory, the parser empties the elements of a tree while it reads them. If
    you need the tree afterwards, parse a copy: `parser.parse(copy.deepcopy(tree), ...)`.

## Big documents

The parser returns the whole document as one object. To use less memory, read the
records one by one with `iterparse`. Only one record at a time is in memory.

```python
>>> for book in parser.iterparse("tests/fixtures/xsd/books/books.xml", BookForm, "book"):
...     print(book.title)
The First Book
Becoming Somebody

```

- The last argument is the name of the record element, e.g. `{urn:books}book` if it has
  a namespace. Leave it out if the class is generated for that element.
- If no element has that name, you get no records and no error.
- A record with an `xsi:type` can be a
  [`DerivedElement`][xsdata.formats.dataclass.models.generics.DerivedElement], the
  object is its `value`.
- If the XML is broken, `iterparse` raises a `ParserError` when it reaches that part. By
  then your loop may already have handled some records.
- It doesn't work with [XML inclusions](#xml-inclusions).

To validate the records as well, see
[the FAQ](../faq.md#why-are-invalid-documents-parsed-without-errors). To turn them into
tables, see [Big XML files to Parquet](../guides/xml_to_parquet.md).

## Unknown target clazz

It's optimal to provide the target class but completely optional. The parser can scan
all the imported modules to find a matching dataclass.

```python
>>> books = parser.parse("tests/fixtures/xsd/books/books.xml")
>>> type(books)
<class 'tests.fixtures.xsd.books.books.Books'>

```

To change how the parser picks the root class, override `find_root_clazz` in a parser
subclass, e.g. to choose between classes that share the same root element by an
attribute value. The parser calls it once, with the target class or `None`, the root
element qualified name, its attributes, the namespace prefixes and the `xsi:type`.

```python
>>> from tests.fixtures.xsd.books.books import Books
>>>
>>> class BooksParser(XmlParser):
...     def find_root_clazz(self, clazz, qname, attrs, ns_map, xsi_type):
...         if qname == "{urn:books}books":
...             return Books
...         return super().find_root_clazz(clazz, qname, attrs, ns_map, xsi_type)
...
>>> books = BooksParser().parse("tests/fixtures/xsd/books/books.xml")
>>> type(books)
<class 'tests.fixtures.xsd.books.books.Books'>

```

## Capture namespace prefixes

```python
>>> from tests.fixtures.xsd.books.books import Books
>>> ns_map = {}
>>> order = parser.parse("tests/fixtures/xsd/books/books.xml", Books, ns_map=ns_map)
>>> ns_map
{'brk': 'urn:books'}

```

## Alternative handlers

A handler reads the XML source and sends its events to the parser. The default is
[LxmlEventHandler][xsdata.formats.dataclass.parsers.handlers.LxmlEventHandler] if lxml
is installed, otherwise
[XmlEventHandler][xsdata.formats.dataclass.parsers.handlers.XmlEventHandler], which only
needs the standard library.

```python
>>> parser = XmlParser(handler=XmlEventHandler)
>>> books = parser.parse("tests/fixtures/xsd/books/books.xml", Books)
>>> books.book[0].title
'The First Book'

```

|                                                                                                                                                        | `LxmlEventHandler` | `XmlEventHandler`                  |
| ------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------ | ---------------------------------- |
| [`load_dtd`](basics.md#load_dtd), [`resolve_entities`](basics.md#resolve_entities), [`recover`](basics.md#recover), [`huge_tree`](basics.md#huge_tree) | Supported          | Ignored                            |
| Namespace prefixes of trees and [XML inclusions](#xml-inclusions)                                                                                      | Kept               | Replaced with new ones, like `ns0` |
| Multi-byte encodings other than UTF-8 and UTF-16, like Shift_JIS and GB2312                                                                            | Supported          | Raise a `ParserError`              |

You can also extend a handler to customize it.

## Line numbers in errors

When parsing fails, the traceback ends with the line of the element that failed. The
line is a
[note](https://docs.python.org/3/library/exceptions.html#BaseException.add_note) of the
exception, the message stays the same.

```python
>>> from xsdata.exceptions import ParserError
...
>>> try:
...     parser.from_string("<books xmlns='urn:books'>\n  <foo/>\n</books>", Books)
... except ParserError as e:
...     print(e, e.__notes__)
Unknown property {urn:books}books:{urn:books}foo ['line 2']

```

- Conversion warnings don't have a line, unless
  [`fail_on_converter_warnings`](basics.md#fail_on_converter_warnings) turns them into
  errors.
- If a start tag spans several lines, `LxmlEventHandler` gives its last line and
  `XmlEventHandler` its first.
- After line 65,534 `LxmlEventHandler` can be a line off or give none.
- `XmlEventHandler` gives no line for `iterparse`, parsed trees, documents with XML
  inclusions and streams that can't be rewound.

## XML Inclusions

XML Inclusions (XInclude) is a W3C specification that defines a way to include XML
fragments from different sources into a single document.

It's off by default, because an inclusion can read any local file or URL the document
names, see [Security](../security.md#parsing-untrusted-documents). Turn it on with
[`process_xinclude`](basics.md#process_xinclude).

Relative inclusions are looked up next to the document. Set
[`base_url`](basics.md#base_url) when you parse from memory, it has no location.

- A broken or missing file raises a `ParserError`.
- With `LxmlEventHandler` you can add an `xi:fallback` for a missing file, and
  [`resolve_entities`](basics.md#resolve_entities), [`recover`](basics.md#recover) and
  [`huge_tree`](basics.md#huge_tree) count for the included files too.

```python
>>> xml = """<?xml version="1.0" encoding="UTF-8"?>
... <brk:books xmlns:brk="urn:books" xmlns:xi="http://www.w3.org/2001/XInclude">
...   <xi:include href="bk001.xml"/>
...   <xi:include href="bk002.xml"/>
... </brk:books>"""
>>> config = ParserConfig(process_xinclude=True, base_url="tests/fixtures/xsd/books/xinclude/books-xinclude.xml")
>>> parser = XmlParser(config=config)
>>> books = parser.from_string(xml, Books)
>>> print(books.book[1])
BookForm(author='Nagata, Suanne', title='Becoming Somebody', genre='Biography', price=33.95, pub_date=XmlDate(2001, 1, 10), review='A masterpiece of the fine art of gossiping.', id='bk002', lang='en')

```
