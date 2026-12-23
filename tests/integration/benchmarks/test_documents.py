import sys
from dataclasses import dataclass
from typing import Any

import pytest

from tests.integration.benchmarks.samples import load_model, samples_path, trim
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.parsers import JsonParser, XmlParser
from xsdata.formats.dataclass.parsers.handlers import LxmlEventHandler, XmlEventHandler
from xsdata.formats.dataclass.serializers import JsonSerializer, XmlSerializer
from xsdata.formats.dataclass.serializers.writers import LxmlEventWriter, XmlEventWriter


@dataclass
class Document:
    clazz: type
    context: XmlContext
    xml: bytes
    json: str
    obj: Any


@pytest.fixture(scope="module", params=["sabre", "generali", "bpmn"])
def document(request) -> Document:
    module, name, path, limits = {
        "sabre": (
            "sabre.models",
            "OtaAirLowFareSearchRs",
            "sabre/bargain_finder_max_rs.xml",
            {"PricedItinerary": 5},
        ),
        "generali": (
            "generali.models.com.generali.enterprise_services.core.gbm.enterprise"
            ".agreement.v1",
            "NotifyProgramGbmrequest",
            "generali/example.xml",
            {"Cover": 1, "Risk": 1, "Clause": 1, "PerilStructure": 1, "Contact": 1},
        ),
        "bpmn": ("bpmn.models", "Definitions", "bpmn/example.xml", {}),
    }[request.param]

    samples = samples_path()
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(sys, "path", [str(samples), *sys.path])
        clazz = load_model(module, name)

    # The first run builds the binding metadata, leave it out of the measurements
    context = XmlContext()
    xml = trim(samples.joinpath(path), limits)
    obj = XmlParser(context=context).from_bytes(xml, clazz)
    json = JsonSerializer(context=context).render(obj)
    return Document(clazz, context, xml, json, obj)


class TestDocuments:
    @pytest.mark.benchmark(group="Documents: parse xml")
    @pytest.mark.parametrize("handler", [LxmlEventHandler, XmlEventHandler])
    def test_parse_xml(self, benchmark, document, handler) -> None:
        parser = XmlParser(context=document.context, handler=handler)
        result = benchmark(parser.from_bytes, document.xml, document.clazz)
        assert result == document.obj

    @pytest.mark.benchmark(group="Documents: write xml")
    @pytest.mark.parametrize("writer", [LxmlEventWriter, XmlEventWriter])
    def test_write_xml(self, benchmark, document, writer) -> None:
        serializer = XmlSerializer(context=document.context, writer=writer)
        assert benchmark(serializer.render, document.obj)

    @pytest.mark.benchmark(group="Documents: parse json")
    def test_parse_json(self, benchmark, document) -> None:
        parser = JsonParser(context=document.context)
        assert benchmark(parser.from_string, document.json, document.clazz)

    @pytest.mark.benchmark(group="Documents: write json")
    def test_write_json(self, benchmark, document) -> None:
        serializer = JsonSerializer(context=document.context)
        assert benchmark(serializer.render, document.obj) == document.json

    @pytest.mark.benchmark(group="Documents: build context")
    def test_build_context(self, benchmark, document) -> None:
        def build() -> XmlContext:
            context = XmlContext()
            context.build_recursive(document.clazz)
            return context

        assert benchmark(build).cache
