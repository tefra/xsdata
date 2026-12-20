from datetime import datetime, timedelta, timezone
from unittest import TestCase

from xsdata.utils.dates import (
    calculate_offset,
    parse_date_args,
    validate_date,
    validate_offset,
    validate_time,
)


class DatesUtilsTests(TestCase):
    def test_parse_date_args(self) -> None:
        args = parse_date_args("2002-01-02T12:14:30-01:22", "%Y-%m-%dT%H:%M:%S%z")

        self.assertEqual(2002, next(args))
        self.assertEqual(1, next(args))
        self.assertEqual(2, next(args))
        self.assertEqual(12, next(args))
        self.assertEqual(14, next(args))
        self.assertEqual(30, next(args))
        self.assertEqual(0, next(args))
        self.assertEqual(-82, next(args))
        self.assertIsNone(next(args, None))

    def test_parse_date_args_microsecond(self) -> None:
        args = parse_date_args("55.1345", "%S")

        self.assertEqual(55, next(args))
        self.assertEqual(134500000, next(args))
        self.assertIsNone(next(args, None))

    def test_parse_date_args_nanosecond(self) -> None:
        args = parse_date_args("55.1345678", "%S")

        self.assertEqual(55, next(args))
        self.assertEqual(134567800, next(args))
        self.assertIsNone(next(args, None))

    def test_parse_date_args_year(self) -> None:
        args = parse_date_args("-1970-05", "%Y-%m")

        self.assertEqual(-1970, next(args))
        self.assertEqual(5, next(args))
        self.assertIsNone(next(args, None))

        args = parse_date_args("0009", "%Y")
        self.assertEqual(9, next(args))

        args = parse_date_args("0099", "%Y")
        self.assertEqual(99, next(args))

        args = parse_date_args("0999", "%Y")
        self.assertEqual(999, next(args))

        args = parse_date_args("9999", "%Y")
        self.assertEqual(9999, next(args))

        args = parse_date_args("12002", "%Y")
        self.assertEqual(12002, next(args))

        with self.assertRaises(ValueError):
            next(parse_date_args("09999", "%Y"))

        with self.assertRaises(ValueError):
            next(parse_date_args("00999", "%Y"))

        with self.assertRaises(ValueError):
            next(parse_date_args("00099", "%Y"))

        with self.assertRaises(ValueError):
            next(parse_date_args("00009", "%Y"))

        # 0000 is 1 BCE in XSD 1.1, so -0000 is not a valid year.
        args = parse_date_args("0000", "%Y")
        self.assertEqual(0, next(args))

        args = parse_date_args("-0001", "%Y")
        self.assertEqual(-1, next(args))

        with self.assertRaises(ValueError):
            next(parse_date_args("-0000", "%Y"))

    def test_parse_date_args_utc_timezone(self) -> None:
        args = parse_date_args("Z", "%z")

        self.assertEqual(0, next(args))
        self.assertIsNone(next(args, None))

    def test_parse_date_args_optional_timezone(self) -> None:
        args = parse_date_args("2020", "%Y%z")

        self.assertEqual(2020, next(args))
        self.assertIsNone(None, next(args))
        self.assertIsNone(next(args, None))

    def test_parse_date_args_trim_input(self) -> None:
        args = parse_date_args("\n Z ", "%z")

        self.assertEqual(0, next(args))
        self.assertIsNone(next(args, None))

    def test_parse_date_args_raises_value_error(self) -> None:
        cases = {
            "2002-12-01": "%F",  # Unknown var
            "2002-01-01": "%Y",  # Mismatch format
            "2002-1-01": "%Y",  # Minimum required digits
            "2002": "%Y-%M",  # Run out of value
            "$": "%z",  # Unknown timezone
            "2002-+1-01": "%Y-%m-%d",  # Sign is not a digit
            "2002-12-0 1": "%Y-%m-%d",  # Whitespace is not a digit
            "\u00a02002-12-01": "%Y-%m-%d",  # Not XML whitespace
            "2002-12-01\x0b": "%Y-%m-%d",  # Not XML whitespace
            "\x852002-12-01": "%Y-%m-%d",  # Not XML whitespace
            "12:3 :00": "%H:%M:%S",  # Whitespace is not a digit
            "2002-12-01+5:+3": "%Y-%m-%d%z",  # Sign in offset
            "2002-12-0\u0661": "%Y-%m-%d",  # Non ascii digit
            "+2024-01-01": "%Y-%m-%d",  # Sign in year
            "200 -01-01": "%Y-%m-%d",  # Whitespace in year
            "2_002-01-01": "%Y-%m-%d",  # Underscore in year
            "\u0662\u0660\u0660\u0662-01-01": "%Y-%m-%d",  # Non ascii year
            "2002\u0661-01-01": "%Y-%m-%d",  # Non ascii digit after year
            "12:00:00.\u0665": "%H:%M:%S",  # Non ascii fractional second
            "12:00:00.": "%H:%M:%S",  # Dot without fractional digits
            "12:00:00.Z": "%H:%M:%S%z",  # Dot without fractional digits
            "+13:60": "%z",  # Offset minutes above 59
        }

        for value, fmt in cases.items():
            with self.assertRaises(ValueError, msg=f"{value} ({fmt})") as cm:
                list(parse_date_args(value, fmt))

            self.assertEqual(
                f"String '{value}' does not match format '{fmt}'", str(cm.exception)
            )

    def test_validate_date(self) -> None:
        invalid = {
            (0, 0, 0): "Month must be in 1..12",
            (0, 2, 0): "Day must be in 1..29",
            (2003, 2, 29): "Day must be in 1..28",
        }

        for args, msg in invalid.items():
            with self.assertRaises(ValueError) as cm:
                validate_date(*args)

            self.assertEqual(msg, str(cm.exception))

    def test_validate_time(self) -> None:
        invalid = {
            (-1, 0, 0, 0): "Hour must be in 0..24",
            (25, 0, 0, 0): "Hour must be in 0..24",
            (24, 1, 0, 0): "Day time exceeded",
            (24, 0, 1, 0): "Day time exceeded",
            (24, 0, 0, 1): "Day time exceeded",
            (23, -1, 0, 1): "Minute must be in 0..59",
            (23, 66, 0, 1): "Minute must be in 0..59",
            (23, 59, -1, 1): "Second must be in 0..59",
            (23, 59, 60, 1): "Second must be in 0..59",
            (23, 59, 59, -1): "Fractional second must be in 0..999999999",
            (23, 59, 59, 1000000000): "Fractional second must be in 0..999999999",
        }

        for args, msg in invalid.items():
            with self.assertRaises(ValueError) as cm:
                validate_time(*args)

            self.assertEqual(msg, str(cm.exception))

    def test_validate_offset(self) -> None:
        for offset in (None, 0, -840, 840):
            validate_offset(offset)

        for offset in (-841, 841):
            with self.assertRaises(ValueError) as cm:
                validate_offset(offset)

            self.assertEqual("Offset must be in -14:00..+14:00", str(cm.exception))

    def test_calculate_offset(self) -> None:
        tz = timezone(timedelta(hours=-5, minutes=-30))
        self.assertEqual(-330, calculate_offset(datetime(2000, 1, 1, tzinfo=tz)))
        self.assertIsNone(calculate_offset(datetime(2000, 1, 1)))

        tz = timezone(timedelta(hours=15))
        with self.assertRaises(ValueError):
            calculate_offset(datetime(2000, 1, 1, tzinfo=tz))
