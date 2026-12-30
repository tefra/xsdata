from unittest import TestCase

from tests.integration.cases import SchemaCases


class DtdCasesTests(SchemaCases, TestCase):
    kind = "dtd"
