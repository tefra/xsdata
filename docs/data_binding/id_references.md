# ID References

An `xs:ID` is unique in the document, and an `xs:IDREF` or `xs:IDREFS` holds the ID of
other elements. The generated fields are plain strings, marked with the
[`id`](../models/fields.md#id) and [`idref`](../models/fields.md#idref) metadata.

The parser and the serializer ignore the metadata. They don't look up the referenced
objects, and they don't check that the IDs are unique or that they exist.

## Look up objects by ID

```python
>>> from dataclasses import dataclass, field
>>>
>>> @dataclass
... class Member:
...     id: str = field(metadata={"type": "Attribute", "id": True})
...     name: str = field(metadata={"type": "Element"})
...
>>> @dataclass
... class Team:
...     lead: str = field(metadata={"type": "Attribute", "idref": True})
...
>>> @dataclass
... class Club:
...     team: list[Team] = field(metadata={"type": "Element"})
...     member: list[Member] = field(metadata={"type": "Element"})

```

The `index_ids` function of the [recipe](#recipe) returns the objects by their ID.

```python
>>> from tests.fixtures.python.id_references import index_ids
>>> from xsdata.formats.dataclass.parsers import XmlParser
>>>
>>> parser = XmlParser()
>>> xml = """
... <Club>
...   <team lead="m1"/>
...   <member id="m1"><name>Alice</name></member>
... </Club>"""
>>> club = parser.from_string(xml, Club)
>>> ids = index_ids(club, parser.context)
>>> ids[club.team[0].lead]
Member(id='m1', name='Alice')

```

It raises an error for duplicate and unknown IDs. You can also use it before you
serialize an object.

```python
>>> club.team.append(Team(lead="m2"))
>>> index_ids(club, parser.context)
Traceback (most recent call last):
...
ValueError: Unknown IDs: ['m2']

```

## Recipe

Copy it into your project. It also works with the attrs and pydantic plugins, if you use
their `XmlParser`.

```python
--8<-- "tests/fixtures/python/id_references.py"
```

!!! Warning

    - References inside mixed content are not checked.
    - In a union like `xs:string | xs:ID`, a string that looks like an ID is treated as
      one.

## Reference objects

If you write your own models, a field can hold the object itself. The `Ref` type of the
[second recipe](#recipe-for-objects) is written as the ID of its object.

```python
>>> from tests.fixtures.python.object_references import Ref, link_refs
>>> from xsdata.formats.dataclass.serializers import XmlSerializer
>>> from xsdata.formats.dataclass.serializers.config import SerializerConfig
>>>
>>> @dataclass
... class Group:
...     lead: Ref = field(metadata={"type": "Attribute"})
...     member: list[Member] = field(metadata={"type": "Element"})
...
>>> alice = Member(id="m1", name="Alice")
>>> group = Group(lead=Ref(alice), member=[alice])
>>>
>>> config = SerializerConfig(indent="  ", xml_declaration=False)
>>> xml = XmlSerializer(config=config).render(group)
>>> print(xml)
<Group lead="m1">
  <member id="m1">
    <name>Alice</name>
  </member>
</Group>

```

The parser only knows the ID, call `link_refs` to find the objects.

```python
>>> group = parser.from_string(xml, Group)
>>> link_refs(group, parser.context)
>>> group.lead.target
Member(id='m1', name='Alice')

```

The object has to be in the document as well. `link_refs` raises an error if it's not,
so you can also call it before you serialize.

```python
>>> link_refs(Group(lead=Ref(alice), member=[]), parser.context)
Traceback (most recent call last):
...
ValueError: Unknown ID: m1

```

### Recipe for objects

It needs `index_ids` and `walk` from the first recipe, and the referenced objects need
an `id` field. Pydantic models also need `arbitrary_types_allowed=True` in their
`model_config`.

```python
--8<-- "tests/fixtures/python/object_references.py"
```

## Validation

To validate a document against its schema, use
[xmlschema](https://github.com/sissaschool/xmlschema). It also checks the `xs:key`,
`xs:keyref` and `xs:unique` constraints, which are not part of the generated code.

lxml doesn't report an `xs:IDREF` with an unknown ID.
