import re
import sys
import textwrap
from collections.abc import Iterable
from dataclasses import replace

from xsdata.formats.dataclass.models.generics import AnyElement
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.serializers.config import SerializerConfig
from xsdata.utils.namespaces import local_name

INLINE_TAGS = frozenset(
    [
        "a",
        "abbr",
        "b",
        "cite",
        "code",
        "em",
        "i",
        "kbd",
        "q",
        "samp",
        "small",
        "span",
        "strong",
        "sub",
        "sup",
        "tt",
        "u",
        "var",
    ]
)
HTML_TAGS = INLINE_TAGS.union(
    [
        "blockquote",
        "body",
        "br",
        "dd",
        "div",
        "dl",
        "dt",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "hr",
        "html",
        "li",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "tbody",
        "td",
        "th",
        "thead",
        "tr",
        "ul",
    ]
)
serializer = XmlSerializer(config=SerializerConfig(indent="  ", xml_declaration=False))
MARKER = r"(?:[-*•]|\d+[.)])\s"


def plain_text(content: Iterable[object]) -> str:
    """Convert mixed content to text with blank lines between paragraphs.

    The html list items and the fields of structured documentation
    start with a dash on their own line. Other elements inside a text
    are examples and stay xml.
    """
    items = [x for x in content if isinstance(x, (str, AnyElement))]
    has_text = any(x.strip() for x in items if isinstance(x, str)) or any(
        x.tail and x.tail.strip() for x in items if isinstance(x, AnyElement)
    )
    fields = [x for x in items if isinstance(x, AnyElement) and is_field(x)]
    result = ""
    glued = False
    for item in items:
        if isinstance(item, str):
            result += item
            continue

        name = local_name(item.qname or "")
        is_example = name not in HTML_TAGS and (
            has_text or (bool(item.attributes) and not item.text and not item.children)
        )
        is_inline = is_example or name in INLINE_TAGS
        if glued and is_inline:
            # The parser drops the line breaks between elements
            result += " "

        body = plain_text([item.text or "", *item.children])
        if is_example:
            result += to_xml(item)
        elif name == "a":
            result += link(body, item.attributes.get("href", ""))
        elif is_inline:
            result += body
        elif name == "dt":
            result += f"\n\n{body.strip()}: "
        elif name == "dd":
            result += f"{body.strip()}\n\n"
        elif name == "li":
            result += f"\n- {' '.join(body.split())}"
        elif len(fields) > 1 and is_field(item):
            result += f"\n- {name}: {' '.join(body.split())}"
        else:
            result += f"\n\n{body}\n\n"

        result += item.tail or ""
        glued = is_inline and not item.tail

    return result


def to_xml(element: AnyElement) -> str:
    """Return the element as xml, without its tail."""
    # The serializer only writes the real tag of generic elements inside others
    parent = AnyElement(children=[replace(element, tail=None)])
    xml = serializer.render(parent).strip()
    return xml.removeprefix("<AnyElement>").removesuffix("</AnyElement>").strip()


def is_field(element: AnyElement) -> bool:
    """Return whether the element is a named value, not html or a container."""
    name = local_name(element.qname or "")
    return name not in HTML_TAGS and not element.children and bool(element.text)


def link(label: str, href: str) -> str:
    """Return the link label, followed by the url if it's not the same."""
    if "://" not in href or href.strip() == label.strip():
        return label

    return f"{label} ({href})"


def clean(string: str | None, escape: bool = True) -> str:
    """Strip the lines and escape what can't be inside a docstring.

    Args:
        string: The documentation text
        escape: Whether to escape backslashes, not needed if the text is
            going to be rendered as a string literal.
    """
    if not string:
        return ""

    if escape:
        string = string.replace("\\", "\\\\")

    lines = (line.strip() for line in string.replace('"""', "'''").splitlines())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def split_blocks(string: str) -> list[str]:
    """Split the text into paragraphs and list items."""
    blocks: list[str] = []
    for paragraph in re.split(r"\n\s*\n", string):
        # A single marker is more likely a dash or a number in a wrapped sentence
        is_list = len(re.findall(rf"^\s*{MARKER}", paragraph, re.MULTILINE)) > 1
        parts = re.split(rf"\n(?=\s*{MARKER})", paragraph) if is_list else [paragraph]
        for part in parts:
            block = " ".join(part.split())
            if blocks and not re.search(r"\w", block):
                blocks[-1] = f"{blocks[-1]} {block}".strip()
            elif block:
                blocks.append(block)

    return blocks


def split_summary(blocks: list[str]) -> list[str]:
    """Move the first sentence to its own paragraph."""
    if not blocks or re.match(MARKER, blocks[0]):
        return blocks

    first, *rest = blocks
    sentence_end = r"(?<!\be\.g\.)(?<!\bi\.e\.)(?<=[.!?]) (?=[A-Z])"
    sentences = re.split(sentence_end, first, maxsplit=1)
    return [*sentences, *rest]


def end_sentence(blocks: list[str]) -> list[str]:
    """Add a period to the last paragraph if it has no punctuation."""
    if not blocks or blocks[-1][-1] in ".!?:" or re.match(MARKER, blocks[-1]):
        return blocks

    return [*blocks[:-1], f"{blocks[-1]}."]


def wrap(blocks: list[str], width: int, indent: str = "") -> str:
    """Wrap the blocks, with a blank line around paragraphs and lists.

    Args:
        blocks: The paragraphs and list items
        width: The max line length
        indent: The indentation of all the lines but the first
    """
    result = ""
    after_item = False
    for block in blocks:
        marker = re.match(MARKER, block)
        lines = textwrap.wrap(
            block,
            width=width,
            initial_indent=indent if result else "",
            subsequent_indent=indent + " " * len(marker[0] if marker else ""),
            break_long_words=False,
            break_on_hyphens=False,
        )
        if result:
            result += "\n" if marker and after_item else "\n\n"

        result += "\n".join(lines)
        after_item = bool(marker)

    return result


def unwrap(string: str | None) -> str:
    """Join the lines of every paragraph and list item, for string literals."""
    return wrap(split_blocks(clean(string, escape=False)), sys.maxsize)
