# Security

The [security policy](https://github.com/tefra/xsdata/blob/main/SECURITY.md) explains
how to report a vulnerability and what xsdata trusts.

## Code generation

The schemas, definitions and documents you pass to `xsdata generate` and
`xsdata download` must come from sources you trust. Both commands fetch every URL these
files reference.

## Parsing untrusted documents

The parsers accept untrusted XML and JSON, as long as you keep these settings:

- Leave [`load_dtd`](data_binding/basics.md#load_dtd),
  [`resolve_entities`](data_binding/basics.md#resolve_entities),
  [`huge_tree`](data_binding/basics.md#huge_tree) and
  [`process_xinclude`](data_binding/basics.md#process_xinclude) off, which is the
  default. An XInclude can read any local file or URL the document names.
- Use lxml 6.2.1 or newer, if you have it installed. With older versions a document can
  read local files or
  [crash Python](https://github.com/lxml/lxml/security/advisories/GHSA-59qx-3jjv-x996).
- Pass the target class. Without one, the parser picks a class from all the imported
  dataclasses that match the root element.
- Enable [`fail_on_unexpected_root`](data_binding/basics.md#fail_on_unexpected_root), to
  reject documents with a different root element than the target class.

Both XML handlers limit the element depth and the entity expansion. The native handler
stops at a depth of 256, and lxml applies the libxml2 limits.

Code that runs on parsed values, such as `__post_init__` hooks and a custom
[`class_factory`](data_binding/basics.md#class_factory), is your own. Treat the values
it receives as untrusted.
