# Frequently Asked Questions

## How can I compare output results between versions?

See the [`--include-header`](codegen/config.md#includeheader) config.

## Why are elements out of order?

See the [`--compound-fields`](codegen/config.md#compoundfields) config.

## Why are non-nullable fields marked as optional?

A TypeError is raised if a [dataclasses][] field without a default value follows a field
with a default value. Since Python 3.11+ is required, xsdata always generates
dataclasses with `kw_only=True`, which resolves this issue.

## Why does pyright report `Meta` overrides?

Pyright reports `reportIncompatibleVariableOverride` when a generated subclass declares
its own `Meta` class. Each `Meta` only applies to the class that declares it, so a
generated `Meta` never extends the parent's `Meta`. Disable the rule for the generated
package in your pyright config, with `root` set to the package path.

```toml
[tool.pyright]
executionEnvironments = [
  { root = "generated", reportIncompatibleVariableOverride = false },
  { root = "." },
]
```

## Why are invalid documents parsed without errors?

xsdata doesn't validate documents against the schema, it expects valid ones. If you
can't trust them, validate with [`lxml`][] first and parse the same tree, so the file is
read only once.

```python
>>> from lxml import etree
>>> from tests.fixtures.books import Books
>>> from xsdata.formats.dataclass.parsers import XmlParser
...
>>> schema = etree.XMLSchema(file="tests/fixtures/books/schema.xsd")
>>> tree = etree.parse("tests/fixtures/books/books.xml")
>>> schema.assertValid(tree)
>>> books = XmlParser().parse(tree, Books)
>>> books.book[0].title
'The First Book'

```

`assertValid` raises an error that says what is wrong and on which line.

- lxml supports XSD 1.0 only. For XSD 1.1 use
  [xmlschema](https://github.com/sissaschool/xmlschema).
- For [big documents](data_binding/xml_parsing.md#big-documents), pass the schema to
  `etree.iterparse(..., schema=schema)`. You get the first records before an error
  further down is found.
