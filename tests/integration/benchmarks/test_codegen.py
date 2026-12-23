import pickle
from pathlib import Path

import pytest

from tests.integration.benchmarks.samples import samples_path
from xsdata.codegen.models import Class
from xsdata.codegen.transformer import ResourceTransformer
from xsdata.formats.dataclass.generator import DataclassGenerator
from xsdata.models.config import GeneratorConfig


class SourceGenerator(DataclassGenerator):
    """Only render the code, without formatting or importing it."""

    def ruff_code(self, file_paths: list[str]) -> None: ...

    def validate_imports(self) -> None: ...


@pytest.fixture(
    scope="module",
    params=["bpmn/schemas/BPMN20.xsd", "sabre/schemas", "ubl/schemas/maindoc"],
    ids=["bpmn", "sabre", "ubl"],
)
def uris(request) -> list[str]:
    path = samples_path().joinpath(request.param)
    sources = [path] if path.is_file() else sorted(path.glob("*.xsd"))
    # The ubl documents share the same components, a couple are enough
    return [source.as_uri() for source in sources[:3]]


def parse(uris: list[str]) -> list[Class]:
    transformer = ResourceTransformer(config=GeneratorConfig())
    transformer.process_sources(uris)
    return transformer.classes


def analyze(classes: list[Class]) -> list[Class]:
    return ResourceTransformer(config=GeneratorConfig()).analyze_classes(classes)


class TestCodegen:
    @pytest.mark.benchmark(group="Codegen: parse")
    def test_parse(self, benchmark, uris) -> None:
        assert benchmark.pedantic(parse, args=(uris,), warmup_rounds=1, rounds=3)

    @pytest.mark.benchmark(group="Codegen: analyze")
    def test_analyze(self, benchmark, uris) -> None:
        # The analysis updates the classes in place, every round needs new ones
        dump = pickle.dumps(parse(uris))

        def setup() -> tuple[tuple[list[Class]], dict]:
            return (pickle.loads(dump),), {}

        assert benchmark.pedantic(analyze, setup=setup, warmup_rounds=1, rounds=3)

    @pytest.mark.benchmark(group="Codegen: render")
    def test_render(self, benchmark, uris, tmp_path: Path, monkeypatch) -> None:
        monkeypatch.chdir(tmp_path)
        classes = analyze(parse(uris))
        generator = SourceGenerator(GeneratorConfig())
        generator.normalize_packages(classes)

        def render() -> list:
            return list(generator.render(classes))

        assert benchmark.pedantic(render, warmup_rounds=1, rounds=3)
