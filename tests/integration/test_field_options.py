import os
from unittest import TestCase

from click.testing import CliRunner

from tests import fixtures_dir, root
from tests.conftest import validate_bindings
from xsdata.cli import cli
from xsdata.utils.testing import load_class

os.chdir(root)


class FieldOptionsTests(TestCase):
    def test_xml_documents(self) -> None:
        cases = [
            ("clashes", "Root", ["--wrapper-fields"]),
            ("compound", "Root", ["--compound-fields"]),
            ("wrapper", "Wrapper", ["--wrapper-fields", "--compound-fields"]),
        ]
        for name, class_name, options in cases:
            with self.subTest(name=name):
                schema = fixtures_dir.joinpath(name, "schema.xsd")
                package = f"tests.fixtures.{name}.models"
                args = ["generate", str(schema), "-p", package, "-ss", "single-package"]
                result = CliRunner().invoke(cli, [*args, *options])

                if result.exception:
                    raise result.exception

                validate_bindings(schema, load_class(result.output, class_name))
