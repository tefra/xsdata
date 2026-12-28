import os

from click.testing import CliRunner
from lxml import etree

from tests import fixtures_dir, root
from xsdata.cli import cli
from xsdata.formats.dataclass.parsers import JsonParser, XmlParser
from xsdata.formats.dataclass.serializers import JsonSerializer, XmlSerializer
from xsdata.utils.testing import load_class

os.chdir(root)


def test_books_schema() -> None:
    schema = fixtures_dir.joinpath("books/schema.xsd")
    package = "tests.fixtures.books"
    runner = CliRunner()
    result = runner.invoke(
        cli,
        [
            "generate",
            str(schema),
            "--package",
            package,
            "--structure-style=namespaces",
            "--docstring-style=Google",
        ],
        catch_exceptions=False,
    )

    if result.exception:
        raise result.exception

    clazz = load_class(result.output, "Books")
    assert clazz.Meta.name == "books"
    assert clazz.Meta.namespace == "urn:books"

    books = XmlParser().from_path(fixtures_dir.joinpath("books/books.xml"), clazz)
    assert books == JsonParser().from_string(JsonSerializer().render(books), clazz)

    xml = XmlSerializer().render(books)
    etree.XMLSchema(etree.parse(schema)).assertValid(etree.fromstring(xml.encode()))
