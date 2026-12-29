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

## Example

```console
$ xsdata generate --package tests.fixtures.dtd.models tests/fixtures/dtd/complete_example.dtd
```

=== "DTD Definition"

    ```dtd
    --8<-- "tests/fixtures/dtd/complete_example.dtd"
    ```

=== "Output"

    ```python
    --8<-- "tests/fixtures/dtd/models/complete_example.py"
    ```
