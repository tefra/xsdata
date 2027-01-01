---
title: Upgrading xsdata
description:
  How to upgrade xsdata and your generated models, and what to change in your code when
  an import, an error or a parsed value is different after the upgrade.
---

# Upgrading xsdata

## The steps

1. Upgrade xsdata, and its plugins if you use one:
   `pip install --upgrade "xsdata[cli,lxml]"`.
2. If you have a configuration file, add the new options to it, yours are kept:
   `xsdata init-config project/.xsdata.xml`.
3. Generate the models again, and read the diff before you commit it.
4. Run your type checker and your tests.

## 27.1

These are the changes most projects can notice. The
[changelog](https://github.com/tefra/xsdata/blob/main/CHANGES.md) has all of them, also
for plugins and custom code.

### When you generate

| You see                                                                                     | What to do                                                                                                  |
| ------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `No such option '--ignore-patterns'`, or a warning about `IgnorePatterns`                   | Use `--ignore-restrictions`, or set `IgnoreRestrictions` in the configuration file                          |
| [`Found classes with the same name`](../codegen/config.md#found-classes-with-the-same-name) | Rename one of them. Before, one of the classes was lost without an error                                    |
| [`Circular Dependencies Found`](../codegen/config.md#circular-dependencies-found)           | Generate with `--structure-style clusters`                                                                  |
| `Some classes can lose the order of their elements`                                         | Turn on [`--compound-fields`](../codegen/config.md#compoundfields) to keep the order. It changes the fields |

### In the generated code

**Classes keep the name of the schema.** `Any`, `Decimal` and `Union` were `AnyType`,
`DecimalType` and `UnionType`. Change your imports, or keep the old name with a
substitution in the configuration:

```xml
<Substitution type="class" search="^Any$" replace="AnyType"/>
```

**Some packages have another path.** This is only for the `namespaces` and
`namespace-clusters` structures, with namespaces that start with `https://` or have a
dot after the domain. `https://www.example.com/orders/v1.2` was
`https.www.example.com.orders.v1` and is now `com.example.orders.v1_2`. To keep the old
path:

```xml
<Substitution type="package" search="https://www.example.com/orders/v1.2" replace="https.www.example.com.orders.v1"/>
```

**Some fields have another type, name or order.** They follow the schema more closely:
fields can be a list, accept `None`, or be required when they weren't. Your type checker
finds the places to change.

### When you read and write

| What                                             | Before                        | Now                                                                                           |
| ------------------------------------------------ | ----------------------------- | --------------------------------------------------------------------------------------------- |
| A missing required element or attribute          | `TypeError`                   | `ParserError`, with its name                                                                  |
| Broken XML, with lxml                            | The parser read what it could | `ParserError`. Set [`recover=True`](../data_binding/basics.md#recover) to read it like before |
| An element with another value than its fixed one | The value was ignored         | `ParserError`                                                                                 |
| An empty nillable string, `<name/>`              | `None`                        | `""`                                                                                          |
| An optional nillable element that is `None`      | Written with `xsi:nil="true"` | Left out                                                                                      |
| Dates and times with and without a timezone      | Could be equal                | Never equal, add a timezone to both                                                           |
| The default timeout of the SOAP client           | 2 seconds                     | 30 seconds                                                                                    |
