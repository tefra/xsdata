import hashlib
import io
import json
import os
import pickle
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree  # nosec

from toposort import CircularDependencyError

from xsdata import __version__
from xsdata.codegen import opener
from xsdata.codegen.container import ClassContainer
from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.mappers import (
    DefinitionsMapper,
    DictMapper,
    DtdMapper,
    ElementMapper,
    SchemaMapper,
)
from xsdata.codegen.models import Class
from xsdata.codegen.parsers import DtdParser
from xsdata.codegen.parsers.definitions import DefinitionsParser
from xsdata.codegen.parsers.schema import SchemaParser
from xsdata.codegen.stopwatch import stopwatch, stopwatches
from xsdata.codegen.utils import ClassUtils
from xsdata.codegen.writer import CodeWriter
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.generics import AnyElement
from xsdata.formats.dataclass.parsers import TreeParser
from xsdata.logger import logger
from xsdata.models.config import GeneratorConfig
from xsdata.models.enums import Namespace
from xsdata.models.wsdl import Definitions
from xsdata.models.xsd import Import, Override, Schema
from xsdata.utils import collections

TYPE_UNKNOWN = 0
TYPE_SCHEMA = 1
TYPE_DEFINITION = 2
TYPE_DTD = 3
TYPE_XML = 4
TYPE_JSON = 5


EXTENSIONS = {
    "wsdl": TYPE_DEFINITION,
    "xsd": TYPE_SCHEMA,
    "dtd": TYPE_DTD,
    "xml": TYPE_XML,
    "json": TYPE_JSON,
}


class ResourceTransformer:
    """Orchestrate the code generation from a list of sources.

    Supports xsd, wsdl, dtd, xml and json documents.

    Args:
        config: Generator configuration

    Attributes:
        classes: A list of class instances
        processed: A uri/content hash map of the processed resources
        preloaded: A uri/content map used as cache
        sources: A uri/content map of the loaded schemas
        parsed: The parsed schema uri/namespace pairs
        compiled: The parsed schema uri/target namespace pairs
        context: The binding context, shared by all the schema parsers
    """

    __slots__ = (
        "classes",
        "compiled",
        "config",
        "context",
        "parsed",
        "preloaded",
        "processed",
        "sources",
    )

    def __init__(self, config: GeneratorConfig):
        """Initialize the transformer."""
        self.config = config
        self.classes: list[Class] = []
        self.processed: dict[str, str] = {}
        self.preloaded: dict = {}
        self.sources: dict[str, bytes] = {}
        self.parsed: set[tuple[str, str | None]] = set()
        self.compiled: set[tuple[str, str | None]] = set()
        self.context = XmlContext()

    def process(self, uris: list[str], cache: bool = False) -> None:
        """Process a list of resolved URI strings.

        Args:
            uris: A list of absolute URI strings to process
            cache: Specifies whether to catch the initial parsed classes
        """
        cache_file = self.get_cache_file(uris) if cache else None
        if not cache_file or not self.load_cache(cache_file):
            self.process_sources(uris)
            if cache_file:
                cache_file.write_bytes(pickle.dumps((self.classes, self.processed)))

        try:
            self.process_classes()
        except ModuleNotFoundError:
            logger.warning("Module not found on imports validation, please report it.")
        except (CircularDependencyError, ImportError):
            raise CodegenError(
                "Circular Dependencies Found",
                help="Try --structure-style clusters. If it still fails, "
                "add --unnest-classes.",
                docs="https://xsdata.readthedocs.io/en/latest/codegen/config/#circular-dependencies-found",
            )

        for name, times in stopwatches.items():
            logger.debug(f"{name} - {sum(times) / 1e9}s")

    def load_cache(self, cache_file: Path) -> bool:
        """Load the classes from the cache, unless a local source changed.

        Args:
            cache_file: The cache file path

        Returns:
            Whether the classes were loaded.
        """
        if not cache_file.exists():
            return False

        classes, processed = pickle.loads(cache_file.read_bytes())  # NOSONAR
        for uri, digest in processed.items():
            if uri.startswith("file:") and self.hash_resource(uri) != digest:
                logger.info("Ignoring the cache, source changed %s", uri)
                return False

        logger.info(f"Loading from cache {cache_file}")
        self.classes = classes
        return True

    @classmethod
    def hash_resource(cls, uri: str) -> str:
        """Return the content hash, or an empty string if the resource is missing."""
        try:
            return hashlib.md5(opener.open(uri).read()).hexdigest()  # nosec
        except OSError:
            return ""

    def process_sources(self, uris: list[str]) -> None:
        """Process a list of resolved URI strings.

        Load the source URI strings and map them to codegen
        classes for further processing.

        Args:
            uris: A list of absolute URI strings to process
        """
        sources = defaultdict(list)
        for uri in uris:
            tp = self.classify_resource(uri)
            sources[tp].append(uri)

        self.process_definitions(sources[TYPE_DEFINITION])
        self.process_schemas(sources[TYPE_SCHEMA])
        self.process_dtds(sources[TYPE_DTD])
        self.process_xml_documents(sources[TYPE_XML])
        self.process_json_documents(sources[TYPE_JSON])

    def process_definitions(self, uris: list[str]) -> None:
        """Process a list of wsdl resources.

        Args:
            uris: A list of wsdl URI strings to process
        """
        definitions = None
        for uri in uris:
            services = self.parse_definitions(uri, namespace=None)
            if definitions is None:
                definitions = services
            elif services:
                definitions.merge(services)

        if definitions is not None:
            collections.apply(definitions.schemas, self.convert_schema)
            self.convert_definitions(definitions)

    def process_schemas(self, uris: list[str]) -> None:
        """Process a list of xsd resources.

        Schemas without a target namespace are compiled last, and
        only if no other schema included them, so that they inherit
        the namespace of the including schemas.

        Args:
            uris: A list of xsd URI strings to process
        """
        chameleons = {}
        for uri in uris:
            schema = self.parse_schema(uri, None)
            if schema is None:
                continue

            if schema.target_namespace:
                self.convert_schema(schema)
            else:
                chameleons[self.resource_key(uri)] = schema

        # An empty namespace marks an explicit import, unlike a standalone
        # schema (None) that may still be included under another namespace.
        included = {
            location for location, namespace in self.compiled if namespace is not None
        }
        for location, schema in chameleons.items():
            if location not in included:
                self.convert_schema(schema)

    def process_dtds(self, uris: list[str]) -> None:
        """Process a list of dtd resources.

        Args:
            uris: A list of dtd URI strings to process
        """
        classes: list[Class] = []

        for uri in uris:
            input_stream = self.load_resource(uri)
            if input_stream:
                logger.info("Parsing dtd %s", uri)
                dtd = DtdParser.parse(input_stream, location=uri)

                classes.extend(DtdMapper.map(dtd))

        self.classes.extend(classes)

    def process_schema(self, uri: str, namespace: str | None = None) -> None:
        """Parse and convert schema to codegen models.

        Args:
            uri: The schema URI location
            namespace: The target namespace, if the URI is
                from an inline import
        """
        schema = self.parse_schema(uri, namespace)
        if schema:
            self.convert_schema(schema)

    def process_xml_documents(self, uris: list[str]) -> None:
        """Process a list of xml resources.

        Args:
            uris: A list of xml URI strings to process
        """
        classes = []
        parser = TreeParser()
        location = os.path.dirname(uris[0]) if uris else ""
        for uri in uris:
            input_stream = self.load_resource(uri)
            if input_stream:
                logger.info("Parsing document %s", uri)
                any_element: AnyElement = parser.from_bytes(input_stream)
                classes.extend(ElementMapper.map(any_element, location))

        classes.extend(ElementMapper.build_simple_classes(classes))
        ElementMapper.build_nil_values(classes)
        self.classes.extend(ClassUtils.reduce_classes(classes))

    def process_json_documents(self, uris: list[str]) -> None:
        """Process a list of json resources.

        Args:
            uris: A list of json URI strings to process
        """
        classes = []
        name = self.config.output.package.split(".")[-1]
        dirname = os.path.dirname(uris[0]) if uris else ""

        for uri in uris:
            input_stream = self.load_resource(uri)
            if input_stream:
                try:
                    data = json.load(io.BytesIO(input_stream))
                    logger.info("Parsing document %s", uri)
                    if isinstance(data, dict):
                        data = [data]

                    for obj in data:
                        classes.extend(DictMapper.map(obj, name, dirname))
                except ValueError as exc:
                    logger.warning("JSON load failed for file: %s", uri, exc_info=exc)

        self.classes.extend(ClassUtils.reduce_classes(classes))

    def process_classes(self) -> None:
        """Process the generated classes and write or print the output."""
        class_num, inner_num = self.count_classes(self.classes)
        if class_num:
            logger.info(
                "Analyzer input: %d main and %d inner classes", class_num, inner_num
            )

            classes = self.analyze_classes(self.classes)
            class_num, inner_num = self.count_classes(classes)
            logger.info(
                "Analyzer output: %d main and %d inner classes", class_num, inner_num
            )

            writer = CodeWriter.from_config(self.config)
            with stopwatch(CodeWriter.__name__):
                writer.write(classes)

    def convert_schema(self, schema: Schema) -> None:
        """Convert a schema instance to codegen classes.

        Process recursively any schema imports.

        Args:
            schema: The xsd schema instance
        """
        for sub in schema.included():
            if sub.location:
                namespace = (
                    (sub.namespace or "")
                    if isinstance(sub, Import)
                    else schema.target_namespace
                )
                self.process_schema(sub.location, namespace)

        for override in schema.overrides:
            self.apply_overridden_defaults(override, schema)

        self.classes.extend(self.generate_classes(schema))

    def apply_overridden_defaults(self, override: Override, schema: Schema) -> None:
        """Apply the defaults of the schemas that define the overridden components.

        An override can also replace the components of the schemas its target
        includes. The ones that replace nothing use the defaults of their schema.

        Args:
            override: The xsd override instance
            schema: The schema of the override
        """
        owners: dict[tuple[str, str | None], Schema] = {}
        pending = [override.location]
        seen = set()
        for uri in pending:
            resource = self.resource_key(uri or "")
            if resource in seen or resource not in self.sources:
                continue

            seen.add(resource)
            parser = SchemaParser(
                context=self.context,
                target_namespace=schema.target_namespace,
                location=uri,
            )
            source = parser.from_bytes(self.sources[resource], Schema)
            for container in (source, *source.redefines):
                for child in container.children():
                    name = getattr(child, "name", None)
                    owners.setdefault((child.class_name, name), source)

            pending.extend(
                sub.location for sub in source.included() if not isinstance(sub, Import)
            )

        for child in override.children():
            name = getattr(child, "name", None)
            owner = owners.get((child.class_name, name), schema)
            SchemaParser.from_schema(owner).apply_defaults(child)

    def convert_definitions(self, definitions: Definitions) -> None:
        """Convert a definitions instance to codegen classes."""
        self.classes.extend(DefinitionsMapper.map(definitions))

    def generate_classes(self, schema: Schema) -> list[Class]:
        """Convert the given schema instance to a list of classes."""
        uri = schema.location
        logger.info("Compiling schema %s", uri or "...")
        classes = SchemaMapper.map(schema)

        class_num, inner_num = self.count_classes(classes)
        if class_num > 0:
            logger.info("Builder: %d main and %d inner classes", class_num, inner_num)

        return classes

    def parse_schema(self, uri: str, namespace: str | None) -> Schema | None:
        """Parse the given URI and return the schema instance.

        A schema is returned once per target namespace, chameleon
        schemas inherit the namespace of the including schema.

        Args:
            uri: The resource URI
            namespace: The target namespace
        """
        key = (uri, namespace)
        if key in self.parsed:
            return None

        self.parsed.add(key)
        resource = self.resource_key(uri)
        input_stream = self.sources.get(resource)
        if input_stream is None:
            input_stream = self.load_resource(uri)
            if input_stream is None:
                return None

            self.sources[resource] = input_stream

        logger.info("Parsing schema %s", uri)
        parser = SchemaParser(
            context=self.context, target_namespace=namespace, location=uri
        )
        schema = parser.from_bytes(input_stream, Schema)
        compiled = (resource, schema.target_namespace)
        if compiled in self.compiled:
            return None

        self.compiled.add(compiled)
        return schema

    @classmethod
    def resource_key(cls, uri: str) -> str:
        """Return the same key for the http and the https address of a schema."""
        return uri.replace("https:", "http:", 1)

    def parse_definitions(
        self,
        uri: str,
        namespace: str | None,
    ) -> Definitions | None:
        """Parse recursively the given URI and return the definitions instance.

        Args:
            uri: The resource URI
            namespace: The target namespace
        """
        input_stream = self.load_resource(uri)
        if input_stream is None:
            return None

        parser = DefinitionsParser(target_namespace=namespace, location=uri)
        definitions = parser.from_bytes(input_stream, Definitions)
        namespace = definitions.target_namespace

        for imp in definitions.imports:
            if not imp.location:
                continue

            if self.classify_resource(imp.location) == TYPE_DEFINITION:
                sub_definition = self.parse_definitions(imp.location, namespace)
                if sub_definition:
                    definitions.merge(sub_definition)
            else:
                self.process_schema(imp.location)

        return definitions

    def load_resource(self, uri: str) -> bytes | None:
        """Read and return the contents of the given URI.

        Args:
            uri: The resource URI

        Returns:
            The raw bytes content or None if the resource could not be read
        """
        if uri not in self.processed:
            self.processed[uri] = ""
            try:
                content = self.preloaded.pop(uri, None) or opener.open(uri).read()  # nosec
                self.processed[uri] = hashlib.md5(content).hexdigest()  # nosec
                return content
            except OSError:
                logger.warning("Resource not found %s", uri)
        else:
            logger.debug("Skipping already processed: %s", uri)

        return None

    def classify_resource(self, uri: str) -> int:
        """Detect the resource type by the URI extension or the contents.

        Args:
            uri: The resource URI

        Returns:
            The resource integer identifier.
        """
        for extension, resource_type in EXTENSIONS.items():
            if uri.endswith(extension):
                return resource_type

        src = self.load_resource(uri)
        if src is not None:
            self.preloaded[uri] = src
            del self.processed[uri]
            text = src.decode(json.detect_encoding(src), "replace").strip()
            return self.classify_content(text)

        return TYPE_UNKNOWN

    @classmethod
    def classify_content(cls, text: str) -> int:
        """Detect the resource type by the root element or the syntax.

        Args:
            text: The resource content

        Returns:
            The resource integer identifier.
        """
        try:
            events = ElementTree.iterparse(io.StringIO(text), ("start",))  # nosec
            _, root = next(events)
        except ElementTree.ParseError:
            if "<!ELEMENT" in text:
                return TYPE_DTD
            if text.endswith(">"):
                return TYPE_XML
            if text.endswith(("}", "]")):
                return TYPE_JSON
            return TYPE_UNKNOWN

        if root.tag == f"{{{Namespace.XS.uri}}}schema":
            return TYPE_SCHEMA
        if root.tag == "{http://schemas.xmlsoap.org/wsdl/}definitions":
            return TYPE_DEFINITION
        return TYPE_XML

    def analyze_classes(self, classes: list[Class]) -> list[Class]:
        """Analyzer the given class list and return the final list of classes."""
        container = ClassContainer(config=self.config)
        container.extend(classes)
        container.process()
        return list(container)

    def count_classes(self, classes: list[Class]) -> tuple[int, int]:
        """Return a tuple of counters for the main and inner classes.

        Args:
            classes: A list of class instances

        Returns:
            A tuple of root, inner counters, e.g. (100, 5)
        """
        main = len(classes)
        inner = 0
        for cls in classes:
            inner += sum(self.count_classes(cls.inner))

        return main, inner

    def get_cache_file(self, uris: list[str]) -> Path:
        """Return the cache path for the raw mapped classes.

        The package is part of the key, json classes are named after it.

        Args:
            uris: A list of URI strings

        Returns:
            A file path in the user's private cache directory
        """
        package = self.config.output.package
        key = hashlib.md5("".join([*uris, package]).encode()).hexdigest()  # nosec
        cache_dir = Path.home().joinpath(".cache", "xsdata")
        cache_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        return cache_dir.joinpath(f"{__version__}.{key}.cache")
