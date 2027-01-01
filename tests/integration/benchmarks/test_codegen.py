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


@pytest.fixture(scope="module")
def dump(uris) -> bytes:
    # The analysis updates the classes in place, every round needs new ones
    return pickle.dumps(parse(uris))


def make_schema() -> str:
    """Return a schema with a choice of sequences, that all have the same elements."""
    items = "".join(f'<xs:element name="item{i}" type="xs:string"/>' for i in range(20))
    choice = f"<xs:sequence>{items}</xs:sequence>" * 5
    return (
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        f'<xs:complexType name="root"><xs:choice>{choice}</xs:choice></xs:complexType>'
        "</xs:schema>"
    )


def parse(uris: list[str]) -> list[Class]:
    transformer = ResourceTransformer(config=GeneratorConfig())
    transformer.process_sources(uris)
    return transformer.classes


def analyze(classes: list[Class], compound: bool = False) -> list[Class]:
    config = GeneratorConfig()
    config.output.compound_fields.enabled = compound
    return ResourceTransformer(config=config).analyze_classes(classes)


class TestCodegen:
    @pytest.mark.benchmark(group="Codegen: parse")
    def test_parse(self, benchmark, uris) -> None:
        assert benchmark(parse, uris)

    @pytest.mark.benchmark(group="Codegen: analyze")
    def test_analyze(self, benchmark, dump) -> None:
        assert benchmark.pedantic(analyze, setup=lambda: ((pickle.loads(dump),), {}))

    @pytest.mark.benchmark(group="Codegen: analyze with compound fields")
    @pytest.mark.parametrize("uris", ["bpmn"], indirect=True)
    def test_analyze_compound(self, benchmark, dump) -> None:
        assert benchmark.pedantic(
            analyze, setup=lambda: ((pickle.loads(dump), True), {})
        )

    @pytest.mark.benchmark(group="Codegen: analyze repeated elements")
    @pytest.mark.parametrize("compound", [False, True], ids=["default", "compound"])
    def test_analyze_repeated(self, benchmark, tmp_path: Path, compound) -> None:
        schema = tmp_path.joinpath("schema.xsd")
        schema.write_text(make_schema())
        dump = pickle.dumps(parse([schema.as_uri()]))
        assert benchmark.pedantic(
            analyze, setup=lambda: ((pickle.loads(dump), compound), {})
        )

    @pytest.mark.benchmark(group="Codegen: render")
    def test_render(self, benchmark, dump, tmp_path: Path, monkeypatch) -> None:
        monkeypatch.chdir(tmp_path)
        classes = analyze(pickle.loads(dump))
        generator = SourceGenerator(GeneratorConfig())
        generator.normalize_packages(classes)

        def render() -> list:
            return list(generator.render(classes))

        assert benchmark(render)
