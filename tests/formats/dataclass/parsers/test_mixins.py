from unittest.case import TestCase

from tests.fixtures.python.books import books, events
from tests.fixtures.xsd.books import Books
from tests.formats.dataclass.parsers.record import RecordParser
from xsdata.exceptions import XmlHandlerError
from xsdata.formats.dataclass.parsers.mixins import EventsHandler, XmlHandler


class XmlHandlerTests(TestCase):
    def test_process(self) -> None:
        parser = RecordParser()
        handler = XmlHandler(clazz=Books, parser=parser)

        self.assertEqual([], handler.queue)
        self.assertEqual([], handler.objects)

        with self.assertRaises(NotImplementedError):
            handler.parse(None, {})

        with self.assertRaises(NotImplementedError):
            handler.stream(None)

        with self.assertRaises(NotImplementedError):
            handler.process_context([], {})


class EventsHandlerTests(TestCase):
    def setUp(self) -> None:
        self.parser = RecordParser(handler=EventsHandler)

    def test_parse(self) -> None:
        self.assertEqual(books, self.parser.parse(events, Books))
        self.assertEqual({"brk": "urn:books"}, self.parser.ns_map)

    def test_parse_with_unhandled_event(self) -> None:
        with self.assertRaises(XmlHandlerError) as cm:
            self.parser.parse([("reverse", "")], Books)

        self.assertEqual("Unhandled event: `reverse`.", str(cm.exception))
