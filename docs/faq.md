# Frequently Asked Questions

## How can I compare output results between versions?

See the [`--include-header`](codegen/config.md#includeheader) config.

## Why are elements out of order?

See the [`--compound-fields`](codegen/config.md#compoundfields) config.

## Why are non-nullable fields marked as optional?

A TypeError is raised if a [dataclasses][] field without a default value follows a field
with a default value. Since Python 3.11+ is required, xsdata always generates
dataclasses with `kw_only=True`, which resolves this issue.

## Why does pyright report `Meta` overrides?

Pyright reports `reportIncompatibleVariableOverride` when a generated subclass declares
its own `Meta` class. Each `Meta` only applies to the class that declares it, so a
generated `Meta` never extends the parent's `Meta`. Disable the rule for the generated
package in your pyright config, with `root` set to the package path.

```toml
[tool.pyright]
executionEnvironments = [
  { root = "generated", reportIncompatibleVariableOverride = false },
  { root = "." },
]
```
