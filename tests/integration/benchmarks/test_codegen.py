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

    def validate_imports(self, classes: list[Class]) -> None: ...


@pytest.fixture(scope="module", params=["bpmn", "sabre"])
def uris(request) -> list[str]:
    schemas = samples_path().joinpath(request.param, "schemas")
    return [schema.as_uri() for schema in sorted(schemas.glob("*.xsd"))]


def parse(uris: list[str]) -> list[Class]:
    transformer = ResourceTransformer(config=GeneratorConfig())
    transformer.process_sources(uris)
    return transformer.classes


def analyze(classes: list[Class]) -> list[Class]:
    return ResourceTransformer(config=GeneratorConfig()).analyze_classes(classes)


class TestCodegen:
    @pytest.mark.benchmark(group="Codegen: parse")
    def test_parse(self, benchmark, uris) -> None:
        assert benchmark(parse, uris)

    @pytest.mark.benchmark(group="Codegen: analyze")
    def test_analyze(self, benchmark, uris) -> None:
        # The analysis updates the classes in place, every round needs new ones
        dump = pickle.dumps(parse(uris))

        def setup() -> tuple[tuple[list[Class]], dict]:
            return (pickle.loads(dump),), {}

        assert benchmark.pedantic(analyze, setup=setup)

    @pytest.mark.benchmark(group="Codegen: render")
    def test_render(self, benchmark, uris, tmp_path: Path, monkeypatch) -> None:
        monkeypatch.chdir(tmp_path)
        classes = analyze(parse(uris))
        generator = SourceGenerator(GeneratorConfig())
        generator.normalize_packages(classes)

        def render() -> list:
            return list(generator.render(classes))

        assert benchmark(render)
