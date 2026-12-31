import random
import sys
import sysconfig
import tempfile
from contextlib import chdir
from pathlib import Path
from unittest import mock

from xsdata.codegen.exceptions import CodegenError
from xsdata.codegen.resolver import DependenciesResolver
from xsdata.codegen.writer import CodeWriter
from xsdata.formats.dataclass.generator import DataclassGenerator, bytecode_cache
from xsdata.models.config import GeneratorConfig
from xsdata.models.enums import DataType
from xsdata.utils.testing import AttrFactory, ClassFactory, FactoryTestCase


class DataclassGeneratorTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.maxDiff = None
        config = GeneratorConfig()
        self.generator = DataclassGenerator(config)

    def test_init_shares_bytecode_cache(self) -> None:
        other = DataclassGenerator(GeneratorConfig())

        self.assertIs(bytecode_cache, self.generator.env.bytecode_cache)
        self.assertIs(bytecode_cache, other.env.bytecode_cache)

    @mock.patch.object(DataclassGenerator, "ruff_code")
    @mock.patch.object(DataclassGenerator, "validate_imports")
    @mock.patch.object(DataclassGenerator, "render_package")
    @mock.patch.object(DataclassGenerator, "render_module")
    def test_render(
        self,
        mock_render_module,
        mock_render_package,
        mock_validate_imports,
        mock_ruff_code,
    ) -> None:
        classes = [
            ClassFactory.create(package="foo.bar", module="tests"),
            ClassFactory.create(package="bar.foo", module="tests"),
            ClassFactory.create(package="thug.life", module="tests"),
        ]

        mock_render_module.return_value = "module"
        mock_render_package.return_value = "package"

        iterator = self.generator.render(classes)

        cwd = Path.cwd()
        actual = [(out.path, out.title, out.source) for out in iterator]
        expected = [
            (cwd.joinpath("foo/bar/__init__.py"), "init", "package"),
            (cwd.joinpath("foo/__init__.py"), "init", "# nothing here\n"),
            (cwd.joinpath("bar/foo/__init__.py"), "init", "package"),
            (cwd.joinpath("bar/__init__.py"), "init", "# nothing here\n"),
            (cwd.joinpath("thug/life/__init__.py"), "init", "package"),
            (cwd.joinpath("thug/__init__.py"), "init", "# nothing here\n"),
            (cwd.joinpath("foo/bar/tests.py"), "foo.bar.tests", "module"),
            (cwd.joinpath("bar/foo/tests.py"), "bar.foo.tests", "module"),
            (cwd.joinpath("thug/life/tests.py"), "thug.life.tests", "module"),
        ]
        self.assertEqual(expected, actual)
        mock_render_package.assert_has_calls(
            [
                mock.call([classes[0]], "foo.bar"),
                mock.call([classes[1]], "bar.foo"),
                mock.call([classes[2]], "thug.life"),
            ]
        )
        mock_render_module.assert_has_calls([mock.call(mock.ANY, [x]) for x in classes])
        mock_validate_imports.assert_called_once_with(classes)

    @mock.patch.object(DataclassGenerator, "ruff_code")
    @mock.patch.object(DataclassGenerator, "validate_imports")
    def test_render_from_different_folders(self, *args) -> None:
        classes = [ClassFactory.create(package="foo", module="tests")]

        for _ in range(2):
            with tempfile.TemporaryDirectory() as folder, chdir(folder):
                cwd = Path.cwd()
                actual = [out.path for out in self.generator.render(classes)]

            expected = [cwd.joinpath("foo/__init__.py"), cwd.joinpath("foo/tests.py")]
            self.assertEqual(expected, actual)

    def test_render_leaves_other_files_alone(self) -> None:
        classes = [ClassFactory.create(package="with_other_files", module="tests")]
        source = "from os import missing\nimport sys\nmissing( )\n"

        with (
            tempfile.TemporaryDirectory() as folder,
            chdir(folder),
            mock.patch.object(sys, "path", sys.path.copy()),
            mock.patch.dict(sys.modules),
        ):
            other = Path("with_other_files/other.py")
            other.parent.mkdir()
            other.write_text(source)
            CodeWriter(self.generator).write(classes)

            self.assertEqual(source, other.read_text())
            self.assertIn("with_other_files.tests", sys.modules)
            for name in ("__init__.py", "tests.py"):
                formatted = other.with_name(name).read_text()
                self.assertTrue(formatted.endswith("\n"), name)

    def test_render_with_duplicate_class_names(self) -> None:
        classes = [
            ClassFactory.create(qname="{a}foo_bar", package="foo", module="a"),
            ClassFactory.create(qname="{b}fooBar", package="foo", module="a"),
            ClassFactory.create(qname="{a}bar", package="foo", module="a"),
            ClassFactory.create(qname="{b}bar", package="foo", module="b"),
            ClassFactory.create(qname="Meta", package="foo", module="a"),
            ClassFactory.create(qname="MetaType", package="foo", module="b"),
        ]

        with self.assertRaises(CodegenError) as cm:
            next(self.generator.render(classes))

        self.assertEqual(["foo.a.FooBar"], cm.exception.meta["classes"])
        self.assertIn("class substitution", cm.exception.meta["help"])

        with self.assertRaises(CodegenError) as cm:
            next(self.generator.render(classes[1:]))

        self.assertEqual(["foo.MetaType"], cm.exception.meta["classes"])

    def test_render_package(self) -> None:
        classes = [
            ClassFactory.create(qname="a", package="foo", module="tests"),
            ClassFactory.create(qname="b", package="foo", module="tests"),
            ClassFactory.create(qname="c", package="foo", module="tests"),
            ClassFactory.create(qname="a", package="foo", module="bar"),
        ]

        random.shuffle(classes)

        actual = self.generator.render_package(classes, "foo.tests")
        expected = (
            "from foo.bar import A as BarA\n"
            "from foo.tests import (\n"
            "    A as TestsA,\n"
            "    B,\n"
            "    C,\n"
            ")\n"
            "\n"
            "__all__ = [\n"
            '    "BarA",\n'
            '    "TestsA",\n'
            '    "B",\n'
            '    "C",\n'
            "]"
        )
        self.assertEqual(expected, actual)

    def test_render_module_with_imported_class_named_like_an_import(self) -> None:
        attrs = [
            AttrFactory.reference("Decimal"),
            AttrFactory.native(DataType.DECIMAL),
        ]
        resolver = DependenciesResolver({"Decimal": "foo.other"})

        actual = self.generator.render_module(
            resolver, [ClassFactory.create(attrs=attrs)]
        )

        self.assertIn("from decimal import Decimal as Decimal_\n", actual)
        self.assertIn("from foo.other import Decimal\n", actual)
        self.assertIn("attr_b: Decimal = ", actual)
        self.assertIn("attr_c: Decimal_ = ", actual)

        actual = self.generator.render_module(
            resolver, [ClassFactory.create(attrs=attrs[1:])]
        )

        self.assertIn("from decimal import Decimal\n", actual)
        self.assertIn("attr_c: Decimal = ", actual)

    def test_render_module(self) -> None:
        classes = [
            ClassFactory.enumeration(2, help="\n\nI am enum  "),
            ClassFactory.elements(2),
            ClassFactory.service(2),
        ]
        classes[0].attrs[0].help = "I am a member"
        classes[1].attrs[0].help = "I am a field"
        classes[2].attrs[0].default = "http://x"
        classes[2].attrs[1].default = "document"

        resolver = DependenciesResolver({})

        actual = self.generator.render_module(resolver, classes)
        expected = (
            "from __future__ import annotations\n"
            "from dataclasses import dataclass, field\n"
            "from enum import StrEnum\n"
            "\n"
            '__NAMESPACE__ = "xsdata"\n'
            "\n"
            "\n"
            "class ClassB(StrEnum):\n"
            '    """\n'
            "    I am enum.\n"
            "\n"
            "    :cvar ATTR_B: I am a member\n"
            "    :cvar ATTR_C:\n"
            '    """\n'
            "    ATTR_B = False\n"
            "    ATTR_C = False\n"
            "@dataclass(kw_only=True)\n"
            "class ClassC:\n"
            '    """\n'
            "    :ivar attr_d: I am a field\n"
            "    :ivar attr_e:\n"
            '    """\n'
            "    class Meta:\n"
            '        name = "class_C"\n'
            "\n"
            "    attr_d: str = field(\n"
            "        metadata={\n"
            '            "name": "attr_D",\n'
            '            "type": "Element",\n'
            "        }\n"
            "    )\n"
            "    attr_e: str = field(\n"
            "        metadata={\n"
            '            "name": "attr_E",\n'
            '            "type": "Element",\n'
            "        }\n"
            "    )\n"
            "class ClassD:\n"
            '    attr_f = "http://x"\n'
            '    attr_g = "document"'
        )

        self.assertEqual(expected, actual)

    def test_render_module_with_mixed_target_namespaces(self) -> None:
        classes = [
            ClassFactory.elements(1, qname="{foo}bar"),
            ClassFactory.elements(1, qname="{bar}foo"),
        ]
        resolver = DependenciesResolver({})

        actual = self.generator.render_module(resolver, classes)
        expected = (
            "from __future__ import annotations\n"
            "from dataclasses import dataclass, field\n"
            "\n"
            "\n"
            "@dataclass(kw_only=True)\n"
            "class Foo:\n"
            "    class Meta:\n"
            '        name = "foo"\n'
            '        target_namespace = "bar"\n'
            "\n"
            "    attr_c: str = field(\n"
            "        metadata={\n"
            '            "name": "attr_C",\n'
            '            "type": "Element",\n'
            "        }\n"
            "    )\n"
            "@dataclass(kw_only=True)\n"
            "class Bar:\n"
            "    class Meta:\n"
            '        name = "bar"\n'
            '        target_namespace = "foo"\n'
            "\n"
            "    attr_b: str = field(\n"
            "        metadata={\n"
            '            "name": "attr_B",\n'
            '            "type": "Element",\n'
            "        }\n"
            "    )"
        )

        self.assertEqual(expected, actual)

    def test_render_module_escapes_names_and_namespaces(self) -> None:
        classes = [
            ClassFactory.elements(1, qname='{urn:x"\\}a"b', namespace='urn:x"\\'),
        ]
        resolver = DependenciesResolver({})

        actual = self.generator.render_module(resolver, classes)
        expected = (
            "from __future__ import annotations\n"
            "from dataclasses import dataclass, field\n"
            "\n"
            '__NAMESPACE__ = "urn:x\\"\\\\"\n'
            "\n"
            "\n"
            "@dataclass(kw_only=True)\n"
            "class AB:\n"
            "    class Meta:\n"
            '        name = "a\\"b"\n'
            '        namespace = "urn:x\\"\\\\"\n'
            "\n"
            "    attr_b: str = field(\n"
            "        metadata={\n"
            '            "name": "attr_B",\n'
            '            "type": "Element",\n'
            "        }\n"
            "    )"
        )

        self.assertEqual(expected, actual)

    def test_render_module_escapes_target_namespaces(self) -> None:
        classes = [
            ClassFactory.elements(1, qname='{a"}foo'),
            ClassFactory.elements(1, qname='{b"}bar'),
        ]
        resolver = DependenciesResolver({})

        actual = self.generator.render_module(resolver, classes)

        self.assertIn('        target_namespace = "a\\""\n', actual)
        self.assertIn('        target_namespace = "b\\""\n', actual)

    def test_module_name(self) -> None:
        self.assertEqual("foo_bar", self.generator.module_name("fooBar"))
        self.assertEqual("foo_bar_wtf", self.generator.module_name("fooBar.wtf"))
        self.assertEqual("mod_1111", self.generator.module_name("1111"))
        self.assertEqual("xs_string", self.generator.module_name("xs:string"))
        self.assertEqual("foo_bar_bam", self.generator.module_name("foo:bar_bam"))
        self.assertEqual("bar_bam", self.generator.module_name("urn:bar_bam"))

    def test_package_name(self) -> None:
        self.assertEqual(
            "foo.bar_bar.pkg_1", self.generator.package_name("Foo.BAR_bar.1")
        )

        self.assertEqual("", self.generator.package_name(""))

    def test_ruff_code_with_invalid_code(self) -> None:
        src_code = (
            "class AlternativeText:\n"
            "    class Meta:\n"
            '        namespace = "xsdata"\n'
            "\n"
            "    foo: Optional[Union[]] = field(\n"
            "           init=False,\n"
            '           metadata={"type": "Ignore"}\n'
            "    )\n"
            "    bar: str\n"
            "    thug: str"
        )

        with tempfile.NamedTemporaryFile(delete=True, suffix=".py") as temp_file:
            temp_file.write(src_code.encode())
            temp_file.seek(0)

            with self.assertRaises(CodegenError):
                self.generator.ruff_code([temp_file.name])

    @mock.patch("subprocess.run")
    @mock.patch("shutil.which")
    def test_ruff_code_finds_ruff(
        self, mock_which: mock.Mock, mock_run: mock.Mock
    ) -> None:
        for found in (["env/ruff"], [None, "path/ruff"]):
            with self.subTest(found=found):
                mock_run.reset_mock()
                mock_which.side_effect = found
                self.generator.ruff_code(["a.py"])

                used = [call.args[0][:2] for call in mock_run.call_args_list]
                self.assertEqual([[found[-1], "check"], [found[-1], "format"]], used)
                mock_which.assert_any_call("ruff", path=sysconfig.get_path("scripts"))

    @mock.patch("shutil.which", return_value=None)
    def test_ruff_code_without_ruff(self, _: mock.Mock) -> None:
        with self.assertRaisesRegex(CodegenError, "Ruff is not installed"):
            self.generator.ruff_code(["a.py"])
