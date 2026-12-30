# Fixtures

Everything is in a folder of what it's made from: `dtd`, `json`, `wsdl`, `xml` or `xsd`.
Each folder in there is a case. `tests/integration/test_cases.py` generates its models,
reads and writes every document, and checks that nothing got lost.

**Add a case when you need a schema or a document to show what your change does**, next to
the unit tests, even if the samples or the W3C suite already cover it. It has to fail
without your change.

- Name the case after the problem, like `xsd/empty_and_nil`.
- `schema.xsd`, `schema.dtd` or `schema.wsdl`: the smallest one that shows it, with a
  comment and the link to the pull request on top. The `xml` and `json` cases don't have
  one.
- One or more `.xml` or `.json` documents. In `wsdl`, name them after their class, like
  `CalculatorSoapAddInput.xml`.
- `.xsdata.xml`: only if the case needs options.

The models aren't committed, unless a test or a docs page needs them. For those, add an
empty `__init__.py`, and the test writes the models next to it.

`python` has the handwritten models, and the ones that no case generates. Changes that
only show with handwritten models, in the SOAP client, the command line or an error
message only need a unit test.
