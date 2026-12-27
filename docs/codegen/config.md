# Configuration

The command line tool includes most but not all available options. The most advanced
settings can be enabled through a project configuration file.

## Create or Update

You can create a default one with the command:

```console exec="1" source="console"
$ xsdata init-config --help
```

**Output:** `.xsdata.xml `

```python exec="true" result="xml"
from io import StringIO
from xsdata.models.config import GeneratorConfig

config = GeneratorConfig.create()
output = StringIO()
config.write(output, config)
print(output.getvalue())
```

**Usage**

```console
$ xsdata generate --config project/.xsdata.xml
```

!!! Info "CLI options override the project configuration settings."

## Output Settings

Configuration settings related to output generation.

### `maxLineLength`

The maximum line length of the generated code.

**Default Value:** `79`

**CLI Option:** `-mll, --max-line-length INTEGER`

### `genericCollections`

Use `collections.abc.Sequence` and `collections.abc.Mapping` instead of `list|tuple` and
`dict`

`Sequence` is covariant, so mypy accepts a subclass field that narrows its parent's item
type, as an xsd restriction does. With `list`, mypy reports an incompatible override,
because `list` is invariant. The trade-off: type checkers reject `append` and other
mutations on these fields.

Pyright and mypy's `mutable-override` check still report the narrowed override. Enable
the `frozen` format attribute instead, to generate `tuple` fields that every type
checker accepts.

**Default Value:** `False`

**CLI Option:** `--generic-collections / --no-generic-collections`

### Package

The output package for the generated code, e.g. `code.models`

**Default Value:** `generated`

**CLI Option:** `-p, --package TEXT`

!!! Warning

    Formatting and linting is executed on any directory that contains a Python file
    created during generation, including other Python files in the same directory prior
    to generation. As such it is recommended that the directories represented by this
    option do not include any previously created files.

### Format

The output format for the generated code, e.g. `dataclasses`

**Default Value:** `dataclasses`

**CLI Option:** `-o, --output [dataclasses]`

**Attributes**

The [dataclass][dataclasses.dataclass] parameters.

<!-- prettier-ignore-start -->
- `repr`: Generate the [**repr**][object.__repr__] method.
- `eq`: Generate the [**eq**][object.__eq__] method.
- `order`: Generates the [**lt**][object.__lt__], [**le**][object.__le__],
  [**gt**][object.__gt__], [**ge**][object.__ge__] methods.
- `frozen`: This emulates read-only frozen instances.
- `unsafeHash`: Generates a [**hash**][object.__hash__] method according to how `eq` and
  `frozen` are set.
- `slots`: Generates the class [**slots**][object.__slots__] attribute.
<!-- prettier-ignore-end -->

### Structure

The file structure style to create.

| Style                | Description                                                                                                               |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `filenames`          | Group classes by the resource file location.                                                                              |
| `namespaces`         | Group classes by the target namespace.                                                                                    |
| `clusters`           | Group classes by strongly connected dependencies. The closest thing to one-class-per-package, safe from circular imports. |
| `single-package`     | Group classes in a single package. Safe from circular imports, but can create some huge files.                            |
| `namespace-clusters` | Group classes by strongly connected dependencies and target namespaces.                                                   |

**Default Value:** `filenames`

**CLI Option:**
`-ss, --structure-style [filenames|namespaces|clusters|single-package|namespace-clusters]`

### DocstringStyle

The style of docstrings to create.

**Default Value:** `reStructuredText`

**CLI Option:**
`-ds, --docstring-style [reStructuredText|NumPy|Google|Accessible|Blank]`

### RelativeImports

Generate relative instead of absolute imports.

**Default Value:** `False`

**CLI Option:** `--relative-imports / --no-relative-imports`

### CompoundFields

xsdata relies on the field ordering for serialization. This process fails for repeating
choice or complex sequence elements. When you enable compound fields, these elements are
grouped into a single field.

```xml
--8<-- "tests/fixtures/compound/schema.xsd:2:10"
```

If an xsd restriction removes some of the choices, or requires one of them, the subclass
overrides the field to match. A `list` field isn't narrowed, because type checkers
reject a subclass that changes `list[A | B]` to `list[A]`. Enable `frozen` or
[`genericCollections`](#genericcollections) to generate `tuple` or `Sequence` fields,
which can be narrowed. The same settings are needed to give a choice the narrower type
of the restriction.

**Default Value:** `False`

**CLI Option:** `--compound-fields / --no-compound-fields`

**Sub Settings**

- `defaultName`: The default compound field name, default: `choice`
- `forceDefaultName`: Force the default name in all compound fields, default: `False`
- `useSubstitutionGroups`: When all elements are part of a substitution, use the group
  name as the field name, default: `False`
- `maxNameParts`: The maximum length of elements names allowed before using the default
  name, default: `3`

**Examples:**

```python
# Force default name or max name parts > 3
choice: list[str | int | float | bool] = field(...)

# max name parts <= 3
hat_or_bat_cat: list[str | int | float] = field(...)

# All types belong to the same substitution group `product`
product: list[Shoe | Shirt | Hat] = field(...)
```

### WrapperFields

Generate wrapper fields whenever possible for single or collections of simple and
complex elements. The field takes the name of the wrapper element.

The wrapper and wrapped elements can't be optional. If the wrapped value is a list it
must have minimum `occurs >= 1`.

```xml
--8<-- "tests/fixtures/wrapper/schema.xsd:2:17"
```

**Default Value:** `False`

**CLI Option:** `--wrapper-fields / --no-wrapper-fields`

**Examples:**

```python
alphas: str = field(
    metadata={
        "wrapper": "alphas",
        "name": "alpha",
        "type": "Element",
    },
)
bravos: list[int] = field(
    default_factory=list,
    metadata={
        "wrapper": "bravos",
        "name": "bravo",
        "type": "Element",
        "min_occurs": 1,
    },
)
charlies: list[Charlie] = field(
    default_factory=list,
    metadata={
        "wrapper": "charlies",
        "name": "charlie",
        "type": "Element",
        "min_occurs": 1,
    },
)
```

### UnnestClasses

The generator creates inner classes for anonymous complex types. This option unnests all
inner classes.

Anonymous enumerations are always generated as top level classes, named after the class
or the group that defines them. The classes that use a group share its enumerations.

Anonymous types that extend one of the types they are nested in are also always
generated as top level classes, because python can't inherit from an unfinished outer
class.

**Default Value:** `False`

**CLI Option:** `--unnest-classes / --no-unnest-classes`

### IgnorePatterns

The generator will create a field metadata property for `xs:pattern` elements. This
property is not used during parsing, it's only informative for the developer, if you
want to reduce the noise in the generated code you can enable this option.

**Default Value:** `False`

**CLI Option:** `--ignore-patterns / --no-ignore-patterns`

### IncludeHeader

The generator will add a module docstring in all the output files.

The docstring starts with the `@generated` marker, which tools like
[pyrefly](https://pyrefly.org/en/docs/configuration/#ignore-errors-in-generated-code)
use to detect generated code.

**Example**

```python
"""@generated by xsdata, v24.1, on 2024-01-22 10:20:25

Generator: DataclassGenerator
See: https://xsdata.readthedocs.io/
"""
```

**Default Value:** `False`

**CLI Option:** `--include-header / --no-include-header`

### LazyImports

By default, using one class of a generated package imports all of them. With this option
every module is imported on first use, which makes big models start faster.

The Python version that runs the generator decides how:

- **3.15 and later:** all the imports of the generated classes are
  [lazy imports](https://peps.python.org/pep-0810/). The generated code doesn't run on
  Python 3.14 or older.
- **Older versions:** only the `__init__.py` files import the classes lazily, the
  modules still import each other. The generated code runs on any supported version.

A module with the same name as a class gets the safe prefix of the module names as a
suffix, for example `foo_mod.py`. This only happens with custom naming conventions.

The parsers only find classes that are already imported. If your documents use
`xsi:type`, wildcards or JSON with derived types, or if you parse without a target
class, import all the classes first, once per generated package:

```python
from generated import *
```

Otherwise the parser fails, or returns an `AnyElement` for the elements of a wildcard.

**Default Value:** `False`

**CLI Option:** `--lazy-imports / --no-lazy-imports`

## Convention Settings

Apply different naming convention per identifier.

| Element        | Default Case         | Default Safe Prefix |
| -------------- | -------------------- | ------------------- |
| `ClassName`    | `pascalCase`         | `type`              |
| `FieldName`    | `snakeCase`          | `value`             |
| `ConstantName` | `screamingSnakeCase` | `value`             |
| `ModuleName`   | `snakeCase`          | `mod`               |
| `PackageName`  | `snakeCase`          | `pkg`               |

**Attributes**

- `case`: The naming class to apply
- `safePrefix`: A prefix to add when the output name is reserved

**Cases**

| Case                 | Input     | Output    |
| -------------------- | --------- | --------- |
| `originalCase`       | `aBBc`    | `aBBc`    |
| `pascalCase`         | `my_type` | `MyType`  |
| `camelCase`          | `my_type` | `myType`  |
| `snakeCase`          | `MyType`  | `my_type` |
| `screamingSnakeCase` | `MyType`  | `MY_TYPE` |
| `mixedCase`          | `MY_TyPE` | `MYTyPE`  |
| `mixedSnakeCase`     | `MyType`  | `My_Type` |
| `mixedPascalCase`    | `my_TYPE` | `MyTYPE`  |

## Substitution Settings

A list of search and replace patterns for identifier names, the substitutions run
**before** and **after** the naming conventions.

**Attributes**

- `type`: The identifier type `[class|field|module|package]`
- `search`: Search Pattern
- `replace`: Replace Pattern

**Defaults**

```xml
<Substitutions>
    <Substitution type="package" search="http://www.w3.org/2001/XMLSchema" replace="xs"/>
    <Substitution type="package" search="http://www.w3.org/XML/1998/namespace" replace="xml"/>
    <Substitution type="package" search="http://www.w3.org/2001/XMLSchema-instance" replace="xsi"/>
    <Substitution type="package" search="http://www.w3.org/1998/Math/MathML" replace="mathml3"/>
    <Substitution type="package" search="http://www.w3.org/1999/xlink" replace="xlink"/>
    <Substitution type="package" search="http://www.w3.org/1999/xhtml" replace="xhtml"/>
    <Substitution type="package" search="http://schemas.xmlsoap.org/wsdl/soap/" replace="soap"/>
    <Substitution type="package" search="http://schemas.xmlsoap.org/wsdl/soap12/" replace="soap12"/>
    <Substitution type="package" search="http://schemas.xmlsoap.org/soap/envelope/" replace="soapenv"/>
    <Substitution type="package" search="http://www.w3.org/2003/05/soap-envelope" replace="soap12env"/>
    <Substitution type="package" search="http://schemas.xmlsoap.org/soap/encoding/" replace="soapenc"/>
    <Substitution type="class" search="(.*)Class$" replace="\1Type"/>
</Substitutions>
```

## Extension Settings

Though extensions you can add base classes, mixins or decorators to the generated
classes. This way you can enhance the models functionality and add any custom business
logic.

The following configuration will add a base class and a decorator to all the generated
classes.

**Attributes**

- `type`: The extension type `[class|decorator]`
- `class`: The class name search pattern
- `import`: The absolute import of the base class or decorator object
- `prepend` Specify if you want the base class or decorator to added before all other
- `applyIfDerived` Specify if you want to add the extension if the class already extends
  another class.
- `module` Optional pattern to match against the outer class names of an inner class,
  joined with dots, e.g. `Ancestor.Child.Papa`. Top-level classes have an empty path.

!!! Warning

    If there are two extensions of the same type for the same class with the `prepend==True`,
    the base classes or decorators are added in the reverse order they are defined in the
    configuration.

**Example:**

```xml
<Extensions>
    <Extension type="class" class=".*" import="dataclasses_jsonschema.JsonSchemaMixin" prepend="false" applyIfDerived="false"/>
    <Extension type="decorator" class=".*" import="typed_dataclass.typed_dataclass" prepend="false" applyIfDerived="false"/>
</Extensions>
```

```python
from dataclasses import dataclass
from dataclasses_jsonschema import JsonSchemaMixin
from typed_dataclass import typed_dataclass

@dataclass(kw_only=True)
@typed_dataclass
class Cores(JsonSchemaMixin):
    ...
```
