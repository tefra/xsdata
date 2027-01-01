import io
import tempfile
from pathlib import Path
from unittest import TestCase, mock
from urllib.error import URLError

from tests import fixtures_dir
from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.parsers import DtdParser
from xsdata.models.xsd import Import, Schema
from xsdata.utils.downloader import Downloader


class DownloaderTests(TestCase):
    def setUp(self) -> None:
        super().setUp()

        self.downloader = Downloader(Path.cwd())

    @mock.patch.object(Downloader, "write_file")
    def test_wget_with_schema(self, mock_write_file) -> None:
        path = fixtures_dir.joinpath("xsd/books/schema.xsd")
        content = path.read_bytes()
        uri = path.as_uri()
        location = "http://a.com/schema.xsd"

        self.downloader.wget(uri, location)
        self.downloader.wget(uri, location)  # once
        mock_write_file.assert_called_once_with(uri, location, content.decode())

    @mock.patch("xsdata.codegen.opener.open")
    @mock.patch.object(Downloader, "write_file")
    def test_wget_with_definitions(self, mock_write_file, mock_open) -> None:
        wsdl = "http://a.com/hello.wsdl"
        xsd = "http://a.com/hello.xsd"
        wsdl2 = "http://a.com/v2.wsdl"
        files = {
            wsdl2: b'<description xmlns="http://www.w3.org/ns/wsdl"/>',
            wsdl: fixtures_dir.joinpath("wsdl/hello/schema.wsdl").read_bytes(),
            xsd: fixtures_dir.joinpath("wsdl/hello/hello.xsd").read_bytes(),
        }
        mock_open.side_effect = lambda uri: io.BytesIO(files[uri])

        self.downloader.wget(wsdl)
        mock_write_file.assert_has_calls(
            [
                mock.call(xsd, "hello.xsd", files[xsd].decode()),
                mock.call(wsdl, None, files[wsdl].decode()),
            ]
        )
        with self.assertRaises(CodegenError):
            self.downloader.wget(wsdl2)

    @mock.patch("xsdata.codegen.opener.open")
    def test_wget_with_circular_imports(self, mock_open) -> None:
        template = (
            '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
            '<xs:import schemaLocation="{}" namespace="x"/>'
            '<xs:import schemaLocation=""/></xs:schema>'
        )
        files = {
            "http://a.com/one.xsd": template.format("http://b.com/x/two.xsd"),
            "http://b.com/x/two.xsd": template.format("http://a.com/one.xsd"),
        }
        mock_open.side_effect = lambda uri: io.BytesIO(files[uri].encode())

        with tempfile.TemporaryDirectory() as dir:
            self.downloader.output = Path(dir)
            self.downloader.wget("http://a.com/one.xsd")

            one = Path(dir).joinpath("a.com/one.xsd").read_text()
            two = Path(dir).joinpath("b.com/x/two.xsd").read_text()
            self.assertEqual(template.format("../b.com/x/two.xsd"), one)
            self.assertEqual(template.format("../../a.com/one.xsd"), two)

    @mock.patch("xsdata.utils.downloader.logger.warning")
    @mock.patch("xsdata.codegen.opener.open")
    def test_wget_with_missing_files(self, mock_open, mock_warning) -> None:
        content = (
            b'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
            b'<xs:include schemaLocation="missing.xsd"/></xs:schema>'
        )
        missing = URLError("Not Found")
        mock_open.side_effect = [io.BytesIO(content), missing, missing]

        with tempfile.TemporaryDirectory() as dir:
            self.downloader.output = Path(dir)
            self.downloader.wget("http://a.com/main.xsd")

            main = Path(dir).joinpath("a.com/main.xsd")
            self.assertEqual(content, main.read_bytes())

        mock_warning.assert_called_once_with(
            "Resource not found %s", "http://a.com/missing.xsd"
        )
        with self.assertRaises(URLError):
            self.downloader.wget("http://a.com/other.xsd")

    @mock.patch("xsdata.codegen.opener.open")
    def test_wget_with_query_strings(self, mock_open) -> None:
        wsdl = (
            '<definitions xmlns="http://schemas.xmlsoap.org/wsdl/">'
            '<import location="{}" namespace="x"/>'
            '<service name="a"><port name="a" binding="a">'
            '<address xmlns="http://schemas.xmlsoap.org/wsdl/soap/" location="{}"/>'
            "</port></service></definitions>"
        )
        files = {
            "http://a.com/a.svc?wsdl": wsdl.format(
                "http://a.com/a.svc?wsdl=wsdl0", "http://[host]/a.svc"
            ),
            "http://a.com/a.svc?wsdl=wsdl0": wsdl.format("a.svc?xsd=1&amp;v=2", ""),
            "http://a.com/a.svc?xsd=1&v=2": (
                '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"/>'
            ),
        }
        mock_open.side_effect = lambda uri: io.BytesIO(files[uri].encode())

        with tempfile.TemporaryDirectory() as dir:
            self.downloader.output = Path(dir)
            self.downloader.wget("http://a.com/a.svc?wsdl")

            actual = {
                path.name: path.read_text() for path in Path(dir, "a.com").iterdir()
            }

        expected = {
            "a_wsdl.svc": wsdl.format("a_wsdl_wsdl0.svc", "http://[host]/a.svc"),
            "a_wsdl_wsdl0.svc": wsdl.format("a_xsd_1_v_2.svc", ""),
            "a_xsd_1_v_2.svc": files["http://a.com/a.svc?xsd=1&v=2"],
        }
        self.assertEqual(expected, actual)

    @mock.patch("xsdata.codegen.opener.open")
    def test_wget_with_dtd(self, mock_open) -> None:
        files = {
            "http://a.com/dtd/main.dtd": (
                b'<!ENTITY % one SYSTEM "mod/one.mod">%one;'
                b"<!ENTITY % two PUBLIC 'two' 'http://b.com/two.mod'>%two;"
            ),
            "http://a.com/dtd/mod/one.mod": b"<!ELEMENT one EMPTY>",
            "http://b.com/two.mod": (
                b'<!ENTITY % three SYSTEM "http://a.com/dtd/three.mod">%three;'
            ),
            "http://a.com/dtd/three.mod": b"<!ELEMENT three EMPTY>",
        }
        mock_open.side_effect = lambda uri: io.BytesIO(files[uri])

        with tempfile.TemporaryDirectory() as dir:
            self.downloader.output = Path(dir)
            self.downloader.wget("http://a.com/dtd/main.dtd")

            main = Path(dir).joinpath("a.com/dtd/main.dtd").resolve()
            dtd = DtdParser.parse(main.read_bytes(), main.as_uri())
            self.assertEqual(["one", "three"], [el.name for el in dtd.elements])
            self.assertIn("'../../b.com/two.mod'", main.read_text())
            two = Path(dir).joinpath("b.com/two.mod").read_text()
            self.assertIn('"../a.com/dtd/three.mod"', two)

    @mock.patch("xsdata.utils.downloader.logger.warning")
    @mock.patch("xsdata.codegen.opener.open")
    def test_wget_with_broken_dtd(self, mock_open, mock_warning) -> None:
        files = {
            "http://a.com/main.dtd": b'<!ENTITY % one SYSTEM "one.mod">%one;',
            "http://a.com/one.mod": b"<!ELEMENT one>",
        }
        mock_open.side_effect = lambda uri: io.BytesIO(files[uri])

        with tempfile.TemporaryDirectory() as dir:
            self.downloader.output = Path(dir)
            self.downloader.wget("http://a.com/main.dtd")

            for uri, content in files.items():
                path = self.downloader.downloaded[uri]
                self.assertEqual(content, path.read_bytes())

        mock_warning.assert_called_once()

    @mock.patch.object(Downloader, "wget")
    def test_wget_included(self, mock_wget) -> None:
        schema = Schema(
            imports=[
                Import(location="foo.xsd"),
                Import(),
                Import(location="foo.xsd", schema_location="../foo.xsd"),
            ]
        )

        self.downloader.wget_included(schema)
        mock_wget.assert_has_calls(
            [
                mock.call(schema.imports[0].location, None),
                mock.call(
                    schema.imports[2].location, schema.imports[2].schema_location
                ),
            ]
        )

    def test_write_file_uses_full_url_path(self) -> None:
        """Test that HTTP URLs preserve full domain/path structure."""
        uri = "http://www.w3.org/2001/xml.xsd"
        content = "foo"

        with tempfile.TemporaryDirectory() as dir:
            output_path = Path(dir)
            # New behavior: always uses full URL path structure
            file_path = output_path.joinpath("www.w3.org/2001/xml.xsd")
            self.downloader.output = output_path
            self.downloader.write_file(uri, None, content)

            self.assertTrue(file_path.exists())
            self.assertEqual(content, file_path.read_text())
            self.assertEqual(file_path, self.downloader.downloaded[uri])

    def test_adjust_imports(self) -> None:
        uri = "http://foo.com/main.xsd"
        content = (
            '<xs:import location="http://foo.com/bar.xsd" />\n'
            '<xs:import schemaLocation="http://foo.com/bar/bar.xsd" />\n'
            '<xs:import location="http://bar.com/foo.xsd" />\n'
            '<xs:import location="../something.xsd" />\n'
        )

        with tempfile.TemporaryDirectory() as dir:
            dir_path = Path(dir)
            self.downloader.output = dir_path

            self.downloader.downloaded.update(
                {
                    "http://foo.com/bar.xsd": dir_path.joinpath("some/place/bar.xsd"),
                    "http://foo.com/bar/bar.xsd": dir_path.joinpath("other/bar.xsd"),
                }
            )

            result = self.downloader.adjust_imports(uri, dir_path, content)
            expected = (
                '<xs:import location="some/place/bar.xsd" />\n'
                '<xs:import schemaLocation="other/bar.xsd" />\n'
                '<xs:import location="http://bar.com/foo.xsd" />\n'
                '<xs:import location="../something.xsd" />\n'
            )
            self.assertEqual(expected, result)

            result = self.downloader.adjust_imports(
                uri, dir_path.joinpath("foo"), content
            )
            expected = (
                '<xs:import location="../some/place/bar.xsd" />\n'
                '<xs:import schemaLocation="../other/bar.xsd" />\n'
                '<xs:import location="http://bar.com/foo.xsd" />\n'
                '<xs:import location="../something.xsd" />\n'
            )
            self.assertEqual(expected, result)

    def test_write_file_with_bundled_schema(self) -> None:
        file_uri = fixtures_dir.joinpath("xsd/books/schema.xsd").as_uri()
        http_location = "http://www.example.com/schemas/v1/schema.xsd"
        content = "foo"

        with tempfile.TemporaryDirectory() as dir:
            output_path = Path(dir)
            file_path = output_path.joinpath("www.example.com/schemas/v1/schema.xsd")
            self.downloader.output = output_path
            self.downloader.write_file(file_uri, http_location, content)

            self.assertTrue(file_path.exists())
            self.assertEqual(content, file_path.read_text())
            self.assertEqual(file_path, self.downloader.downloaded[file_uri])

    def test_write_file_raises_for_path_outside_output(self) -> None:
        uri = "http://www.example.com/../../escape.xsd"

        with tempfile.TemporaryDirectory() as dir:
            output_path = Path(dir).joinpath("output")
            output_path.mkdir()
            self.downloader.output = output_path

            with self.assertRaises(ValueError) as cm:
                self.downloader.write_file(uri, None, "foo")

            self.assertIn("Refusing to write outside", str(cm.exception))
            self.assertFalse(Path(dir).joinpath("escape.xsd").exists())

    def test_write_file_raises_for_local_without_location(self) -> None:
        file_uri = fixtures_dir.joinpath("xsd/books/schema.xsd").as_uri()
        content = "foo"

        with tempfile.TemporaryDirectory() as dir:
            output_path = Path(dir)
            self.downloader.output = output_path

            with self.assertRaises(ValueError) as cm:
                self.downloader.write_file(file_uri, None, content)

            self.assertIn("Cannot download local file", str(cm.exception))
