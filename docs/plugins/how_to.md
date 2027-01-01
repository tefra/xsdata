# How to extend xsdata

A plugin can add an output format for the code generator, a class type for the parsers
and serializers, or both. There is an entry point for each.

xsdata imports the modules that your package lists under these entry points in its
`pyproject.toml`. Install the package in the same environment as xsdata.

```toml
[project.entry-points."xsdata.plugins.cli"]
awesome = "awesome.generator"

[project.entry-points."xsdata.plugins.class_types"]
awesome = "awesome.class_type"
```

## `xsdata.plugins.cli`

Register a new [xsdata.formats.mixins.AbstractGenerator][].

```python
from xsdata.codegen.writer import CodeWriter
from xsdata.formats.mixins import AbstractGenerator

class AwesomeGenerator(AbstractGenerator):
    ...

CodeWriter.register_generator("awesome", AwesomeGenerator)
```

Then use it to generate code:

```console
$ xsdata generate --output awesome
```

## `xsdata.plugins.class_types`

Register a new [xsdata.formats.dataclass.compat.ClassType][].

```python
from xsdata.formats.dataclass.compat import class_types
from xsdata.formats.dataclass.compat import ClassType

class AwesomeType(ClassType):
    ...

class_types.register("awesome", AwesomeType())
```

Then use it to read and write documents:

```python
from xsdata.bindings import XmlContext, XmlParser

context = XmlContext(class_type="awesome")
parser = XmlParser(context=context)
```
