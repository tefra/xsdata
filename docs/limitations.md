# Limitations

xsdata turns schemas into classes, and documents into objects and back. This page lists
what it leaves to other tools, and what can change on the way.

## Validation

xsdata expects valid documents. It doesn't check patterns, lengths, `xs:assert` or how
often an element appears.
[Validate with lxml or xmlschema](faq.md#why-are-invalid-documents-parsed-without-errors).

`xs:key`, `xs:keyref` and `xs:unique` aren't in the generated code, and an `xs:IDREF`
stays a string. [Look up the objects yourself](data_binding/id_references.md).

## JSON Schema

xsdata doesn't read or write JSON Schema. It can generate classes from
[JSON samples](codegen/samples_modeling.md).

## Reading and writing a document

The written document has the same data, but it's not a copy of the original:

- Comments and processing instructions are dropped.
- An empty optional list is left out, `<tags/>` and no `tags` are the same object.
- A missing attribute is written with its default value, unless you turn on
  [`ignore_default_attributes`](data_binding/basics.md#ignore_default_attributes).
- Values can be spelled differently, `1.50` becomes `1.5` for an `xs:double`, and `1`
  becomes `true` for an `xs:boolean`.
- Some schemas need [compound fields](codegen/config.md#compoundfields) to keep the
  order of the elements.

```python
>>> from dataclasses import dataclass, field
>>> from xsdata.bindings import XmlParser, XmlSerializer
...
>>> @dataclass
... class Product:
...     tags: list[str] = field(default_factory=list, metadata={"type": "Element", "tokens": True})
...     weight: float | None = field(default=None, metadata={"type": "Element"})
...     unit: str = field(default="kg", metadata={"type": "Attribute"})
...
>>> xml = "<Product><!-- new --><tags/><weight>1.50</weight></Product>"
>>> product = XmlParser().from_string(xml, Product)
>>> print(XmlSerializer().render(product))
<?xml version="1.0" encoding="UTF-8"?>
<Product unit="kg"><weight>1.5</weight></Product>

```

## Conditional types

The `test` of an `xs:alternative` isn't evaluated. The class has the fields of all the
alternatives, and they are optional.

## JSON and classes with the same fields

JSON doesn't name the class. If a field accepts two classes with the same fields, the
parser can pick the wrong one. Use XML for these models.
