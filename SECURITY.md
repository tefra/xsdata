# Security Policy

## Supported versions

Only the latest release receives security fixes.

## Reporting a vulnerability

Please don't report security issues in public issues, pull requests or discussions, and
don't send them by email.

Report them privately through
[GitHub private vulnerability reporting](https://github.com/tefra/xsdata/security/advisories/new).
Include the affected version, the steps to reproduce and the impact.

Reports are handled in a draft security advisory. Fixes are released before the advisory
is published, and reporters are credited in the advisory.

## Trust model

The XSD, WSDL and DTD files given to `xsdata generate` and `xsdata download` must come
from sources you trust, such as your own project or a vendor you have agreed to work
with. `xsdata download` fetches the URLs you name, so the content of those hosts is
trusted too.

The service named in a SOAP client's `Config.location` is trusted too, and so are the
redirects it returns.

Parsing untrusted XML or JSON at runtime is supported, but the caller is responsible for
configuring the parser for untrusted input. XInclude processing and external DTD loading
are off by default; keep them off for untrusted documents. The lxml handler doesn't
expand entities by default. The native handler expands internal entities within the
limits of the expat library that ships with Python.

Pass an explicit `clazz` when parsing untrusted input. Without one, the parser picks the
target model from the application's imported dataclasses based on the document's
contents. Model code such as `__post_init__` hooks and custom class factories belongs to
the application; reports that rely on what that code does with parsed values are out of
scope.

Field defaults and fixed values are part of the model's source code. The parser and the
serializers can show them in errors and output, so don't store secrets in them. Reports
that need a secret there are out of scope.

Reports that need an untrusted schema, host or generated-code input are out of scope and
will be closed without an advisory. Reports about the runtime parser's defaults are in
scope. Functional bugs in these cases are still welcome as regular issues.
