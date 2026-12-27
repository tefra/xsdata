from unittest import TestCase

from tests.formats.dataclass.serializers.writers.cases import EventWriterCases
from xsdata.formats.dataclass.serializers.writers import XmlEventWriter


class XmlEventWriterTests(EventWriterCases, TestCase):
    writer = XmlEventWriter
