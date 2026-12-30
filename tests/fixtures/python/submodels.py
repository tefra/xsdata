from dataclasses import dataclass

from tests.fixtures.python.models import ChoiceType


@dataclass
class ChoiceTypeChild(ChoiceType):
    pass
