# Classes

The models are python [dataclasses][]. [Plugins](../plugins/list.md) add other formats,
like pydantic models.

## Basic Example

```python exec="true" source="above" result="xml"
from dataclasses import dataclass # markdown-exec: hide
from xsdata.formats.dataclass.serializers import XmlSerializer # markdown-exec: hide
serializer = XmlSerializer() # markdown-exec: hide
serializer.config.indent = "  " # markdown-exec: hide
@dataclass
class Book:
    title: str
    author: str
    year: int

book = Book(title="The Catcher in the Rye", author="J.D. Salinger", year=1951)
print(serializer.render(book))
```

## Metadata

The options of the inner `Meta` class change how a class is read and written.

### `name`

The local name of the XML/JSON element.

```python
>>> from dataclasses import dataclass, field
>>> from xsdata.bindings import XmlSerializer
>>> serializer = XmlSerializer()
>>> serializer.config.indent = "  "
>>> serializer.config.xml_declaration = False
>>>
>>> @dataclass
... class Root:
...     class Meta:
...         name = "xsdata"
...
>>> print(serializer.render(Root()))
<xsdata/>

```

**Type:** `str`

**Default:** `The class name`

### `namespace`

The namespace of the XML element.

```python
>>> @dataclass
... class Root:
...     class Meta:
...         namespace = "xsdata"
...
>>> print(serializer.render(Root()))
<ns0:Root xmlns:ns0="xsdata"/>

```

**Type:** `str | None`

**Default:** `None`

### `nillable`

Write `xsi:nil="true"` when the object has no content. It's ignored for classes without
text or element fields, they never have any content.

```python
>>> @dataclass
... class Child:
...     class Meta:
...         nillable = True
...
...     value: str | None = field(default=None, metadata={"type": "Text"})
...
>>> @dataclass
... class Root:
...     child: Child
...
>>> root = Root(child=Child())
>>> print(serializer.render(root))
<Root>
  <child xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:nil="true"/>
</Root>

```

**Type:** `bool`

**Default:** `False`

### `target_namespace`

The target namespace of the schema that declares the element. The parsers use it to find
the class of an element when the element form is `unqualified`, and to resolve the
`##other` and `##targetNamespace` wildcards.

**Type:** `str | None`

**Default:** The module's `__NAMESPACE__`, otherwise the `namespace` option

### `global_type`

If the element can be the root of a document. When it's `False`, the parsers don't find
the class on their own, you have to pass it.

**Type:** `bool`

**Default:** `True`

### `element_name_generator`

A function that creates the names of elements without an explicit name.

```python
>>> from xsdata.utils.text import camel_case
>>>
>>> @dataclass
... class RootType:
...     class Meta:
...         element_name_generator = camel_case
...
>>> print(serializer.render(RootType()))
<rootType/>

```

**Type:** `Callable[[str], str]`

**Default:** `lambda x: x`

### `attribute_name_generator`

A function that creates the names of attributes without an explicit name.

```python
>>> @dataclass
... class Root:
...     who_are_you: str = field(default="xsdata", metadata={"type": "Attribute"})
...     class Meta:
...         attribute_name_generator = camel_case
...
>>> print(serializer.render(Root()))
<Root whoAreYou="xsdata"/>

```

**Type:** `Callable[[str], str]`

**Default:** `lambda x: x`
