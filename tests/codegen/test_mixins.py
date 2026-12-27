from xsdata.codegen.container import ClassContainer
from xsdata.codegen.mixins import RelativeHandlerInterface
from xsdata.codegen.models import Class
from xsdata.models.config import GeneratorConfig
from xsdata.utils.testing import AttrTypeFactory, ClassFactory, FactoryTestCase


class RelativeHandler(RelativeHandlerInterface):
    def process(self, target: Class) -> None:
        """Do nothing."""


class RelativeHandlerInterfaceTests(FactoryTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.handler = RelativeHandler(ClassContainer(GeneratorConfig()))

    def test_find_source(self) -> None:
        target = ClassFactory.create()
        other = ClassFactory.create(qname="foo")
        foo = ClassFactory.create(qname="foo")
        attr_type = AttrTypeFactory.create("foo", reference=foo.ref)
        self.handler.container.extend([other, foo])
        self.assertIs(foo, self.handler.find_source(target, attr_type))

        attr_type = AttrTypeFactory.create("bar", forward=True)
        bar = ClassFactory.create(qname="bar")
        target.inner.append(bar)
        self.assertIs(bar, self.handler.find_source(target, attr_type))

        attr_type = AttrTypeFactory.create(target.qname, circular=True)
        self.assertIs(target, self.handler.find_source(target, attr_type))
