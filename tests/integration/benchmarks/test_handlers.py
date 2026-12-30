import pytest

from tests.fixtures.xsd.books import BookForm, Books
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.parsers import JsonParser, XmlParser
from xsdata.formats.dataclass.parsers.handlers import LxmlEventHandler, XmlEventHandler
from xsdata.formats.dataclass.serializers import JsonSerializer, XmlSerializer
from xsdata.formats.dataclass.serializers.writers import LxmlEventWriter, XmlEventWriter
from xsdata.models.datatype import XmlDate


@pytest.fixture(scope="module")
def context() -> XmlContext:
    context = XmlContext()
    context.build_recursive(Books)
    return context


@pytest.fixture(scope="module")
def books() -> Books:
    return Books(
        book=[
            BookForm(
                author="Arne Dahl",
                title="Misterioso: A Crime Novel",
                genre="Thrillers & Suspense",
                price=15.95,
                pub_date=XmlDate(1999, 10, 5),
                review=(
                    "Lorem ipsum dolor sit amet, consectetur adipiscing elit. "
                    "Integer at erat sagittis, accumsan mauris eu, egestas "
                    "quam. Name tristique felis justo, vel iaculis ipsum cursus "
                    "at. Praesent various enim ac nunc interdum placerat. "
                    "Integer porttitor, nibh at viverra vehicula, leo dui "
                    "suscipit nisi, ornare laoreet eros neque nec mi. Proin."
                ),
                id="9788831796781",
            )
            for _ in range(1000)
        ]
    )


class TestHandlers:
    @pytest.mark.benchmark(group="Books: write xml")
    @pytest.mark.parametrize("writer", [LxmlEventWriter, XmlEventWriter])
    def test_write_xml(self, benchmark, context, books, writer) -> None:
        serializer = XmlSerializer(context=context, writer=writer)
        assert benchmark(serializer.render, books)

    @pytest.mark.benchmark(group="Books: parse xml")
    @pytest.mark.parametrize("handler", [LxmlEventHandler, XmlEventHandler])
    def test_parse_xml(self, benchmark, context, books, handler) -> None:
        source = XmlSerializer(context=context).render(books).encode()
        parser = XmlParser(context=context, handler=handler)
        assert benchmark(parser.from_bytes, source, Books) == books

    @pytest.mark.benchmark(group="Books: write json")
    def test_write_json(self, benchmark, context, books) -> None:
        serializer = JsonSerializer(context=context)
        assert benchmark(serializer.render, books)

    @pytest.mark.benchmark(group="Books: parse json")
    def test_parse_json(self, benchmark, context, books) -> None:
        source = JsonSerializer(context=context).render(books)
        parser = JsonParser(context=context)
        assert benchmark(parser.from_string, source, Books) == books
