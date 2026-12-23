import pytest

from xsdata.codegen.container import ClassContainer
from xsdata.codegen.handlers import DetectCircularReferences
from xsdata.codegen.models import Class
from xsdata.models.config import GeneratorConfig
from xsdata.utils.testing import AttrFactory, ClassFactory


def make_container(number: int, references: int) -> ClassContainer:
    """Return classes, that each one refers to the next ones in a circle."""
    classes = [
        ClassFactory.create(qname=f"class_{index}", tag="ComplexType")
        for index in range(number)
    ]
    for index, item in enumerate(classes):
        for offset in range(1, references + 1):
            other = classes[(index + offset) % number]
            attr = AttrFactory.reference(other.qname, reference=other.ref)
            item.attrs.append(attr)

    container = ClassContainer(config=GeneratorConfig())
    container.extend(classes)
    return container


def detect(container: ClassContainer) -> list[Class]:
    handler = DetectCircularReferences(container)
    for item in container:
        handler.process(item)

    return list(container)


class TestCircularReferences:
    @pytest.mark.benchmark(group="Codegen: circular references")
    def test_detect(self, benchmark) -> None:
        # The detection flags the types in place, every round needs new ones
        def setup() -> tuple[tuple[ClassContainer], dict]:
            return (make_container(number=150, references=5),), {}

        classes = benchmark.pedantic(detect, setup=setup, warmup_rounds=1, rounds=5)
        assert all(tp.circular for tp in classes[0].types())
        assert not any(tp.circular for tp in classes[-1].types())
