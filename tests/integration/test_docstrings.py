import os
from unittest import TestCase

from click.testing import CliRunner

from tests import fixtures_dir, root
from xsdata.cli import cli

os.chdir(root)


class DocstringStylesTests(TestCase):
    def test_generate(self) -> None:
        schema = fixtures_dir.joinpath("docstrings/schema.xsd")
        styles = {
            "rst": "reStructuredText",
            "numpy": "NumPy",
            "google": "Google",
            "accessible": "Accessible",
            "blank": "Blank",
        }
        for name, style in styles.items():
            with self.subTest(style=style):
                package = f"tests.fixtures.docstrings.{name}"
                args = ["generate", str(schema), "-p", package]
                result = CliRunner().invoke(cli, [*args, "--docstring-style", style])

                if result.exception:
                    raise result.exception
