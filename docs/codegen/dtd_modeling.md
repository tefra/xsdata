# DTD Modeling

The code generator supports processing **external** document type definitions (DTD),
with `lxml`.

```console
$ pip install xsdata[lxml]
```

!!! Warning "DTDParseError: error parsing DTD"

    Try removing the `DOCTYPE` wrapper if you are sure the rest of
    the definition is correct.

Files that a local DTD includes are loaded relative to the DTD, and a missing one logs a
warning. For a remote DTD that includes other files, download them all first.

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
