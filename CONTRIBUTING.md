# Contributing

Bug reports and pull requests are welcome. For a new feature or option, open an issue
first. Report security problems as the [security policy](SECURITY.md) says.

## Setup

```console
$ git clone https://github.com/tefra/xsdata
$ cd xsdata
$ mise run install
$ pre-commit install
```

Without [mise](https://mise.jdx.dev), create a virtual environment with Python 3.11 or
newer and run `pip install -e ".[cli,lxml,soap,docs,test]"`.

## Tests

```console
$ pytest --doctest-glob="docs/*.md"
$ pre-commit run --all-files
```

- Extend an existing test before you add a new one.
- A fix needs a test that fails without it.
- If you need a schema or a document to show the change, add a
  [case](tests/fixtures/README.md).
- The tests write generated code over the files in `tests/fixtures`. Commit the changes
  you expect.

## What makes a good fix

- It starts from a valid schema or document, best a real one.
- It follows the XML Schema spec, also when xsdata was more lenient before.

## Samples and W3C suites

CI runs every pull request against
[real schemas](https://github.com/tefra/xsdata-samples) and the
[W3C test suite](https://github.com/tefra/xsdata-w3c-tests), and comments when the
generated code or the written documents change. To see that earlier, clone them next to
xsdata and follow the setup in their README.

They install xsdata from `main`. Install your checkout over it, in the environment of
the suite. With mise:

```console
$ uv pip install -e "../xsdata[cli,lxml]"
```

Without mise:

```console
$ pip install -e "../xsdata[cli,lxml]"
```

Run one of the samples, in `xsdata-samples`:

```console
$ inv ubl
$ git status
```

Or the W3C suite, in `xsdata-w3c-tests`:

```console
$ pytest -n auto --mode build
$ pytest -n auto --mode xsd --save-output
$ git status
```

The outputs are committed, so `git status` shows what your change does to them. If you
expect the changes, open a pull request there too and link it from yours.
