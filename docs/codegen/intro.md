# Introduction

The code generator works with:

- XML Schemas v1.0 & v1.1
- WSDL v1.1 definitions with SOAP v1.1 & v1.2 bindings
- DTD external definitions
- Directly from XML and JSON Documents

The [xsdata.codegen.transformer][xsdata.codegen.transformer] will detect and switch
parsers based on the resource extension, or on the content if the extension is unknown.
Before you start make sure the cli requirements are installed.

```console
$ pip install "xsdata[cli]"
```

## Command Line Tool

```console exec="1" source="console"
$ xsdata generate --help
```

## Use a directory as source

You can instruct the cli to search all subdirectories recursively with the
`-r, --recursive` flag.

```console
$ xsdata generate project/schemas
$ xsdata generate project/schemas --recursive
```

The cli picks up files with the `wsdl`, `xsd`, `dtd`, `xml` and `json` extensions. Use
`--extensions` to pick up only some of them.

```console
$ xsdata generate project/schemas --recursive --extensions xsd,wsdl
```

## Use a filename or URI as source

```console
$ xsdata generate project/schemas/feed.xsd
$ xsdata generate http://www.gstatic.com/localfeed/local_feed.xsd
```

## Use multiple sources

Pass more than one file, URI or directory to generate all the models in one run. Use it
when the main schema doesn't import all the others, e.g. when the members of a
substitution group are in separate schemas.

```console
$ xsdata generate project/schemas/feed.xsd project/schemas/extensions.xsd
```

If the schemas depend on each other, the default structure style can fail with a
circular dependencies error. See [how to fix it](config.md#circular-dependencies-found).

## Keep the models reproducible

Keep everything you need to generate the models again next to them, for example for the
next version of the schemas. Download the schemas once and commit them:

```console
$ xsdata download https://example.com/order.xsd -o schemas
```

Put your options in a [configuration file](config.md#create-or-update), and commit it
together with a script that generates the models:

```bash
#!/bin/sh
# Schemas: https://example.com/order.xsd
set -e
pip install "xsdata[cli]==26.12" "ruff==0.17.8"
xsdata generate schemas --recursive
```

Pin the versions of xsdata and ruff, other versions can write different code. If you
change the schemas or the models by hand, add those steps to the script too.

To notice in CI when the models are out of date, run the script and compare the result
with the commit. Here the script is `generate.sh` and the models are in `shop`:

```console
$ sh generate.sh
$ git add shop
$ git diff --cached --exit-code -- shop
```

The last command prints the differences and fails if there are any. To notice models
that are no longer generated, delete the folder at the start of the script, unless it
has code you wrote by hand.

## Cache and debug

The `--cache` flag saves the parsed sources in `~/.cache/xsdata` and loads them from
there on the next run. When a local source changes, or a file it includes or imports,
all of them are loaded again. Changes in remote sources, or in files that a DTD
includes, aren't noticed. Delete the `*.cache` file to load them again.

The `--debug` flag prints debug messages, including how long each step took.

```console
$ xsdata generate project/schemas --cache --debug
```
