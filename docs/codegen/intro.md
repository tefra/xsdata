# Introduction

The code generator works with:

- XML Schemas v1.0 & v1.1
- WSDL v1.1 definitions with SOAP v1.1 bindings
- DTD external definitions
- Directly from XML and JSON Documents

The [xsdata.codegen.transformer][xsdata.codegen.transformer] will detect and switch
parsers based on the resource extension otherwise it will do some heuristic content
searches. Before you start make sure the cli requirements are installed.

```console
$ pip install xsdata[cli]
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

If the schemas depend on each other, the default structure style fails with a circular
dependencies error. Use `--structure-style clusters` or `single-package` instead.

## Cache and debug

The `--cache` flag saves the parsed sources in `~/.cache/xsdata` and loads them from
there on the next run. The cache key is the xsdata version and the source URIs, not
their content. Delete the `*.cache` file after you change a source.

The `--debug` flag prints debug messages, including how long each step took.

```console
$ xsdata generate project/schemas --cache --debug
```
