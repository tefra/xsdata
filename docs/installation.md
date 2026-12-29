# Installation

## Using pip

```console
pip install "xsdata[cli,lxml,soap]"
```

!!! hint

    - Install the cli requirements for the code generator
    - Install the soap requirements for the builtin wsdl client
    - Install lxml for enhanced performance and advanced features

## From repository

```console
pip install "xsdata[cli,lxml] @ git+https://github.com/tefra/xsdata"
```

## Using conda

```console
conda install -c conda-forge xsdata
```

## Verify installation

Verify installation using the cli entry point.

```console exec="1" source="console"
$ xsdata --help
```

## Shell completion

Complete the commands, the options and their values with the tab key. Add the line of
your shell to its startup file:

=== "zsh"

    ```console
    eval "$(_XSDATA_COMPLETE=zsh_source xsdata)"
    ```

=== "bash"

    ```console
    eval "$(_XSDATA_COMPLETE=bash_source xsdata)"
    ```

=== "fish"

    ```console
    _XSDATA_COMPLETE=fish_source xsdata | source
    ```

- If zsh says `command not found: compdef`, add `autoload -Uz compinit && compinit`
  above that line.
- Bash has to be 4.4 or newer, the one of macOS is older.

## Requirements

!!! Note "xsData relies on these awesome libraries and supports `python >= 3.11`"

    - [lxml](https://lxml.de/) - XML advanced features
    - [requests](https://requests.readthedocs.io/) - Webservice Default Transport
    - [click](https://click.palletsprojects.com/) - CLI entry point
    - [toposort](https://pypi.org/project/toposort/) - Resolve class ordering
    - [jinja2](https://jinja.palletsprojects.com/) - Code generation
    - [ruff](https://pypi.org/project/ruff/) - Code formatting
