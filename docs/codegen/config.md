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
$ xsdata generate project/schemas --config project/.xsdata.xml
```

!!! Info "CLI options override the project configuration settings."

**Update after an upgrade**

```console
$ xsdata init-config project/.xsdata.xml
```

This adds the new options with their default values and keeps yours. It removes comments
and the options that no longer exist, so check the changes before you commit them. If an
option was renamed, set the new one yourself.

The generator warns about the options it doesn't know, and ignores them.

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

The generator replaces files with the same name, like `__init__.py`. It doesn't change
or import your other modules in the package.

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

With `namespaces` and `namespace-clusters` the package comes from the namespace,
`http://www.example.com/orders/v1.0` becomes `com.example.orders.v1_0`. Add a package
[substitution](#substitution-settings) if you prefer another name.

**Default Value:** `filenames`

**CLI Option:**
`-ss, --structure-style [filenames|namespaces|clusters|single-package|namespace-clusters]`

#### Circular Dependencies Found

You get this error when two generated modules import each other, python can't load them.
It's common with the default style, when two schemas use each other's types:

- `orders.xsd` has an `Order` with a `Customer`
- `customers.xsd` has a `Customer` with a list of `Order`

`orders.py` needs `customers.py`, and the other way around. The generator deletes the
files and folders it just created, but keeps the ones that were already there.

**How to fix it**

Choose a style that keeps these classes in the same module:

- `--structure-style clusters`: Classes that need each other share a module, the rest
  get their own. Start with this one.
- `--structure-style single-package`: All the classes are in one file. Easier to read
  for small schemas, too long for big ones.

**What changes in your code**

- The modules have other names. Import the classes from the package, like
  `from shop import Order`, and not from a module.
- Class names have to be unique in the whole package. If both schemas have a type
  `Note`, you get `Note1` and `Note2`. The XML stays the same.

**If clusters fails too**

Some nested classes depend on each other. Add [`--unnest-classes`](#unnestclasses) to
move them out of their parent class.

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

The elements are written in the order of the fields. One order isn't enough for some
schemas:

- A choice that repeats, like `(a | b)*`
- An uneven sequence, like `(a, b, a)`
- A sequence that repeats with optional or repeating elements, like `(a, b?)*`
- Branches with the same elements in a different order, like `(a, b) | (b, a)`
- Open content with the mode `interleave`, that allows other elements between them

Even sequences, like `(a, b)*`, don't need compound fields, they use the
[`sequence`](../models/fields.md#sequence) metadata.

The generator warns you if a schema needs compound fields and they are off.

When you enable compound fields, these elements are grouped into a single field that
keeps the order of the document.

```xml
--8<-- "tests/fixtures/xsd/compound/schema.xsd:compound"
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
--8<-- "tests/fixtures/xsd/wrapper/schema.xsd:wrapper"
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

Anonymous enumerations, and the anonymous types of a group, are always generated as top
level classes, named after the class or the group that defines them. The classes that
use a group share them.

Anonymous types that extend one of the types they are nested in are also always
generated as top level classes, because python can't inherit from an unfinished outer
class.

**Default Value:** `False`

**CLI Option:** `--unnest-classes / --no-unnest-classes`

### IgnoreRestrictions

Ignore the schema restrictions that data binding never reads and leave them out of the
field metadata: `min_occurs`, `max_occurs`, `min_length`, `max_length`, `length`,
`pattern`, `min_inclusive`, `max_inclusive`, `min_exclusive`, `max_exclusive`,
`total_digits`, `fraction_digits`, `white_space` and `explicit_timezone`.

It also changes the type of the fields with a [pattern](../models/fields.md#pattern).
They are generated as `str` to keep the original text, except booleans with the pattern
`true|false`. With this option they get their own type, for example `Decimal`. A value
like `005` in an integer field is then written again as `5`.

**Default Value:** `False`

**CLI Option:** `--ignore-restrictions / --no-ignore-restrictions`

### IncludeHeader

The generator will add a module docstring in all the output files.

The docstring starts with the `@generated` marker, which tools like
[pyrefly](https://pyrefly.org/en/docs/configuration/#ignore-errors-in-generated-code)
use to detect generated code.

The hash is made from the generated code of the file, before ruff formats it. If it's
the same after you generate the models again, the code didn't change.

**Example**

```python
"""@generated by xsdata, v26.12, hash a0a0c9b5bac7bbb03097c54b4f0bcf21

Generator: DataclassGenerator
See: https://xsdata.readthedocs.io/
"""
```

**Default Value:** `False`

**CLI Option:** `--include-header / --no-include-header`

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
- `safePrefix`: Added to the name when it's reserved, `Meta` becomes `MetaType`, or in
  front when it doesn't start with a letter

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

### Found classes with the same name

You get this error when two classes have different names in the schema, but the same
name in python. One would replace or hide the other, so the generator stops before it
writes anything. There are two common reasons:

- A name is reserved, by python or for the `Meta` of the models. An element `meta`
  becomes `MetaType`, and the schema also has a type `MetaType`. The USLM schemas have
  this one.
- A substitution leads to a name that exists. The last default above turns `FooClass`
  into `FooType`, and the schema also has a `FooType`.

**How to fix it**

The error shows the python name, look in the schema for the names that lead to it.

To rename one class, add a substitution to the [configuration](#create-or-update), with
`^` and `$` to match only the full name:

```xml
<Substitution type="class" search="^meta$" replace="Metadata"/>
```

The search matches the name in the schema, with the same upper and lower case. This one
is for `<xs:element name="meta">`, from the USLM schemas.

If reserved names cause several clashes, change the `safePrefix` of `ClassName` in the
[convention settings](#convention-settings) instead. With `model`, `Meta` becomes
`MetaModel`.

Only the python names change, the XML stays the same.

## Extension Settings

With extensions you can add your own methods to the generated classes, with a base
class, a mixin or a decorator. They stay there when you generate the models again.

For example, one small class gives every model
[`from_xml`, `to_xml`, `from_json` and `to_json`](../guides/model_methods.md):

```xml
<Extensions>
    <Extension type="class" class=".*" import="mixin.ModelMixin" prepend="false" applyIfDerived="false"/>
</Extensions>
```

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

**Example with a decorator:**

```xml
<Extensions>
    <Extension type="decorator" class=".*" import="my_project.decorators.register" prepend="false" applyIfDerived="false"/>
</Extensions>
```

```python
from dataclasses import dataclass
from my_project.decorators import register

@dataclass(kw_only=True)
@register
class Cores:
    ...
```

## Filter Settings

Schemas often bring a lot more than you need, like all of GML for a few coordinates.
With filters you choose what to generate.

For example, this starts from the LIDO namespace and leaves out GML. It generates about
5,300 lines instead of 42,700:

```xml
<Filters>
    <Filter type="namespace" action="include" name="http://www.lido-schema.org"/>
    <Filter type="namespace" action="exclude" name="http://www.opengis.net/gml"/>
</Filters>
```

**Attributes**

- `type`: What the name refers to `[class|namespace]`
- `action`: What to do with it `[include|exclude|ignore]`
- `name`: The exact name in the schema, not the python one. If two namespaces have a
  class with the same name, pick one with `{namespace}name`

Only elements, complex types and SOAP operations of the top level have a name to filter.
An operation has the name of its port type in front, like `InquiryService_AcctSrch`. An
element and a type with the same name both match. A name that isn't in the schemas stops
the generator.

The order of the filters doesn't matter. `exclude` and `ignore` win over `include`, and
a class can't have both.

### `include`

Start from these classes, and generate everything they need. Their subclasses are
generated too, because a document can use them with `xsi:type`. Without any `include`,
the generator starts from all classes.

Simple types, like enumerations, are only generated if one of these classes uses them.
No filter can add the unused ones, also not an `include` of their namespace.

```xml
<Filter type="class" action="include" name="InquiryService_AcctSrch"/>
```

### `exclude`

Leave these classes out, and keep their content in generic objects. Nothing gets lost
when you write the document again, but the excluded elements of a namespace are written
together. Use [compound fields](#compoundfields) if their order matters.

```xml
<Filter type="namespace" action="exclude" name="http://www.opengis.net/gml"/>
```

- A reference to an excluded element becomes a [wildcard](../models/fields.md#wildcard):

  ```python
  gml_element: object | None = field(
      default=None,
      metadata={
          "type": "Wildcard",
          "namespace": "http://www.opengis.net/gml",
      },
  )
  ```

- A field with an excluded type keeps its name, and its type becomes `object`.
- An excluded class stays if another class extends it.
- Attributes and simple types stay, like `xlink:href`.

If one type of an `xs:alternative` is excluded or ignored, the whole field becomes
`object` and keeps its content.

An `xsi:type` with the name of an excluded class fails with `Unknown property`, if the
field has the type of a class that stays.

### `ignore`

Leave these classes out, and skip their elements in XML documents. It has the same rules
as `exclude`, but the field only tells the parser what to skip, its value is always
`None`:

```python
point: None = field(
    default=None,
    metadata={
        "type": "Ignore",
        "name": "Point",
        "namespace": "http://www.opengis.net/gml",
    },
)
```

Other unknown elements still fail.

!!! Warning

    Use `ignore` only to read documents. The skipped elements aren't written again, so
    the result is incomplete, and invalid if the schema requires them.
