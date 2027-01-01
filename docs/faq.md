# Frequently Asked Questions

## How can I compare output results between versions?

See the [`--include-header`](codegen/config.md#includeheader) config.

## Why are elements out of order?

The elements are written in the order of the fields, and some schemas need more than one
order. Generate the models with [`--compound-fields`](codegen/config.md#compoundfields)
to keep the order of the document.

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

## Why is there no class for a simple type or a group?

The generated classes are as simple as possible. Only elements, complex types and
enumerations become classes. Simple types are replaced by the python type they are based
on, with their restrictions in the field metadata, and groups are copied into the
classes that use them. Only the anonymous types inside a group get their own class.

## Why is a field a list when the schema allows one value?

The generator warns about these fields, but the models work and there is nothing to fix.
It happens when a type restricts an element of its parent type from many to one:

```xml
<xs:complexType name="Base">
  <xs:sequence>
    <xs:element name="stamp" type="xs:string" maxOccurs="unbounded"/>
  </xs:sequence>
</xs:complexType>

<xs:complexType name="Single">
  <xs:complexContent>
    <xs:restriction base="Base">
      <xs:sequence>
        <xs:element name="stamp" type="xs:string"/>
      </xs:sequence>
    </xs:restriction>
  </xs:complexContent>
</xs:complexType>
```

`Single` becomes a subclass of `Base`, where `stamp` is a `list[str]`. In Python a
subclass shouldn't change that to a `str`. Type checkers reject it, mypy with
`Incompatible types in assignment`, and code that loops over the `stamp` of any `Base`
would loop over the letters of the text. That's why xsdata keeps the list.

It also happens the other way around. When a type extends its parent and repeats one of
its elements, the field of the parent becomes a list too.

Put one value in it, `Single(stamp=["now"])`. xsdata doesn't check how many there are,
and with more than one the document is invalid.

## Why does generate stop with `Circular Dependencies Found`?

The schemas use each other's types, and the default style creates a module for each
schema. Python can't load modules that import each other. Generate the models again with
`--structure-style clusters`.

[What changes in your code, and what to do if it still fails](codegen/config.md#circular-dependencies-found).

## Why does generate stop with `Found classes with the same name`?

Two names in the schema become the same python name. For example, `Meta` is reserved and
becomes `MetaType`, and the schema also has a type `MetaType`. Rename one of them in the
configuration.

[How to rename a class](codegen/config.md#found-classes-with-the-same-name).

## Why does my own subclass change the XML?

A subclass doesn't inherit the `Meta` of a generated class, so the element name and the
namespace are lost. When you assign it to a field of the parent type, it's also written
with an `xsi:type`.

To add your own methods, let the generated class extend yours instead, with the
[extension settings](codegen/config.md#extension-settings). For example,
[add `from_xml` and `to_json`](guides/model_methods.md).

## Why does parsing fail with `Unknown property`?

The document has an element that the class doesn't have. In
`Unknown property {urn:books}books:magazine` the class is `{urn:books}books` and the
element is `magazine`, without a namespace.
[The error also has the line number](data_binding/xml_parsing.md#line-numbers-in-errors).

- Check that you pass the class of the root element.
- Compare the namespace of the element with the one of the field, they have to be the
  same.
- In models you wrote yourself, set the [`type`](models/fields.md#type) of each field. A
  single field without a type is the text of the element.
- To skip unknown elements, turn off
  [`fail_on_unknown_properties`](data_binding/basics.md#fail_on_unknown_properties).

Unknown attributes are skipped by default. To keep them, add an
[`Attributes`](models/fields.md#attributes) field. To see what was skipped, use
[`on_skip`](data_binding/basics.md#on_skip).

## How do I find all the objects of a class?

There is no query language, but the models are plain dataclasses and easy to walk.

```python
>>> from dataclasses import fields, is_dataclass
>>> from tests.fixtures.xsd.books import BookForm
>>> from tests.fixtures.python.books import books
...
>>> def find(obj, clazz):
...     if isinstance(obj, (list, tuple)):
...         for item in obj:
...             yield from find(item, clazz)
...     elif is_dataclass(obj):
...         if isinstance(obj, clazz):
...             yield obj
...         for field in fields(obj):
...             yield from find(getattr(obj, field.name), clazz)
...
>>> [book.title for book in find(books, BookForm)]
['The First Book', 'Becoming Somebody']

```

## How do I get the parent of an object?

The objects don't know their parent. Link them while parsing, with a
[`class_factory`](data_binding/basics.md#class_factory). The children are created first,
so the parent can reach them.

```python
>>> from dataclasses import is_dataclass
>>> from tests.fixtures.xsd.books import Books
>>> from xsdata.bindings import ParserConfig, XmlParser
...
>>> def link_children(clazz, params):
...     obj = clazz(**params)
...     for value in params.values():
...         for child in value if isinstance(value, list) else [value]:
...             if is_dataclass(child):
...                 child.parent = obj
...     return obj
...
>>> parser = XmlParser(config=ParserConfig(class_factory=link_children))
>>> library = parser.parse("tests/fixtures/xsd/books/books.xml", Books)
>>> library.book[0].parent is library
True

```

`parent` isn't a field, so comparing, printing and writing the objects stay the same.
Objects that you add later don't have it, unless the factory also replaces the lists
with your own `list` subclass that sets the parent. It only works for dataclasses,
without `slots=True` or `frozen=True`.

## Why does parsing fail with a missing element or attribute?

An error like `Missing element price in Book` means that the document doesn't have a
required element or attribute. To read it anyway,
[set the missing fields to `None`](data_binding/basics.md#class_factory). Pydantic
models raise pydantic's own `ValidationError`.

## Why are invalid documents parsed without errors?

xsdata doesn't validate documents against the schema, it expects valid ones. If you
can't trust them, validate with [`lxml`][] first and parse the same tree, so the file is
read only once.

```python
>>> from lxml import etree
>>> from tests.fixtures.xsd.books import Books
>>> from xsdata.bindings import XmlParser
...
>>> schema = etree.XMLSchema(file="tests/fixtures/xsd/books/schema.xsd")
>>> tree = etree.parse("tests/fixtures/xsd/books/books.xml")
>>> schema.assertValid(tree)
>>> books = XmlParser().parse(tree, Books)
>>> books.book[0].title
'The First Book'

```

`assertValid` raises an error that says what is wrong and on which line. The parser
[empties the tree](data_binding/xml_parsing.md#element-trees) while it reads it.

- lxml supports XSD 1.0 only. For XSD 1.1 use
  [xmlschema](https://github.com/sissaschool/xmlschema).
- For [big documents](data_binding/xml_parsing.md#big-documents), read the elements with
  `etree.iterparse(..., tag="book", schema=schema)` and pass each one to `parse`. You
  get the first records before an error further down is found.
