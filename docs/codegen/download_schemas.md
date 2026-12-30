# Download Schemas

Generating from remote resources is not a great idea, the cli includes a command to
download schemas, wsdl and dtd files locally. The command will download any included
files recursively, and mirror the host and path of each one under the output directory.
Query strings become part of the file name, `service.svc?wsdl=wsdl0` is saved as
`service_wsdl_wsdl0.svc`. DTDs require `lxml`.

```console exec="1" source="console"
$ xsdata download --help
```

**Example**

```console
❯ xsdata download https://www.w3.org/Math/XMLSchema/mathml3/mathml3.xsd -o ~/schemas
========= xsdata v26.12 / Python 3.11.15 / Platform darwin =========

Fetching https://www.w3.org/Math/XMLSchema/mathml3/mathml3.xsd
Fetching https://www.w3.org/Math/XMLSchema/mathml3/mathml3-content.xsd
Fetching https://www.w3.org/Math/XMLSchema/mathml3/mathml3-strict-content.xsd
Writing /Users/chris/schemas/www.w3.org/Math/XMLSchema/mathml3/mathml3-strict-content.xsd
Writing /Users/chris/schemas/www.w3.org/Math/XMLSchema/mathml3/mathml3-content.xsd
Fetching https://www.w3.org/Math/XMLSchema/mathml3/mathml3-presentation.xsd
Writing /Users/chris/schemas/www.w3.org/Math/XMLSchema/mathml3/mathml3-presentation.xsd
Fetching https://www.w3.org/Math/XMLSchema/mathml3/mathml3-common.xsd
Writing /Users/chris/schemas/www.w3.org/Math/XMLSchema/mathml3/mathml3-common.xsd
Writing /Users/chris/schemas/www.w3.org/Math/XMLSchema/mathml3/mathml3.xsd
```
