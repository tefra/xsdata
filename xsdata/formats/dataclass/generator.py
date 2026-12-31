import importlib
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.models import Class, Import
from xsdata.codegen.resolver import DependenciesResolver
from xsdata.formats.dataclass.bytecode import MemoryBytecodeCache
from xsdata.formats.dataclass.filters import Filters
from xsdata.formats.mixins import AbstractGenerator, GeneratorResult
from xsdata.logger import logger
from xsdata.models.config import GeneratorConfig

bytecode_cache = MemoryBytecodeCache()


class DataclassGenerator(AbstractGenerator):
    """Python dataclasses code generator.

    Args:
        config: The generator config instance

    Attributes:
        env: The jinja2 environment instance
        filters: The template filters instance
    """

    __slots__ = ("env", "filters")

    package_template = "package.jinja2"
    module_template = "module.jinja2"
    enum_template = "enum.jinja2"
    service_template = "service.jinja2"
    class_template = "class.jinja2"

    def __init__(self, config: GeneratorConfig):
        """Initialize the generator."""
        super().__init__(config)
        template_paths = self.get_template_paths()
        loader = FileSystemLoader(template_paths)
        self.env = Environment(  # nosec
            loader=loader, autoescape=False, bytecode_cache=bytecode_cache
        )
        self.filters = self.init_filters(config)
        self.filters.register(self.env)

    @classmethod
    def get_template_paths(cls) -> list[str]:
        """Return a list of template paths to feed the jinja2 loader."""
        return [str(Path(__file__).parent.joinpath("templates"))]

    def render(self, classes: list[Class]) -> Iterator[GeneratorResult]:
        """Render the given classes to python packages and modules.

        Args:
              classes: A list of class instances

        Yields:
            An iterator of generator result instances.
        """
        self.validate_class_names(classes)
        packages = {obj.qname: obj.target_module for obj in classes}
        resolver = DependenciesResolver(registry=packages)
        file_paths = []
        # Generate packages
        for path, cluster in self.group_by_package(classes).items():
            module = ".".join(path.relative_to(Path.cwd()).parts)
            package_path = path.joinpath("__init__.py")
            src_code = self.render_package(cluster, module)
            file_paths.append(str(package_path))

            yield GeneratorResult(
                path=package_path,
                title="init",
                source=src_code,
            )
            yield from self.ensure_packages(path.parent)

        # Generate modules
        for path, cluster in self.group_by_module(classes).items():
            module_path = path.with_suffix(".py")
            src_code = self.render_module(resolver, cluster)
            file_paths.append(str(module_path))

            yield GeneratorResult(
                path=module_path,
                title=cluster[0].target_module,
                source=src_code,
            )

        self.ruff_code(file_paths)
        self.validate_imports(classes)

    def validate_class_names(self, classes: list[Class]) -> None:
        """Validate the final class names are unique per module and package.

        The package imports classes with the same original name with an
        alias, any others would hide each other.

        Args:
            classes: A list of class instances

        Raises:
            CodegenError: If a class would replace or hide another one
        """

        def find_duplicates(names: Iterable[str]) -> list[str]:
            return [name for name, count in Counter(names).items() if count > 1]

        class_name = self.filters.class_name
        modules = [f"{obj.target_module}.{class_name(obj.name)}" for obj in classes]
        packages = {
            (obj.slug, f"{obj.package}.{class_name(obj.name)}") for obj in classes
        }
        duplicates = find_duplicates(modules) or find_duplicates(
            name for _, name in packages
        )
        if duplicates:
            raise CodegenError(
                "Found classes with the same name",
                classes=duplicates,
                help="Rename one of the classes with a class substitution, "
                "or change the class safe prefix.",
                docs="https://xsdata.readthedocs.io/en/latest/codegen/config/#found-classes-with-the-same-name",
            )

    def validate_imports(self, classes: list[Class]) -> None:
        """Import the generated modules.

        Args:
            classes: A list of class instances

        Raises:
            ImportError: On circular imports
        """
        sys.path.insert(0, str(Path.cwd().absolute()))
        for module in sorted({obj.target_module for obj in classes}):
            logger.debug(f"Importing: {module}")
            importlib.import_module(module)

    def render_package(self, classes: list[Class], module: str) -> str:
        """Render the package for the given classes.

        Args:
            classes: A list of class instances
            module: The target dot notation path

        Returns:
            The rendered package output.
        """
        imports = [
            Import(qname=obj.qname, source=obj.target_module)
            for obj in sorted(classes, key=lambda x: x.name)
        ]
        DependenciesResolver.resolve_conflicts(imports, set())

        return self.env.get_template(self.package_template).render(
            imports=imports,
            module=module,
        )

    def render_module(
        self,
        resolver: DependenciesResolver,
        classes: list[Class],
    ) -> str:
        """Render the module for the given classes.

        Args:
            resolver: The dependencies resolver
            classes: A list of class instances

        Returns:
            The rendered module output.
        """
        if len({x.target_namespace for x in classes}) == 1:
            module_namespace = classes[0].target_namespace
        else:
            module_namespace = None

        resolver.process(classes)
        imports = resolver.sorted_imports()
        classes = resolver.sorted_classes()
        names = {self.filters.class_name(imp.name) for imp in imports}
        for obj in classes:
            names.update(self.local_names(obj))
        self.filters.alias_imports(names)
        output = self.render_classes(classes, module_namespace)
        module = classes[0].target_module

        return self.env.get_template(self.module_template).render(
            output=output,
            classes=classes,
            module=module,
            imports=imports,
            namespace=module_namespace,
        )

    def local_names(self, obj: Class) -> Iterator[str]:
        """Yield the names the class and its inner classes define."""
        yield self.filters.class_name(obj.name)
        for attr in obj.attrs:
            yield self.filters.field_name(attr.name, obj.name)
        for inner in obj.inner:
            yield from self.local_names(inner)

    def render_classes(
        self,
        classes: list[Class],
        module_namespace: str | None,
    ) -> str:
        """Render the classes source code in a module.

        Args:
            classes: A list of class instances
            module_namespace: The module namespace URI

        Returns:
            The rendered classes source code output.
        """

        def render_class(obj: Class) -> str:
            """Render class or enumeration."""
            if obj.is_enumeration:
                template = self.enum_template
            elif obj.is_service:
                template = self.service_template
            else:
                template = self.class_template

            return (
                self.env.get_template(template)
                .render(
                    obj=obj,
                    module_namespace=module_namespace,
                )
                .strip()
            )

        return "\n".join(map(render_class, classes))

    def module_name(self, name: str) -> str:
        """Convert the given module name to safe snake case."""
        return self.filters.module_name(name)

    def package_name(self, name: str) -> str:
        """Convert the given package name to safe snake case."""
        return self.filters.package_name(name)

    @classmethod
    def ensure_packages(cls, package: Path) -> Iterator[GeneratorResult]:
        """Ensure __init__.py files exists recursively in the package.

        Args:
            package: The package file path

        Yields:
            An iterator of generator result instances.
        """
        cwd = Path.cwd()
        while cwd < package:
            init = package.joinpath("__init__.py")
            if not init.exists():
                yield GeneratorResult(
                    path=init, title="init", source="# nothing here\n"
                )
            package = package.parent

    @classmethod
    def init_filters(cls, config: GeneratorConfig) -> Filters:
        """Initialize the filters instance by the generator configuration."""
        return Filters(config)

    def ruff_code(self, file_paths: list[str]) -> None:
        """Run ruff lint and format on a list of file names.

        The ruff installed next to xsdata wins over the one on the PATH.
        It reads the names from a file, a command line has a maximum length.

        Args:
            file_paths: A list of files to format and check
        """
        ruff_config = Path(__file__).parent.joinpath("generated.toml")
        scripts = sysconfig.get_path("scripts")
        ruff = shutil.which("ruff", path=scripts) or shutil.which("ruff")
        if not ruff:
            raise CodegenError("Ruff is not installed", fix='pip install "xsdata[cli]"')

        commands = [
            [
                ruff,
                "check",
                "--config",
                str(ruff_config),
                "--config",
                f"line-length={self.config.output.max_line_length}",
                "--fix",
                "--unsafe-fixes",
                "--exit-zero",
            ],
            [
                ruff,
                "format",
                "--config",
                str(ruff_config),
                "--config",
                f"line-length={self.config.output.max_line_length}",
            ],
        ]
        try:
            with tempfile.TemporaryDirectory() as folder:
                args_file = Path(folder, "files.txt")
                args_file.write_text("\n".join(file_paths), encoding="utf-8")
                for command in commands:
                    subprocess.run(
                        [*command, f"@{args_file}"],
                        capture_output=True,
                        check=True,
                    )
        except subprocess.CalledProcessError as e:
            details = e.stderr.decode().replace("error: ", "").strip()
            raise CodegenError(f"Ruff failed\n{details}")
