# How to extend xsdata

There are two main entrypoints that developers can leverage to add support a new
generator output or/and a new class type for data bindings.

xsdata imports the modules that your package lists under these entrypoints in its
`pyproject.toml`. Install the package in the same environment as xsdata.

```toml
[project.entry-points."xsdata.plugins.cli"]
awesome = "awesome.generator"

[project.entry-points."xsdata.plugins.class_types"]
awesome = "awesome.class_type"
```

## `xsdata.plugins.cli`

This entrypoint allows developers to register a new
[xsdata.formats.mixins.AbstractGenerator][].

```python
from xsdata.codegen.writer import CodeWriter
from xsdata.formats.mixins import AbstractGenerator

class AwesomeGenerator(AbstractGenerator):
    ...

CodeWriter.register_generator("awesome", AwesomeGenerator)
```

Which can be used during code generation.

```console
$ xsdata generate --output awesome
```

## `xsdata.plugins.class_types`

This entrypoint can be used to register a new
[xsdata.formats.dataclass.compat.ClassType][] for binding operations.

```python
from xsdata.formats.dataclass.compat import class_types
from xsdata.formats.dataclass.compat import ClassType

class AwesomeType(ClassType):
    ...

class_types.register("awesome", AwesomeType())
```

Which then can be used like this:

```python
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.parsers import XmlParser

context = XmlContext(class_type="awesome")
parser = XmlParser(context=context)
```
