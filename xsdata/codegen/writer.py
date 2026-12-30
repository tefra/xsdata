import shutil
from typing import ClassVar

from toposort import CircularDependencyError

from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.models import Class
from xsdata.formats.dataclass.generator import DataclassGenerator
from xsdata.formats.mixins import AbstractGenerator
from xsdata.logger import logger
from xsdata.models.config import GeneratorConfig


class CodeWriter:
    """Code writer class.

    Args:
        generator: The code generator instance

    Attributes:
        generators: A map of registered code generators
    """

    __slots__ = "generator"

    generators: ClassVar[dict[str, type[AbstractGenerator]]] = {
        "dataclasses": DataclassGenerator,
    }

    def __init__(self, generator: AbstractGenerator):
        """Initialize CodeWriter."""
        self.generator = generator

    def write(self, classes: list[Class]) -> None:
        """Write the classes to the designated modules.

        The classes may be written in the same module or
        different ones, the entrypoint must create the
        directory structure write the file outputs.

        On circular dependencies, the files and directories
        this run created are deleted, otherwise they break
        the next run as well.

        Args:
            classes: A list of class instances
        """
        self.generator.normalize_packages(classes)

        created = []

        try:
            for result in self.generator.render(classes):
                if result.source.strip():
                    logger.info("Generating package: %s", result.title)
                    header = self.generator.render_header(result.source)
                    src_code = header + result.source
                    path = result.path
                    while not path.exists():
                        created.append(path)
                        path = path.parent
                    result.path.parent.mkdir(parents=True, exist_ok=True)
                    result.path.write_text(src_code, encoding="utf-8")
        except ModuleNotFoundError:
            raise
        except (CircularDependencyError, ImportError):
            for path in created:
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink(missing_ok=True)
            raise

    @classmethod
    def from_config(cls, config: GeneratorConfig) -> "CodeWriter":
        """Instance the code writer from the generator configuration instance.

        Validates that the output format is registered as a generator.

        Args:
            config: The generator configuration instance

        Returns:
            A new code writer instance.
        """
        if config.output.format.value not in cls.generators:
            raise CodegenError(
                "Unknown output format", format=config.output.format.value
            )

        generator_class = cls.generators[config.output.format.value]
        return cls(generator=generator_class(config))

    @classmethod
    def register_generator(cls, name: str, clazz: type[AbstractGenerator]):
        """Register a generator by name.

        Args:
            name: The generator name
            clazz: The generator class
        """
        cls.generators[name] = clazz

    @classmethod
    def unregister_generator(cls, name: str):
        """Remove a generator by name.

        Args:
            name: The generator name
        """
        cls.generators.pop(name)
