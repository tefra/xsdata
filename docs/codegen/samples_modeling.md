# Samples Modeling

Without a schema, you can generate a first draft of the models from XML or JSON samples.
If you use a directory with several samples, their classes, fields and field types are
merged.

## How the types are found

Samples don't say the type of a value, so xsdata guesses it from all the values of a
field, in all the samples.

| Values in the samples                | Field                          |
| ------------------------------------ | ------------------------------ |
| `1` and `2`                          | `int`                          |
| `1` and `2.5`                        | `int` or `float`               |
| `2026-01-31`                         | `XmlDate`                      |
| `1` and `abc`                        | `str`                          |
| `02368` and `10001`                  | `str`                          |
| `1` and an empty one                 | `str`                          |
| `1` and a missing, nil or `null` one | `int` or `None`                |
| Only empty ones                      | `object` in XML, `str` in JSON |

- A field is only a number, date or boolean if all its values are. One text or empty
  value makes it a `str`, so no leading zeros are lost and an empty value is `""`.
- `None` means that the value is missing, nil or `null`.
- The guess is only as good as the samples. If they only have `10001`, the field is an
  `int`, and `02368` in another document is read as `2368`. Check the types, and add
  samples or edit the models where they are wrong.

## XML Documents

```console
$ xsdata generate --package tests.fixtures.xml.artists tests/fixtures/xml/artists
```

=== "Sample #1"

    ```xml
    --8<-- "tests/fixtures/xml/artists/art001.xml"
    ```

=== "Sample #2"

    ```xml
    --8<-- "tests/fixtures/xml/artists/art002.xml"
    ```

=== "Sample #3"

    ```xml
    --8<-- "tests/fixtures/xml/artists/art003.xml"
    ```

=== "Output"

    ```python
    --8<-- "tests/fixtures/xml/artists/metadata.py"
    ```

An element that has attributes or children in one place, and is empty or only text in
another, always becomes a class. The text goes in a `value` field. If the element has
children in one of the samples, `value` is optional and `None` when it's empty.

An element with `xsi:nil="true"` that never has any content also gets a `value` field,
`None` is written as nil.

## JSON Documents

```console
$ xsdata generate --package tests.fixtures.json.series tests/fixtures/json/series
```

=== "Sample #1"

    ```json
    --8<-- "tests/fixtures/json/series/show1.json"
    ```

=== "Sample #2"

    ```json
    --8<-- "tests/fixtures/json/series/show2.json"
    ```

=== "Output"

    ```python
    --8<-- "tests/fixtures/json/series/series.py"
    ```

- Numbers and booleans in quotes, like `"1"`, are also read as an `int`, `float` or
  `bool`, and written without the quotes.
- A number is written in quotes, if the field is a `str` because of another sample.
- A field that is an object in one place, and a text or empty in another, accepts both,
  like `Address | str`.
- A list with a `null` accepts `None` in the list, like `list[int | None]`.
