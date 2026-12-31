---
title: XML data binding for Python with dataclasses
description:
  Generate typed Python dataclasses from XML schemas, WSDL, DTD, XML or JSON, and use
  them to read and write XML and JSON documents.
---

--8<-- "./README.md"

## Naive in name only

For almost seven years the title of this page was "Naive XML Bindings for python". The
W3C XML Schema is complicated for a good reason: it has to support any API design. When
you only read and write XML, you don't care about most of that. So xsData started in
2019 with one big assumption:

> All xs:schema elements are classes everything else is either noise or class properties

The idea is still there: you get simple classes, not a copy of the schema. The shortcuts
that gave wrong results are mostly gone. xsData has run the valid tests of the
[W3C XML Schema test suite](https://github.com/tefra/xsdata-w3c-tests) since early 2020.
Each test reads a document, writes it again and validates the result. In April 2020, 55
of the 14,675 tests failed. In December 2026 it's 6 of 14,692. The [samples](samples.md)
do the same with real standards and documents.

**Update, seven years later (2026-12-31):** Claude changed my mind, a bit. The unnamed
types inside the groups you use are classes too.
