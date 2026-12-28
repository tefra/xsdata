import re
import unicodedata
from functools import cache

from xsdata.codegen.unicode_blocks import UNICODE_BLOCKS

Range = tuple[int, int]
Ranges = tuple[Range, ...]

TOKEN = re.compile(r"\\[pP]\{[^}]*\}|\\.|.", re.DOTALL)
QUANTIFIER = re.compile(r"\{\d+(,\d*)?\}")
# What python or rust read differently in a character class
UNSAFE = re.compile(r"\\[^dDnrt\\|.\-^?*+{}()\[\]$]|-\[|--|&&|~~|\|\|")
DIGITS = {r"\p{Nd}": r"\d", r"\P{Nd}": r"\D"}
CONTROLS = {r"\n": "\n", r"\r": "\r", r"\t": "\t"}
MAX = 0x10FFFF
SURROGATES = ((0xD800, 0xDFFF),)

# https://www.w3.org/TR/xml/#NT-NameStartChar
NAME_START = (
    ":A-Z_a-z\xc0-\xd6\xd8-\xf6\xf8-\u02ff\u0370-\u037d\u037f-\u1fff\u200c-\u200d"
    "\u2070-\u218f\u2c00-\u2fef\u3001-\ud7ff\uf900-\ufdcf\ufdf0-\ufffd"
    "\U00010000-\U000effff"
)
CLASSES = {
    "s": r" \t\n\r",
    "i": NAME_START,
    "c": NAME_START + "\\-.0-9\xb7\u0300-\u036f\u203f-\u2040",
}
# Without the punctuation, separators and controls of the common blocks
WORD = (
    "^\0-#%-*,-/:;?@\\[-\\]_{}\x7f-\xa1\xab\xad\xb7\xbb\xbf\u2000-\u2043"
    "\u2045-\u2051\u2053-\u206f\u3000-\u3003\u3008-\u3011\u3014-\u301f"
)


@cache
def translate(pattern: str) -> str:
    r"""Translate an XSD pattern to a python regular expression.

    The result matches the whole value and doesn't use anything that the
    rust engine of pydantic doesn't support. It never rejects a valid value,
    but `.`, `\w` and `\p{L}` accept a few more characters, the exact ones
    take thousands of characters or make every pattern harder to read.

    Args:
        pattern: The XSD pattern

    Returns:
        The python regular expression.

    Raises:
        ValueError: If the XSD pattern is not valid.
    """
    tokens = _tokenize(pattern)
    result = ""
    previous = ""
    while tokens:
        token = tokens.pop()
        if token == "{":
            while tokens and token[-1] != "}":
                token += tokens.pop()
            if not QUANTIFIER.fullmatch(token):
                raise ValueError(f"Invalid quantifier {token}")

        if token[0] in "?*+{" and previous[:1] in ("?", "*", "+", "{", "("):
            raise ValueError(f"Invalid quantifier {token}")

        if token == "[":
            remaining = tokens.copy()
            parsed = _parse_class(tokens)
            source = "[" + "".join(reversed(remaining[len(tokens) :]))
            result += _render_class(*parsed) if UNSAFE.search(source) else source
        elif token in ("^", "$"):
            result += f"\\{token}"
        elif token in DIGITS.values():
            result += token
        elif _is_class(token):
            result += _render_class(False, [token])
        elif token[0] == "\\" and token not in CONTROLS:
            char = chr(_code(token))
            result += f"\\{char}" if char in r"\|.-^?*+{}()[]$" else char
        else:
            result += token

        previous = token

    regex = f"^(?:{result})$"
    try:
        re.compile(regex)
    except (re.error, OverflowError) as e:
        raise ValueError(str(e)) from e

    return regex


def _tokenize(pattern: str) -> list[str]:
    """Return the tokens in reverse, the next one is the last."""
    return [DIGITS.get(x, x) for x in reversed(TOKEN.findall(pattern))]


def _is_class(token: str) -> bool:
    return len(token) > 1 and token[1] in "sSiIcCdDwWpP"


def _code(token: str) -> int:
    if token in CONTROLS:
        return ord(CONTROLS[token])
    char = token[1:] if token[0] == "\\" else token
    if not char or (char != token and char.isalnum()):
        raise ValueError(f"Invalid escape {token}")
    return ord(char)


def _parse_class(tokens: list[str]) -> tuple[bool, list[str | Range]]:
    """Consume the tokens of a character class, after the opening bracket.

    Returns:
        If the class is negated, and its escapes and ranges. A subtraction is
        already applied to the ranges.
    """
    items: list[str | Range] = []
    negated = tokens[-1:] == ["^"]
    if negated:
        tokens.pop()

    while tokens:
        token = tokens.pop()
        if token == "]" and items:
            return negated, items

        if token == "-" and tokens[-1:] == ["["] and items:
            tokens.pop()
            subtracted = _class_ranges(*_parse_class(tokens))
            if not tokens or tokens.pop() != "]":
                raise ValueError("Invalid class subtraction")
            return False, [*_subtract(_class_ranges(negated, items), subtracted)]

        if token in ("[", "]"):
            raise ValueError(f"Invalid {token} in a character class")

        if _is_class(token):
            items.append(token)
            continue

        end = token
        if tokens[-1:] == ["-"] and tokens[-2:-1] not in ([], ["]"], ["["]):
            tokens.pop()
            end = tokens.pop()
            if _is_class(end) or _code(token) > _code(end):
                raise ValueError(f"Invalid range {token}-{end}")
        items.append((_code(token), _code(end)))

    raise ValueError("Unterminated character class")


def _class_ranges(
    negated: bool, items: list[str | Range], exact: bool = True
) -> Ranges:
    ranges = _merge(*(_item_ranges(item, exact) for item in items))
    return _invert(ranges) if negated else ranges


def _render_class(negated: bool, items: list[str | Range]) -> str:
    letters = ""
    if r"\p{L}" in items and not negated:
        # \w is every letter, every number and the underscore
        underscore = (ord("_"), ord("_"))
        excluded = "" if r"\p{N}" in items else r"\d"
        excluded += "" if underscore in items else "_"
        letters = rf"[^\W{excluded}]" if excluded else r"\w"
        items = [x for x in items if x not in (r"\p{L}", r"\p{N}", underscore)]
        if not items:
            return letters
    elif len(items) == 1 or not any(isinstance(x, str) for x in items):
        return _render_ranges(_class_ranges(negated, items, negated))

    body = "^" if negated else ""
    for item in items:
        if isinstance(item, str) and item in DIGITS.values():
            body += item
        else:
            body += _render_body(_item_ranges(item, negated))

    if letters == r"\w":
        return f"[{letters}{body}]"
    return f"(?:{letters}|[{body}])" if letters else f"[{body}]"


def _render_ranges(ranges: Ranges) -> str:
    included = _render_body(ranges)
    excluded = _render_body(_invert(ranges))
    if not included or (excluded and len(excluded) < len(included)):
        return f"[^{excluded}]"
    return f"[{included}]"


def _render_body(ranges: Ranges) -> str:
    result = ""
    for start, end in _subtract(ranges, SURROGATES):
        result += _render_code(start)
        if end > start:
            result += "-" if end > start + 1 else ""
            result += _render_code(end)
    return result


def _render_code(code: int) -> str:
    char = chr(code)
    if char in r"\]^-[&|~":
        return f"\\{char}"
    return char.encode("unicode_escape").decode()


def _item_ranges(item: str | Range, exact: bool) -> Ranges:
    if not isinstance(item, str):
        return (item,)

    kind = item[1].lower()
    if item == r"\w" and not exact:
        ranges = _parse_ranges(WORD)
    elif kind in CLASSES:
        ranges = _parse_ranges(CLASSES[kind])
    elif kind == "d":
        ranges = _property("Nd")
    elif kind == "w":
        ranges = _invert(_merge(*map(_property, "PZC")))
    else:
        ranges = _property(item[3:-1])

    return _invert(ranges) if item[1].isupper() else ranges


@cache
def _parse_ranges(body: str) -> Ranges:
    return _class_ranges(*_parse_class(_tokenize(f"{body}]")))


@cache
def _categories() -> dict[str, list[Range]]:
    result: dict[str, list[Range]] = {}
    for code in range(MAX + 1):
        ranges = result.setdefault(unicodedata.category(chr(code)), [])
        if ranges and ranges[-1][1] == code - 1:
            ranges[-1] = (ranges[-1][0], code)
        else:
            ranges.append((code, code))
    return result


@cache
def _property(name: str) -> Ranges:
    if name.startswith("Is"):
        ranges = UNICODE_BLOCKS.get(name[2:], ())
    else:
        categories = _categories().items()
        ranges = _merge(*(x for key, x in categories if name and key.startswith(name)))

    if not ranges:
        raise ValueError(f"Unknown unicode property {name}")
    return ranges


def _merge(*groups: Ranges | list[Range]) -> Ranges:
    result: list[Range] = []
    for start, end in sorted(x for group in groups for x in group):
        if result and start <= result[-1][1] + 1:
            result[-1] = (result[-1][0], max(end, result[-1][1]))
        else:
            result.append((start, end))
    return tuple(result)


def _invert(ranges: Ranges) -> Ranges:
    result = []
    position = 0
    for start, end in _merge(ranges):
        if start > position:
            result.append((position, start - 1))
        position = end + 1
    if position <= MAX:
        result.append((position, MAX))
    return tuple(result)


def _subtract(ranges: Ranges, others: Ranges) -> Ranges:
    return _invert(_merge(_invert(ranges), others))
