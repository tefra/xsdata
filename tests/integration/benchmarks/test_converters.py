from collections.abc import Callable
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from typing import Any
from xml.etree.ElementTree import QName

import pytest

from xsdata.formats.converter import converter
from xsdata.models.datatype import (
    XmlDate,
    XmlDateTime,
    XmlDuration,
    XmlPeriod,
    XmlTime,
)


class Color(Enum):
    RED = "red"
    GREEN = "green"
    BLUE = "blue"


class Size(Enum):
    SMALL = 1
    MEDIUM = 2
    LARGE = 3


@pytest.fixture(
    params=[
        pytest.param(("abc", "abc", {}), id="str"),
        pytest.param(("true", True, {}), id="bool"),
        pytest.param(("12345", 12345, {}), id="int"),
        pytest.param(("15.95", 15.95, {}), id="float"),
        pytest.param(("15.95", Decimal("15.95"), {}), id="decimal"),
        pytest.param(("78736461", b"xsda", {"format": "base16"}), id="base16"),
        pytest.param(("eHNkYQ==", b"xsda", {"format": "base64"}), id="base64"),
        pytest.param(
            (
                "xs:string",
                QName("http://www.w3.org/2001/XMLSchema", "string"),
                {"ns_map": {"xs": "http://www.w3.org/2001/XMLSchema"}},
            ),
            id="qname",
        ),
        pytest.param(("blue", Color.BLUE, {}), id="str-enum"),
        pytest.param(("3", Size.LARGE, {}), id="int-enum"),
        pytest.param(("13:00:05", time(13, 0, 5), {"format": "%H:%M:%S"}), id="time"),
        pytest.param(
            ("2010-09-20", date(2010, 9, 20), {"format": "%Y-%m-%d"}), id="date"
        ),
        pytest.param(
            (
                "2010-09-20T13:00:05",
                datetime(2010, 9, 20, 13, 0, 5),
                {"format": "%Y-%m-%dT%H:%M:%S"},
            ),
            id="datetime",
        ),
        pytest.param(
            ("13:00:05.123+01:00", XmlTime(13, 0, 5, 123000000, 60), {}), id="xml-time"
        ),
        pytest.param(("2010-09-20", XmlDate(2010, 9, 20), {}), id="xml-date"),
        pytest.param(
            (
                "2010-09-20T13:00:05.123+01:00",
                XmlDateTime(2010, 9, 20, 13, 0, 5, 123000000, 60),
                {},
            ),
            id="xml-datetime",
        ),
        pytest.param(
            ("P2Y6M5DT12H35M30.5S", XmlDuration("P2Y6M5DT12H35M30.5S"), {}),
            id="xml-duration",
        ),
        pytest.param(("2010-09", XmlPeriod("2010-09"), {}), id="xml-period"),
    ]
)
def sample(request) -> tuple[str, Any, dict]:
    return request.param


def repeat(func: Callable, *args: Any, **kwargs: Any) -> Any:
    """A single call is too short, compared to the overhead of the benchmark."""
    for _ in range(100):
        result = func(*args, **kwargs)

    return result


class TestConverters:
    @pytest.mark.benchmark(group="Converters: deserialize")
    def test_deserialize(self, benchmark, sample) -> None:
        raw, value, kwargs = sample
        result = benchmark(repeat, converter.deserialize, raw, [type(value)], **kwargs)
        assert result == value

    @pytest.mark.benchmark(group="Converters: serialize")
    def test_serialize(self, benchmark, sample) -> None:
        raw, value, kwargs = sample
        assert benchmark(repeat, converter.serialize, value, **kwargs) == raw
