# Fixtures

Everything is in a folder of what it's made from: `dtd`, `json`, `wsdl`, `xml` or `xsd`.
Each folder in there is a case. The tests in `tests/integration`, like
`test_xsd_cases.py`, generate its models, read and write every document, and check that
nothing got lost.

**Add a case when you need a schema or a document to show what your change does**, and
the samples and the W3C suite don't cover it yet. It goes next to the unit tests, and has
to fail without your change.

Look for a case that already shows the problem first. Extend or merge cases only if the
result still fails without each of the changes it covers, undo them one by one to check.
A merged case can pass and not guard anything.

- Name the case after the problem, like `xsd/empty_and_nil`.
- `schema.xsd`, `schema.dtd` or `schema.wsdl`: the smallest one that shows it, with a
  comment and the link to the pull request on top. The `xml` and `json` cases don't have
  one.
- One or more `.xml` or `.json` documents. In `wsdl`, name them after their class, like
  `CalculatorSoapAddInput.xml`.
  Write a document in one line if its spaces matter, they are ignored in an indented one.
- `.xsdata.xml`: only if the case needs options.

The models aren't committed, unless a test or a docs page needs them. For those, add an
empty `__init__.py`, and the test writes the models next to it.

`python` has the Python objects of the cases, and the models that the docs show.

Any other model is made in the test that needs it, or in `setUp`, with only the fields
that the test uses:

```python
Shape = make.model("Shape", name=make.element(str))
Circle = make.model("Circle", Shape, size=make.element(int | None, default=None))
```

There are no shared models, so a change in one test can't break another. The models are
gone when their test ends, that's why the factory refuses to make them at the top of a
file.

Changes that only show without a schema, in the SOAP client, the command line or an error
message only need a unit test.
