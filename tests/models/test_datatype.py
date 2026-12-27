from datetime import UTC, date, datetime, time, timedelta, timezone
from itertools import pairwise
from unittest import TestCase, mock
from zoneinfo import ZoneInfo

from xsdata.models.datatype import XmlDate, XmlDateTime, XmlDuration, XmlPeriod, XmlTime


def filter_none(mapping: dict) -> dict:
    return {k: v for k, v in mapping.items() if v is not None}


class XmlDateTests(TestCase):
    def test_from_string(self) -> None:
        examples = {
            "2002-01-01-00:00": XmlDate(2002, 1, 1, 0),
            "2002-01-01-02:15": XmlDate(2002, 1, 1, -135),
            "2002-01-01+02:15": XmlDate(2002, 1, 1, 135),
            "2002-01-01Z": XmlDate(2002, 1, 1, 0),
            "2002-01-01": XmlDate(2002, 1, 1),
        }

        for value, expected in examples.items():
            actual = XmlDate.from_string(value)
            self.assertEqual(expected, actual, value)

    def test_from_string_invalid(self) -> None:
        examples = [
            "a",
            1,
            "2002/01-01",
            "2002/01/01",
            "2002-01-01U",
            "2019-02-29",
            "2001-13-45",
            "2001-00-00",
            "2001-10-32",
            "2001-10-01+14:01",
        ]
        for example in examples:
            with self.assertRaises(ValueError, msg=example):
                XmlDate.from_string(example)

    def test_str(self) -> None:
        examples = {
            "2002-01-01-00:00": "2002-01-01Z",
            "2002-01-01-02:15": "2002-01-01-02:15",
            "2002-01-01+02:15": "2002-01-01+02:15",
            "2002-01-01Z": "2002-01-01Z",
            "2002-01-01": "2002-01-01",
            "-2002-01-01": "-2002-01-01",
        }

        for value, expected in examples.items():
            actual = XmlDate.from_string(value)
            self.assertEqual(expected, str(actual), value)

    def test_repr(self) -> None:
        examples = {
            "2002-01-01-00:00": "XmlDate(2002, 1, 1, 0)",
            "2002-01-01-02:15": "XmlDate(2002, 1, 1, -135)",
            "2002-01-01+02:15": "XmlDate(2002, 1, 1, 135)",
            "2002-01-01Z": "XmlDate(2002, 1, 1, 0)",
            "2002-01-01": "XmlDate(2002, 1, 1)",
            "-2002-01-01": "XmlDate(-2002, 1, 1)",
        }

        for value, expected in examples.items():
            actual = XmlDate.from_string(value)
            self.assertEqual(expected, repr(actual), value)

    def test_datetime_helpers(self) -> None:
        tz_plus_two = timezone(timedelta(minutes=120))

        obj = datetime(2021, 1, 1, 0, 0, tzinfo=tz_plus_two)
        actual = XmlDate(2021, 1, 1, 120)
        self.assertEqual(actual, XmlDate.from_datetime(obj))
        self.assertEqual(obj, actual.to_datetime())
        self.assertEqual(obj.date(), actual.to_date())

        actual = XmlDate(2021, 1, 1)
        self.assertEqual(actual, XmlDate.from_date(obj.date()))
        self.assertEqual(obj.date(), actual.to_date())

        obj = datetime(2021, 1, 1, 0, 0, tzinfo=UTC)
        actual = XmlDate(2021, 1, 1, 0)
        self.assertEqual(actual, XmlDate.from_datetime(obj))

        actual = XmlDate(2021, 1, 1)
        self.assertEqual(actual, XmlDate.from_date(obj.date()))

        obj = datetime(2021, 1, 1, 0, 0)
        actual = XmlDate(2021, 1, 1, None)
        self.assertEqual(actual, XmlDate.from_datetime(obj))
        self.assertEqual(actual, XmlDate.from_date(obj.date()))

        self.assertEqual(XmlDate.from_date(date.today()), XmlDate.today())

        now = datetime.now()
        self.assertEqual(XmlDate.from_datetime(now), XmlDate.today())

    def test_replace(self) -> None:
        actual = XmlDate(2021, 1, 1, 120)
        self.assertIsNot(actual, actual.replace())
        self.assertEqual("2022-01-01+02:00", str(actual.replace(2022)))
        self.assertEqual("2021-01-01", str(actual.replace(offset=None)))
        self.assertEqual("2021-01-01Z", str(actual.replace(offset=False)))
        self.assertEqual("2022-12-25+02:00", str(actual.replace(2022, 12, 25)))
        self.assertEqual("2022-12-25+00:10", str(actual.replace(2022, 12, 25, 10)))

    def test_comparisons(self) -> None:
        a = XmlDate(2021, 1, 1)
        b = XmlDate(2021, 1, 2)

        self.assertLess(a, b)
        self.assertLessEqual(a, b)
        self.assertLessEqual(a, a.replace())
        self.assertGreater(b, a)
        self.assertGreaterEqual(b, a)
        self.assertGreaterEqual(a.replace(), a)
        self.assertEqual(a, a.replace())
        self.assertNotEqual(a, b)

        self.assertNotEqual(a, a.replace(offset=0))
        self.assertFalse(a == a.replace(offset=0))
        self.assertEqual([a.replace(offset=0), b], sorted([b, a.replace(offset=0)]))

        # Both start on 1999-12-31 at 11:00 in UTC
        c = XmlDate.from_string("2000-01-01+13:00")
        d = XmlDate.from_string("1999-12-31-11:00")
        self.assertEqual(c, d)
        self.assertFalse(c != d)
        self.assertEqual(hash(c), hash(d))

        # In UTC they start on 2021-01-01 at 10:00 and at 14:00
        a = XmlDate.from_string("2021-01-02+14:00")
        b = XmlDate.from_string("2021-01-01-14:00")
        self.assertLess(a, b)
        self.assertGreater(b, a)


class XmlDateTimeTests(TestCase):
    def test_from_string(self) -> None:
        examples = {
            "2002-01-01T12:01:01-00:00": XmlDateTime(2002, 1, 1, 12, 1, 1, 0, 0),
            "2002-01-01T12:01:01-02:15": XmlDateTime(2002, 1, 1, 12, 1, 1, 0, -135),
            "2002-01-01T12:01:01+02:15": XmlDateTime(2002, 1, 1, 12, 1, 1, 0, 135),
            "2002-01-01T12:01:01.010Z": XmlDateTime(2002, 1, 1, 12, 1, 1, 10000000, 0),
            "2002-01-01T12:01:01.123456": XmlDateTime(2002, 1, 1, 12, 1, 1, 123456000),
            "2002-01-01T12:01:01": XmlDateTime(2002, 1, 1, 12, 1, 1, 0),
            "2010-09-19T24:00:00Z": XmlDateTime(2010, 9, 19, 24, 0, 0, 0, 0),
            "2010-09-19T03:35:25.482845071Z": XmlDateTime(
                2010, 9, 19, 3, 35, 25, 482845071, 0
            ),
        }

        for value, expected in examples.items():
            actual = XmlDateTime.from_string(value)
            self.assertEqual(expected, actual, value)

    def test_from_string_invalid(self) -> None:
        examples = [
            "a",
            1,
            "2002/01-01T12:01:01",
            "2002/01/01T12:01:01",
            "2002-01-01 12:01:01",
            "2002-01-01T12-01:01",
            "2002-01-01T12:01-01",
            "2002-01-01T12:01:01U",
            "2002-01-01T12:01:01-14:01",
        ]
        for example in examples:
            with self.assertRaises(ValueError, msg=example):
                XmlDateTime.from_string(example)

    def test_str(self) -> None:
        examples = {
            "2002-01-01T12:01:01-00:00": "2002-01-01T12:01:01Z",
            "2002-01-01T12:01:01-02:15": "2002-01-01T12:01:01-02:15",
            "2002-01-01T12:01:01+02:15": "2002-01-01T12:01:01+02:15",
            "2002-01-01T12:01:01.0100Z": "2002-01-01T12:01:01.010Z",
            "2002-01-01T12:01:01.123456": "2002-01-01T12:01:01.123456",
            "2002-01-01T12:01:01.123456000": "2002-01-01T12:01:01.123456",
            "2002-01-01T12:01:01.123000": "2002-01-01T12:01:01.123",
            "2002-01-01T12:01:01.123456001": "2002-01-01T12:01:01.123456001",
            "2002-01-01T12:01:01.0": "2002-01-01T12:01:01",
            "2002-01-01T12:01:01": "2002-01-01T12:01:01",
            "2010-09-19T24:00:00Z": "2010-09-19T24:00:00Z",
            "-0001-09-19T24:00:00Z": "-0001-09-19T24:00:00Z",
        }

        for value, expected in examples.items():
            actual = XmlDateTime.from_string(value)
            self.assertEqual(expected or value, str(actual), value)

    def test_repr(self) -> None:
        examples = {
            "2002-01-01T12:01:01-00:00": "XmlDateTime(2002, 1, 1, 12, 1, 1, 0, 0)",
            "2002-01-01T12:01:01-02:15": "XmlDateTime(2002, 1, 1, 12, 1, 1, 0, -135)",
            "2002-01-01T12:01:01+02:15": "XmlDateTime(2002, 1, 1, 12, 1, 1, 0, 135)",
            "2002-01-01T12:01:01.0100Z": "XmlDateTime(2002, 1, 1, 12, 1, 1, 10000000, 0)",
            "2002-01-01T12:01:01.123456": "XmlDateTime(2002, 1, 1, 12, 1, 1, 123456000)",
            "2002-01-01T12:01:01.123000": "XmlDateTime(2002, 1, 1, 12, 1, 1, 123000000)",
            "2002-01-01T12:01:01.0": "XmlDateTime(2002, 1, 1, 12, 1, 1)",
            "2002-01-01T12:01:01": "XmlDateTime(2002, 1, 1, 12, 1, 1)",
            "2010-09-19T24:00:00Z": "XmlDateTime(2010, 9, 19, 24, 0, 0, 0, 0)",
            "-0001-09-19T24:00:00Z": "XmlDateTime(-1, 9, 19, 24, 0, 0, 0, 0)",
        }

        for value, expected in examples.items():
            actual = XmlDateTime.from_string(value)
            self.assertEqual(expected, repr(actual), value)

    def test_datetime_helpers(self) -> None:
        tz_plus_135 = timezone(timedelta(seconds=8100))

        obj = datetime(2002, 1, 1, 12, 1, 1, tzinfo=tz_plus_135)
        actual = XmlDateTime(2002, 1, 1, 12, 1, 1, 0, 135)
        self.assertEqual(actual, XmlDateTime.from_datetime(obj))
        self.assertEqual(obj, actual.to_datetime())

        obj = datetime(2002, 1, 1, 12, 1, 1, tzinfo=UTC)
        actual = XmlDateTime(2002, 1, 1, 12, 1, 1, 0, 0)
        self.assertEqual(actual, XmlDateTime.from_datetime(obj))
        self.assertEqual(obj, actual.to_datetime())

        obj = datetime(2002, 1, 1, 12, 1, 1)
        actual = XmlDateTime(2002, 1, 1, 12, 1, 1, 0, None)
        self.assertEqual(actual, XmlDateTime.from_datetime(obj))
        self.assertEqual(obj, actual.to_datetime())

        # 24:00:00 is the first instant of the next day
        self.assertEqual(
            datetime(2010, 9, 20, tzinfo=UTC),
            XmlDateTime(2010, 9, 19, 24, 0, 0, 0, 0).to_datetime(),
        )
        self.assertEqual(
            datetime(2011, 1, 1),
            XmlDateTime.from_string("2010-12-31T24:00:00").to_datetime(),
        )

        now = datetime.now().replace(microsecond=0, second=0, minute=1)
        self.assertEqual(
            XmlDateTime.from_datetime(now),
            XmlDateTime.now().replace(fractional_second=0, second=0, minute=1),
        )

        now = datetime.now(tz=UTC).replace(microsecond=0, second=0, minute=1)
        self.assertEqual(
            XmlDateTime.from_datetime(now),
            XmlDateTime.utcnow().replace(fractional_second=0, second=0, minute=1),
        )

        now = datetime.now(UTC).replace(microsecond=0, second=0, minute=1)
        self.assertEqual(
            XmlDateTime.from_datetime(now),
            XmlDateTime.utcnow().replace(fractional_second=0, second=0, minute=1),
        )

    def test_comparisons(self) -> None:
        a = XmlDateTime.from_string("2010-09-20T12:00:00Z")
        b = XmlDateTime.from_string("2010-09-20T13:00:00.000+01:00")
        c = a.replace(second=1)

        self.assertLess(a, c)
        self.assertLessEqual(a, c)
        self.assertLessEqual(a, a.replace())
        self.assertGreater(c, a)
        self.assertGreaterEqual(c, a)
        self.assertGreaterEqual(a.replace(), a)
        self.assertEqual(a, a.replace())
        self.assertNotEqual(a, c)
        self.assertEqual(a, b)

        self.assertNotEqual(a, a.replace(offset=None))
        self.assertFalse(a == a.replace(offset=None))
        self.assertLess(a.replace(offset=None), c)

        epoch = datetime(1, 1, 1, tzinfo=UTC)
        self.assertEqual((a.to_datetime() - epoch).total_seconds(), a.duration)
        self.assertEqual(a.duration, b.duration)

        a = XmlDateTime.from_string("-2010-09-20T12:00:00Z")
        b = XmlDateTime.from_string("-2010-09-20T13:00:00.000+01:00")
        self.assertEqual(a, b)

        equal = [
            ("2024-02-01T00:00:00Z", "2024-01-31T23:00:00-01:00"),
            ("2024-03-01T00:00:00Z", "2024-02-29T23:00:00-01:00"),
            ("2023-03-01T00:00:00Z", "2023-02-28T23:00:00-01:00"),
            ("2025-01-01T00:00:00Z", "2024-12-31T24:00:00Z"),
            ("0001-01-01T00:00:00Z", "0000-12-31T23:00:00-01:00"),
            ("12025-01-01T00:00:00.1Z", "12024-12-31T10:00:00.1-14:00"),
        ]
        for first, second in equal:
            a = XmlDateTime.from_string(first)
            b = XmlDateTime.from_string(second)
            self.assertEqual(a, b, first)
            self.assertEqual(hash(a), hash(b), first)

        ascending = [
            "-0002-12-31T23:59:59Z",
            "-0001-01-31T00:00:00Z",
            "-0001-02-01T00:00:00Z",
            "0000-02-29T00:00:00Z",
            "0000-03-01T00:00:00Z",
            "2024-01-31T10:29:03Z",
            "2024-02-01T00:00:00Z",
            "2024-02-01T00:00:00.000000001Z",
        ]
        values = [XmlDateTime.from_string(value) for value in ascending]
        for earlier, later in pairwise(values):
            self.assertLess(earlier, later)
            self.assertNotEqual(earlier, later)

    def test_replace(self) -> None:
        actual = XmlDateTime(2002, 1, 1, 12, 1, 1, 0, -120)
        self.assertIsNot(actual, actual.replace())
        self.assertEqual("2022-01-01T12:01:01-02:00", str(actual.replace(2022)))
        self.assertEqual("2022-12-01T12:01:01-02:00", str(actual.replace(2022, 12)))
        self.assertEqual("2022-12-25T12:01:01-02:00", str(actual.replace(2022, 12, 25)))
        self.assertEqual(
            "2022-12-25T10:01:01-02:00", str(actual.replace(2022, 12, 25, 10))
        )
        self.assertEqual(
            "2022-12-25T10:15:01-02:00", str(actual.replace(2022, 12, 25, 10, 15))
        )
        self.assertEqual(
            "2022-12-25T10:15:30-02:00", str(actual.replace(2022, 12, 25, 10, 15, 30))
        )
        self.assertEqual(
            "2022-12-25T10:15:30.150-02:00",
            str(actual.replace(2022, 12, 25, 10, 15, 30, 150000000)),
        )
        self.assertEqual(
            "2022-12-25T10:15:30.150+01:00",
            str(actual.replace(2022, 12, 25, 10, 15, 30, 150000000, 60)),
        )
        self.assertEqual(
            "2022-12-25T10:15:30.150",
            str(actual.replace(2022, 12, 25, 10, 15, 30, 150000000, None)),
        )
        self.assertEqual(
            "2022-12-25T10:15:30.150Z",
            str(actual.replace(2022, 12, 25, 10, 15, 30, 150000000, False)),
        )


class XmlTimeTests(TestCase):
    def test_from_string(self) -> None:
        examples = {
            "12:01:01-00:00": XmlTime(12, 1, 1, 0, 0),
            "12:01:01-02:15": XmlTime(12, 1, 1, 0, -135),
            "12:01:01+02:15": XmlTime(12, 1, 1, 0, +135),
            "12:01:01.010Z": XmlTime(12, 1, 1, 10000000, 0),
            "12:01:01.123456": XmlTime(12, 1, 1, 123456000),
            "12:01:01": XmlTime(12, 1, 1, 0),
            "24:00:00Z": XmlTime(24, 0, 0, 0, 0),
        }

        for value, expected in examples.items():
            actual = XmlTime.from_string(value)
            self.assertEqual(expected, actual, value)

    def test_from_string_invalid(self) -> None:
        examples = [
            "a",
            1,
            "12-01:01",
            "12:01-01",
            "12:01:01U",
            "12:01:01+99:00",
        ]
        for example in examples:
            with self.assertRaises(ValueError, msg=example):
                XmlTime.from_string(example)

    def test_str(self) -> None:
        examples = {
            "12:01:01-00:00": "12:01:01Z",
            "12:01:01-02:15": "12:01:01-02:15",
            "12:01:01+02:15": "12:01:01+02:15",
            "12:01:01.010Z": "12:01:01.010Z",
            "12:01:01.123456": "12:01:01.123456",
            "12:01:01.123000": "12:01:01.123",
            "24:00:00Z": "24:00:00Z",
        }

        for value, expected in examples.items():
            actual = XmlTime.from_string(value)
            self.assertEqual(expected or value, str(actual), value)

    def test_repr(self) -> None:
        examples = {
            "12:01:01-00:00": "XmlTime(12, 1, 1, 0, 0)",
            "12:01:01-02:15": "XmlTime(12, 1, 1, 0, -135)",
            "12:01:01+02:15": "XmlTime(12, 1, 1, 0, 135)",
            "12:01:01.010Z": "XmlTime(12, 1, 1, 10000000, 0)",
            "12:01:01.123456": "XmlTime(12, 1, 1, 123456000)",
            "12:01:01.123000": "XmlTime(12, 1, 1, 123000000)",
            "24:00:00Z": "XmlTime(24, 0, 0, 0, 0)",
        }

        for value, expected in examples.items():
            actual = XmlTime.from_string(value)
            self.assertEqual(expected, repr(actual), value)

    def test_datetime_helpers(self) -> None:
        tz_minus_120 = timezone(timedelta(minutes=-120))

        obj = time(12, 1, 1, 1, tzinfo=tz_minus_120)
        actual = XmlTime(12, 1, 1, 1000, -120)
        self.assertEqual(actual, XmlTime.from_time(obj))
        self.assertEqual(obj, actual.to_time())

        obj = time(12, 1, 1, 1, tzinfo=UTC)
        actual = XmlTime(12, 1, 1, 1000, 0)
        self.assertEqual(actual, XmlTime.from_time(obj))
        self.assertEqual(obj, actual.to_time())

        obj = time(12, 1, 1, 1, tzinfo=UTC)
        actual = XmlTime(12, 1, 1, 1000, 0)
        self.assertEqual(actual, XmlTime.from_time(obj))
        self.assertEqual(obj, actual.to_time())

        # 24:00:00 is the same time of day as 00:00:00
        self.assertEqual(time(0, 0, 0, tzinfo=UTC), XmlTime(24, 0, 0, 0, 0).to_time())

        now = datetime.now().replace(microsecond=0, second=0, minute=1)
        self.assertEqual(
            XmlTime.from_time(now.time()),
            XmlTime.now().replace(fractional_second=0, second=0, minute=1),
        )

    def test_now_with_timezone(self) -> None:
        cases = (
            (None, "12:01:02.123456", None),
            (UTC, "12:01:02.123456Z", 0),
            (timezone(timedelta(hours=8)), "12:01:02.123456+08:00", 480),
            (timezone(timedelta(minutes=-330)), "12:01:02.123456-05:30", -330),
        )
        for tz, expected, offset in cases:
            with self.subTest(tz=tz):
                now = datetime(2026, 1, 15, 12, 1, 2, 123456, tzinfo=tz)
                with mock.patch("xsdata.models.datatype.datetime.datetime") as dt:
                    dt.now.side_effect = lambda tz=None, current=now: current.replace(
                        tzinfo=tz
                    )
                    actual = XmlTime.now(tz)

                self.assertEqual(expected, str(actual))
                self.assertEqual(offset, actual.offset)
                self.assertEqual(now.timetz(), actual.to_time())
                self.assertEqual(XmlTime.from_string(expected), actual)

    def test_now_with_daylight_saving_timezone(self) -> None:
        tz = ZoneInfo("Europe/Athens")
        for month, offset in ((1, 120), (7, 180)):
            with self.subTest(month=month):
                now = datetime(2026, month, 15, 12, 1, 2, tzinfo=tz)
                with mock.patch("xsdata.models.datatype.datetime.datetime") as dt:
                    dt.now.side_effect = lambda tz=None, current=now: current.replace(
                        tzinfo=tz
                    )
                    actual = XmlTime.now(tz)

                self.assertEqual(offset, actual.offset)
                self.assertEqual(now.utcoffset(), actual.to_time().utcoffset())

    def test_utcnow(self) -> None:
        now = datetime(2026, 1, 15, 12, 1, 2, tzinfo=UTC)
        with mock.patch("xsdata.models.datatype.datetime.datetime") as dt:
            dt.now.side_effect = lambda tz=None: now.replace(tzinfo=tz)
            actual = XmlTime.utcnow()

        self.assertEqual("12:01:02Z", str(actual))
        self.assertEqual(0, actual.offset)
        self.assertEqual(now.timetz(), actual.to_time())

    def test_comparisons(self) -> None:
        a = XmlTime.from_string("12:00:00Z")
        b = XmlTime.from_string("13:00:00.000+01:00")
        c = XmlTime.from_string("13:00:00.000")

        self.assertLess(a, c)
        self.assertLessEqual(a, c)
        self.assertLessEqual(a, a.replace())
        self.assertGreater(c, a)
        self.assertGreaterEqual(c, a)
        self.assertGreaterEqual(a.replace(), a)
        self.assertEqual(a, a.replace())
        self.assertNotEqual(a, c)
        self.assertEqual(a, b)
        self.assertEqual(hash(a), hash(b))
        self.assertNotEqual(a, True)
        self.assertNotEqual(a, a.replace(offset=None))
        self.assertFalse(a == a.replace(offset=None))

        a = XmlTime.from_string("00:00:00.1Z")
        b = XmlTime.from_string("01:00:00.1+01:00")
        self.assertEqual(a, b)
        self.assertEqual(0.1, a.duration)

        # 24:00:00 is the same time of day as 00:00:00
        for offset in ("", "Z", "+01:00", "-14:00"):
            a = XmlTime.from_string(f"24:00:00{offset}")
            b = XmlTime.from_string(f"00:00:00{offset}")
            c = XmlTime.from_string(f"00:00:01{offset}")
            self.assertEqual(a, b)
            self.assertEqual(hash(a), hash(b))
            self.assertEqual(a.duration, b.duration)
            self.assertLess(a, c)
            self.assertGreater(c, a)

    def test_replace(self) -> None:
        actual = XmlTime(12, 1, 1, 1, 0)
        self.assertIsNot(actual, actual.replace())
        self.assertEqual("14:01:01.000000001Z", str(actual.replace(14)))
        self.assertEqual("14:02:01.000000001Z", str(actual.replace(14, 2)))
        self.assertEqual("14:02:03.000000001Z", str(actual.replace(14, 2, 3)))
        self.assertEqual("14:02:03Z", str(actual.replace(14, 2, 3, 0)))
        self.assertEqual("14:02:03", str(actual.replace(14, 2, 3, 0, None)))
        self.assertEqual("14:02:03+00:55", str(actual.replace(14, 2, 3, 0, 55)))


class XmlDurationTests(TestCase):
    def test_properties(self) -> None:
        duration = XmlDuration("P2Y6M5DT12H35M30.5S")
        self.assertEqual(2, duration.years)
        self.assertEqual(6, duration.months)
        self.assertEqual(5, duration.days)
        self.assertEqual(12, duration.hours)
        self.assertEqual(35, duration.minutes)
        self.assertEqual(30.5, duration.seconds)
        self.assertFalse(duration.negative)

    def test_init_valid(self) -> None:
        fixtures = {
            "P2Y6M5DT12H35M30.5S": {
                "days": 5,
                "hours": 12,
                "minutes": 35,
                "months": 6,
                "negative": False,
                "seconds": 30.5,
                "years": 2,
            },
            "P1DT2H": {"days": 1, "hours": 2, "negative": False},
            "P20M": {"months": 20, "negative": False},
            "PT20M": {"minutes": 20, "negative": False},
            "P0Y20M0D": {"days": 0, "months": 20, "negative": False, "years": 0},
            "P0Y": {"negative": False, "years": 0},
            "-P60D": {"days": 60, "negative": True},
            "-P60DT1M": {"days": 60, "minutes": 1, "negative": True},
            "PT1M30.5S": {"minutes": 1, "negative": False, "seconds": 30.5},
        }

        for value, expected in fixtures.items():
            obj = XmlDuration(value)
            self.assertEqual(expected, filter_none(obj.asdict()), f"Failed in: {value}")
            self.assertEqual(value, str(obj), f"Failed out: {value}")

    def test_init_invalid(self) -> None:
        fixtures = [
            True,
            "P-20M",
            "P20MT",
            "P1YM5D",
            "P15.5Y",
            "P1D2H",
            "1Y2M",
            "P2M1Y",
            "P",
            "PT15.S",
            "P\u0661Y",
            "P\u0661M",
            "P\u0661D",
            "PT\u0661H",
            "PT\u0661M",
            "PT\u0661S",
            "PT1.\u0665S",
            "PT1_5S",
            "P1Y\u00a0",
            "P1Y\x0b",
        ]

        for fixture in fixtures:
            with self.assertRaises(ValueError, msg=fixture):
                XmlDuration(fixture)

    def test_init_strips_xml_whitespace(self) -> None:
        obj = XmlDuration(" \t\nP1Y\r\n ")
        self.assertEqual("P1Y", str(obj))
        self.assertEqual(1, obj.years)

    def test_repr(self) -> None:
        obj = XmlDuration("PT20M")
        self.assertEqual('XmlDuration("PT20M")', repr(obj))

    def test_user_string(self) -> None:
        obj = XmlDuration("PT20M")
        obj_b = obj + "5.0S"
        expected = {
            "days": None,
            "hours": None,
            "minutes": 20,
            "months": None,
            "negative": False,
            "seconds": 5.0,
            "years": None,
        }

        self.assertIsNot(obj, obj_b)
        self.assertEqual(expected, obj_b.asdict())


class XmlPeriodTests(TestCase):
    def test_properties(self) -> None:
        period = XmlPeriod("2001-10+02:00")
        self.assertEqual(2001, period.year)
        self.assertEqual(10, period.month)
        self.assertEqual(120, period.offset)
        self.assertIsNone(period.day)

        period = XmlPeriod("---20-02:44")
        self.assertIsNone(period.year)
        self.assertIsNone(period.month)
        self.assertEqual(20, period.day)
        self.assertEqual(-164, period.offset)

    def test_init_valid(self) -> None:
        fixtures = {
            "--05---05:00": {"month": 5, "offset": -300},
            "---01 ": {"day": 1},
            "---01Z": {"day": 1, "offset": 0},
            "---01+02:00": {"day": 1, "offset": 120},
            " ---01-04:00": {"day": 1, "offset": -240},
            "---15": {"day": 15},
            "---31": {"day": 31},
            "--05": {"month": 5},
            " \t\n--05\r\n ": {"month": 5},
            "--11Z": {"month": 11, "offset": 0},
            "--11+02:00": {"month": 11, "offset": 120},
            "--11-04:00": {"month": 11, "offset": -240},
            "--02": {"month": 2},
            "--05-01": {"day": 1, "month": 5},
            "--11-01Z": {"day": 1, "month": 11, "offset": 0},
            "--11-01+02:00": {"day": 1, "month": 11, "offset": 120},
            "--11-01-04:00": {"day": 1, "month": 11, "offset": -240},
            "--11-15": {"day": 15, "month": 11},
            "--02-29": {"day": 29, "month": 2},
            "2001": {"year": 2001},
            "2001+02:00": {"year": 2001, "offset": 120},
            "2001Z": {"year": 2001, "offset": 0},
            "2001+00:00": {"year": 2001, "offset": 0},
            "-2001": {"year": -2001},
            "-20000": {"year": -20000},
            "2001-10": {"month": 10, "year": 2001},
            "2001-10+02:00": {"month": 10, "year": 2001, "offset": 120},
            "2001-10Z": {"month": 10, "year": 2001, "offset": 0},
            "2001-10+00:00": {"month": 10, "year": 2001, "offset": 0},
            "-2001-10": {"month": 10, "year": -2001},
            "-20000-04": {"month": 4, "year": -20000},
        }

        for value, expected in fixtures.items():
            self.assertEqual(expected, filter_none(XmlPeriod(value).as_dict()))

    def test_init_invalid(self) -> None:
        fixtures = [
            # gDay
            "--30-",
            "---35",
            "---5",
            "---00",
            "15",
            # gMonth
            "-01-",
            "--13",
            "--1",
            "--00",
            # gYear
            "01",
            "210",
            # gMonthDay
            "-01-30-",
            "--01-35",
            "--1-5",
            "--00-01",
            "--01-00",
            "01-15",
            # gYearMonth
            "2001-13",
            "2001-00",
            "2001-13-26+02:00",
            "01-10",
            "2001+14:01",
            # Not XML whitespace
            "\u00a0--05",
            "--05\x0b",
            "\x85--05",
        ]

        for value in fixtures:
            with self.assertRaises(ValueError, msg=value):
                XmlPeriod(value)

    def test_repr(self) -> None:
        obj = XmlPeriod("--02-29")
        self.assertEqual('XmlPeriod("--02-29")', repr(obj))

    def test_hash(self) -> None:
        for first, second in (
            ("2001", "2001 "),
            ("--05--", "--05"),
            ("2001Z", "2001+00:00"),
        ):
            a, b = XmlPeriod(first), XmlPeriod(second)
            self.assertEqual(a, b)
            self.assertEqual(hash(a), hash(b))

    def test_equal(self) -> None:
        a = XmlPeriod("--02-29")
        b = XmlPeriod("--02-29")
        c = XmlPeriod("--03-30")

        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertNotEqual(1, c)
