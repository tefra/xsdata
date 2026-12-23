import datetime
import re
from calendar import isleap
from collections.abc import Callable, Iterator
from functools import cache
from typing import Any

# The lexical forms of https://www.w3.org/TR/xmlschema11-2/#dateTime
# The validate functions check the ranges.
DATE_PATTERNS = {
    "%Y": r"(-?(?:[1-9][0-9]{3,}|0[0-9]{3}))",
    "%m": r"([0-9]{2})",
    "%d": r"([0-9]{2})",
    "%H": r"([0-9]{2})",
    "%M": r"([0-9]{2})",
    "%S": r"([0-9]{2})(?:\.([0-9]{1,9}))?",
    "%z": r"(Z|[+-][0-9]{2}:[0-5][0-9])?",
}

# Copied from calendar.monthlen for some reason it's not exported
mdays = [0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def parse_date_args(value: Any, fmt: str) -> Iterator[Any]:
    """Parse the fmt args from the value."""
    if not isinstance(value, str):
        raise ValueError("")

    value = value.strip(" \t\n\r")
    pattern, converters = compile_format(fmt)
    match = pattern.fullmatch(value)
    if match is None:
        raise ValueError(f"String '{value}' does not match format '{fmt}'")

    groups = match.groups()
    return (convert(raw) for convert, raw in zip(converters, groups, strict=True))


def parse_fractional_second(value: str | None) -> int:
    """Convert the fractional second digits to nanoseconds."""
    return int(value.ljust(9, "0")) if value else 0


def parse_offset(value: str | None) -> int | None:
    """Convert the xml timezone offset to signed minutes."""
    if value is None:
        return None

    if value == "Z":
        return 0

    minutes = int(value[1:3]) * 60 + int(value[4:])
    return -minutes if value[0] == "-" else minutes


DATE_CONVERTERS: dict[str, tuple[Callable, ...]] = {
    "%S": (int, parse_fractional_second),
    "%z": (parse_offset,),
}


@cache
def compile_format(fmt: str) -> tuple[re.Pattern, tuple[Callable, ...]]:
    """Return the pattern of the format and a converter for each group."""
    pattern = fmt
    converters: list[Callable] = []
    for var in re.findall("%[a-zA-Z]", fmt):
        if var in DATE_PATTERNS:
            pattern = pattern.replace(var, DATE_PATTERNS[var])
            converters.extend(DATE_CONVERTERS.get(var, (int,)))

    return re.compile(pattern), tuple(converters)


def calculate_timezone(offset: int | None) -> datetime.timezone | None:
    """Return a timezone instance by the given hours offset."""
    if offset is None:
        return None

    if offset == 0:
        return datetime.UTC

    return datetime.timezone(datetime.timedelta(minutes=offset))


def calculate_offset(obj: datetime.time | datetime.datetime) -> int | None:
    """Convert the datetime offset to signed minutes."""
    offset = obj.utcoffset()
    if offset is None:
        return None

    minutes = int(offset.total_seconds() // 60)
    validate_offset(minutes)
    return minutes


def format_date(year: int, month: int, day: int) -> str:
    """Return a xml formatted signed date."""
    if year < 0:
        year = -year
        sign = "-"
    else:
        sign = ""

    return f"{sign}{year:04d}-{month:02d}-{day:02d}"


def format_time(hour: int, minute: int, second: int, fractional_second: int) -> str:
    """Return a xml formatted time."""
    if not fractional_second:
        return f"{hour:02d}:{minute:02d}:{second:02d}"

    microsecond, nano = divmod(fractional_second, 1000)
    if nano:
        return f"{hour:02d}:{minute:02d}:{second:02d}.{fractional_second:09d}"

    milli, micro = divmod(microsecond, 1000)
    if micro:
        return f"{hour:02d}:{minute:02d}:{second:02d}.{microsecond:06d}"

    return f"{hour:02d}:{minute:02d}:{second:02d}.{milli:03d}"


def format_offset(offset: int | None) -> str:
    """Return a xml formatted time offset."""
    if offset is None:
        return ""

    if offset == 0:
        return "Z"

    if offset < 0:
        sign = "-"
        offset = -offset
    else:
        sign = "+"

    hh, mm = divmod(offset, 60)

    return f"{sign}{hh:02d}:{mm:02d}"


def monthlen(year: int, month: int) -> int:
    """Return the number of days for a specific month and year."""
    return mdays[month] + (month == 2 and isleap(year))


def validate_date(year: int, month: int, day: int) -> None:
    """Validate the given year, month day is a valid date."""
    if not 1 <= month <= 12:
        raise ValueError("Month must be in 1..12")

    max_days = monthlen(year, month)
    if not 1 <= day <= max_days:
        raise ValueError(f"Day must be in 1..{max_days}")


def validate_time(hour: int, minute: int, second: int, franctional_second: int) -> None:
    """Validate the time args are valid."""
    if not 0 <= hour <= 24:
        raise ValueError("Hour must be in 0..24")

    if hour == 24 and (minute != 0 or second != 0 or franctional_second != 0):
        raise ValueError("Day time exceeded")

    if not 0 <= minute <= 59:
        raise ValueError("Minute must be in 0..59")

    if not 0 <= second <= 59:
        raise ValueError("Second must be in 0..59")

    if not 0 <= franctional_second <= 999999999:
        raise ValueError("Fractional second must be in 0..999999999")


def validate_offset(offset: int | None) -> None:
    """Validate the timezone offset minutes are in -14:00..+14:00.

    https://www.w3.org/TR/xmlschema11-2/#nt-tzFrag
    """
    if offset is not None and not -840 <= offset <= 840:
        raise ValueError("Offset must be in -14:00..+14:00")
