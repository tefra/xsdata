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

Parsing untrusted XML or JSON at runtime is supported, but the caller is responsible for
configuring the parser for untrusted input. XInclude processing, external DTD loading
and entity resolution are off by default; keep them off for untrusted documents.

Reports that need an untrusted schema, host or generated-code input are out of scope and
will be closed without an advisory. Reports about the runtime parser's defaults are in
scope. Functional bugs in these cases are still welcome as regular issues.
