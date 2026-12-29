---
title: Convert big XML files to Parquet with Polars
description:
  Turn XML files that don't fit in memory into Parquet with python. Read the records one
  by one with xsdata and write them in batches with Polars.
---

# Big XML files to Parquet

Read the records of a big XML file one by one, and write them to Parquet in batches. The
memory stays low, no matter how big the file is, and the values already have the types
of the XML schema.

```console
$ pip install xsdata[cli,lxml] polars
$ xsdata generate schema.xsd --package books
```

```python
from itertools import islice

import polars as pl
from lxml import etree

from books import BookForm
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.parsers.handlers import LxmlEventHandler


def read(path):
    parser = XmlParser(handler=LxmlEventHandler)
    for _, element in etree.iterparse(path, tag="book"):
        yield parser.parse(element, BookForm)
        while element.getprevious() is not None:
            del element.getparent()[0]


def to_row(book):
    return {
        "id": book.id,
        "author": book.author,
        "title": book.title,
        "price": book.price,
        "pub_date": book.pub_date.to_date(),
    }


SCHEMA = {
    "id": pl.String,
    "author": pl.String,
    "title": pl.String,
    "price": pl.Float64,
    "pub_date": pl.Date,
}

rows = map(to_row, read("books.xml"))
number = 0
while batch := list(islice(rows, 10_000)):
    pl.DataFrame(batch, schema=SCHEMA).write_parquet(f"books-{number:05}.parquet")
    number += 1
```

- `tag` is the element of one record. If it has a namespace, write it as
  `{urn:books}book`.
- The `while` loop in `read` removes the records that are done, otherwise lxml keeps an
  empty element for each one.
- `SCHEMA` gives all the files the same column types, also when a column is empty in one
  batch.

Polars, DuckDB, pandas and Spark read all the files as one table:

```python
pl.scan_parquet("books-*.parquet").select(pl.col("price").mean()).collect()
```

## Nested records

A table is flat, and a record often isn't. Pick one of these for each list in a record:

- Write a second table with one row per item, and the id of the record in each row.
- Keep the list in one column. Polars and Parquet both support lists.

`dataclasses.asdict` turns a whole record into nested dictionaries. It's quick to try,
but you get all the fields and the types of xsdata, such as `XmlDate`, that Polars
doesn't know.

To validate the records while you read them, see
[the FAQ](../faq.md#why-are-invalid-documents-parsed-without-errors).
