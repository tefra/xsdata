from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from xsdata.formats.types import T


@dataclass
class ParserConfig:
    """Parsing configuration options.

    Not all options are applicable for both xml and json documents.

    Args:
        base_url: Specify a base URL when parsing from memory, and
            you need support for relative links e.g. xinclude
        load_dtd: Enable loading external dtd (lxml only)
        resolve_entities: Enable resolving external entities (lxml only)
        process_xinclude: Enable xinclude statements processing
        class_factory: Override default object instantiation,
            which is up to the class type of the models
        fail_on_unknown_properties: Skip unknown properties or fail with exception
        fail_on_unknown_attributes: Skip unknown XML attributes or fail with exception
        fail_on_converter_warnings: Turn converter warnings to exceptions
        fail_on_unexpected_root: Fail if the root element name doesn't match
            the target class, xml only
        globalns: Dictionary containing global variables to extend or
            overwrite for typing
        recover: Read what it can from broken XML, instead of failing (lxml only)
        huge_tree: Read texts and attributes over 10 MB (lxml only)
        on_skip: Called with the class and the path of each unknown element
            or attribute the parser skips, xml only
    """

    base_url: str | None = None
    load_dtd: bool = False
    resolve_entities: bool = False
    process_xinclude: bool = False
    class_factory: Callable[[type[T], dict[str, Any]], T] | None = None
    fail_on_unknown_properties: bool = True
    fail_on_unknown_attributes: bool = False
    fail_on_converter_warnings: bool = False
    fail_on_unexpected_root: bool = False
    globalns: dict[str, Callable] | None = None
    recover: bool = False
    huge_tree: bool = False
    on_skip: Callable[[type, str], None] | None = None
