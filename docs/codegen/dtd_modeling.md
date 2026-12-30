# DTD Modeling

The code generator supports processing **external** document type definitions (DTD),
with `lxml`.

```console
$ pip install "xsdata[lxml]"
```

!!! Warning "DTDParseError: error parsing DTD"

    Try removing the `DOCTYPE` wrapper if you are sure the rest of
    the definition is correct.

Files that a DTD includes are loaded relative to the DTD, and a missing one logs a
warning. A remote DTD can only include `http(s)` files, use
[`xsdata download`](download_schemas.md) to save them all locally.

## Namespaces

Elements without an `xmlns` of their own use the one of the element that contains them,
as in a document.

Some documents leave out the `xmlns` and count on the DTD to add it, like the tag
libraries of JSP. Reading them fails with `Unknown property`. Enable
[`load_dtd`](../data_binding/basics.md#load_dtd) if the `DOCTYPE` points to a DTD you
trust, or add the `xmlns` to the document.

## Example

```console
$ xsdata generate --package tests.fixtures.dtd.blog tests/fixtures/dtd/blog/schema.dtd
```

=== "DTD Definition"

    ```dtd
    --8<-- "tests/fixtures/dtd/blog/schema.dtd"
    ```

=== "Output"

    ```python
    --8<-- "tests/fixtures/dtd/blog/schema.py"
    ```
