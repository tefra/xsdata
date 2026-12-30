import os
from unittest import TestCase

from click.testing import CliRunner

from tests import fixtures_dir, root
from xsdata.cli import cli

os.chdir(root)


class DocstringsTests(TestCase):
    def test_styles(self) -> None:
        source = str(fixtures_dir.joinpath("xsd/docstrings/schema.xsd"))
        styles = {
            "rst": "reStructuredText",
            "numpy": "NumPy",
            "google": "Google",
            "accessible": "Accessible",
            "blank": "Blank",
        }
        for name, style in styles.items():
            with self.subTest(style=style):
                package = f"tests.fixtures.python.docstrings.{name}"
                options = ["-p", package, "-ss", "single-package", "-ds", style]
                args = ["generate", source, *options]
                CliRunner().invoke(cli, args, catch_exceptions=False)
