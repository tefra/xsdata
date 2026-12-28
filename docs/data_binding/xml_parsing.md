# XML Parsing

```python
>>> from xsdata.formats.dataclass.context import XmlContext
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>> from xsdata.formats.dataclass.parsers.config import ParserConfig

>>> config = ParserConfig()
>>> context = XmlContext()
>>> parser = XmlParser(context=context, config=config)
>>> parser = XmlParser()

```

## Filenames

```python
>>> from tests.fixtures.books import Books
...
>>> books = parser.parse("tests/fixtures/books/books.xml", Books)
>>> books.book[0]
BookForm(author='Hightower, Kim', title='The First Book', genre='Fiction', price=44.95, pub_date=XmlDate(2000, 10, 1), review='An amazing story of nothing.', id='bk001', lang='en')

```

## File-like objects

```python
>>> with open("tests/fixtures/books/books.xml", "rb") as fp:
...     books = parser.parse(fp, Books)
>>> books.book[0].title
'The First Book'

```

## String

```python
>>> from pathlib import Path
>>>
>>> xml_string = Path("tests/fixtures/books/books.xml").read_text()
>>> books = parser.from_string(xml_string, Books)
>>> books.book[0].title
'The First Book'

```

The string is already decoded, so the encoding in its XML declaration is ignored.

## Bytes

```python
>>> xml_bytes = Path("tests/fixtures/books/books.xml").read_bytes()
>>> books = parser.from_bytes(xml_bytes, Books)
>>> books.book[0].title
'The First Book'

```

## pathlib.Path

```python
>>> file_path = Path("tests/fixtures/books/books.xml")
>>> books = parser.from_path(file_path, Books)
>>> books.book[0].title
'The First Book'

```

## lxml.etree.ElementTree

For selective parsing you can use an Element or ElementTree as source. This way you can
modify the dom or pick from which node to start binding data.

Using [`lxml`][] with
[`LxmlEventHandler`][xsdata.formats.dataclass.parsers.handlers.LxmlEventHandler]

```python
>>> import lxml
>>> from xsdata.formats.dataclass.parsers.handlers import LxmlEventHandler
>>> from tests.fixtures.books import BookForm
...
>>> parser = XmlParser(handler=LxmlEventHandler)
>>> tree = lxml.etree.parse("tests/fixtures/books/books.xml")
>>> book = parser.parse(tree.find('.//book'), BookForm)
>>> book
BookForm(author='Hightower, Kim', title='The First Book', genre='Fiction', price=44.95, pub_date=XmlDate(2000, 10, 1), review='An amazing story of nothing.', id='bk001', lang='en')

```

## xml.etree.ElementTree

Using the [`xml`][] module with
[`XmlEventHandler`][xsdata.formats.dataclass.parsers.handlers.XmlEventHandler]

```python
>>> from xml.etree import ElementTree
>>> from xsdata.formats.dataclass.parsers.handlers import XmlEventHandler
...
>>> parser = XmlParser(handler=XmlEventHandler)
>>> tree = ElementTree.parse("tests/fixtures/books/books.xml")
>>> book = parser.parse(tree.find('.//book[2]'), BookForm)
>>> book
BookForm(author='Nagata, Suanne', title='Becoming Somebody', genre='Biography', price=33.95, pub_date=XmlDate(2001, 1, 10), review='A masterpiece of the fine art of gossiping.', id='bk002', lang='en')

```

!!! Note

    The [xml.etree.ElementTree][] api doesn't preserve the namespace prefixes,
    the handler will auto generate new ones.

!!! Warning

    To save memory, the parser empties the elements of a tree while it reads them. If
    you need the tree afterwards, parse a copy: `parser.parse(copy.deepcopy(tree), ...)`.

## Big documents

The parser returns the whole document as one object. To use less memory, let [`lxml`][]
read the file and parse the records one by one.

```python
>>> from lxml import etree
>>> from tests.fixtures.books.books import BookForm
...
>>> parser = XmlParser(handler=LxmlEventHandler)
>>> for _, element in etree.iterparse("tests/fixtures/books/books.xml", tag="book"):
...     book = parser.parse(element, BookForm)
...     print(book.title)
The First Book
Becoming Somebody

```

- If the element has a namespace, add it to the tag, e.g. `{urn:books}book`.
- Don't use a tag that can also appear inside its own records, the parser empties the
  inner element before the outer one is read.

To validate the records as well, see
[the FAQ](../faq.md#why-are-invalid-documents-parsed-without-errors).

## Unknown target clazz

It's optimal to provide the target class but completely optional. The parser can scan
all the imported modules to find a matching dataclass.

```python
>>> books = parser.parse("tests/fixtures/books/books.xml")
>>> type(books)
<class 'tests.fixtures.books.books.Books'>

```

To change how the parser picks the root class, override `find_root_clazz` in a parser
subclass, e.g. to choose between classes that share the same root element by an
attribute value. The parser calls it once, with the target class or `None`, the root
element qualified name, its attributes, the namespace prefixes and the `xsi:type`.

```python
>>> from tests.fixtures.books.books import Books
>>>
>>> class BooksParser(XmlParser):
...     def find_root_clazz(self, clazz, qname, attrs, ns_map, xsi_type):
...         if qname == "{urn:books}books":
...             return Books
...         return super().find_root_clazz(clazz, qname, attrs, ns_map, xsi_type)
...
>>> books = BooksParser().parse("tests/fixtures/books/books.xml")
>>> type(books)
<class 'tests.fixtures.books.books.Books'>

```

## Capture namespace prefixes

```python
>>> from tests.fixtures.books.books import Books
>>> ns_map = {}
>>> order = parser.parse("tests/fixtures/books/books.xml", Books, ns_map=ns_map)
>>> ns_map
{'brk': 'urn:books'}

```

## Alternative handlers

XmlHandlers read the xml source and push build events to create the target class. xsData
ships with two handlers based on lxml and native python that vary in performance and
features.

!!! Hint

    If you installed xsdata with lxml the default handler is set to
    [LxmlEventHandler][xsdata.formats.dataclass.parsers.handlers.LxmlEventHandler] otherwise
    [XmlEventHandler][xsdata.formats.dataclass.parsers.handlers.XmlEventHandler] will be used.

```python
>>> from xsdata.formats.dataclass.parsers.handlers import XmlEventHandler
...
>>> parser = XmlParser(handler=XmlEventHandler)
>>> books = parser.parse("tests/fixtures/books/books.xml")
>>> books.book[0].title
'The First Book'

```

!!! Hint

    It's recommended to give all of them a try, based on your use case you
    might get different results.

    You can also extend one of them if you want to do any optimizations or
    customize the default behaviour.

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
- `XmlEventHandler` gives no line for parsed trees, documents with XML inclusions and
  streams that can't be rewound.

## XML Inclusions

XML Inclusions (XInclude) is a W3C specification that defines a way to include XML
fragments from different sources into a single document.

If you are parsing from memory you need to specify the base url in the config in order
to load the included documents correctly.

```python
>>> from tests.fixtures.books import Books
>>> xml = """<?xml version="1.0" encoding="UTF-8"?>
... <brk:books xmlns:brk="urn:books" xmlns:xi="http://www.w3.org/2001/XInclude">
...   <xi:include href="bk001.xml"/>
...   <xi:include href="bk002.xml"/>
... </brk:books>"""
>>> config = ParserConfig(process_xinclude=True, base_url="tests/fixtures/books/books-xinclude.xml")
>>> parser = XmlParser(config=config)
>>> books = parser.from_string(xml, Books)
>>> print(books.book[1])
BookForm(author='Nagata, Suanne', title='Becoming Somebody', genre='Biography', price=33.95, pub_date=XmlDate(2001, 1, 10), review='A masterpiece of the fine art of gossiping.', id='bk002', lang='en')

```
