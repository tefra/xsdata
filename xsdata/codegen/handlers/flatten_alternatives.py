from xsdata.codegen.mixins import RelativeHandlerInterface
from xsdata.codegen.models import Attr, AttrType, Class, Extension, Restrictions
from xsdata.codegen.utils import ClassUtils
from xsdata.models.enums import DataType, Tag
from xsdata.utils.constants import DEFAULT_ATTR_NAME


class FlattenAlternatives(RelativeHandlerInterface):
    """Copy the attrs of the alternative types, like optional groups."""

    __slots__ = ()

    def process(self, target: Class) -> None:
        """Replace the alternative extensions of an element with their attrs.

        The default open content of types without elements is dropped first, for
        all types, otherwise it's copied to the element. A type that extends
        itself, because its redefined schema is missing, loses that extension.

        Args:
            target: The target class instance
        """
        alternatives = [x for x in target.extensions if x.tag == Tag.ALTERNATIVE]
        target.extensions = [
            x
            for x in target.extensions
            if x.tag != Tag.ALTERNATIVE and self.find_complex_type(x.type) is not target
        ]

        implied = any(x.needs_content for x in target.attrs)
        if implied and not self.has_content(target):
            target.attrs = [x for x in target.attrs if not x.needs_content]

        inherited = {x.type.qname for x in target.extensions}
        for extension in alternatives:
            self.copy_type(target, extension.type, extension.restrictions, inherited)

    def copy_type(
        self,
        target: Class,
        tp: AttrType,
        restrictions: Restrictions,
        inherited: set[str],
    ) -> None:
        """Copy the attrs of a type, after the ones of its base types.

        A restriction repeats the attrs of its base type, they are skipped. An
        alternative derives from the type of the element, if it has one, and a
        simple type can't add anything to it.

        Args:
            target: The target class instance
            tp: The type to copy
            restrictions: The restrictions of the alternative
            inherited: The names of the types the target extends
        """
        if tp.datatype == DataType.ERROR or tp.qname in inherited:
            return

        source = self.find_complex_type(tp)
        if source:
            for extension in source.extensions:
                self.copy_type(target, extension.type, restrictions, inherited)

            if not any(
                x.tag == Tag.RESTRICTION and self.find_complex_type(x.type)
                for x in source.extensions
            ):
                group = Attr(tag=Tag.GROUP, name=source.name, restrictions=restrictions)
                target.attrs.append(group)
                ClassUtils.copy_group_attributes(source, target, group)
        elif tp.datatype == DataType.ANY_TYPE:
            extension = Extension(
                tag=Tag.EXTENSION, type=tp, restrictions=Restrictions()
            )
            target.extensions.append(extension)
        elif not inherited:
            value = Attr(
                tag=Tag.EXTENSION,
                name=DEFAULT_ATTR_NAME,
                types=[tp.clone()],
                restrictions=Restrictions(min_occurs=0, max_occurs=1),
            )
            target.attrs.append(value)

    def find_complex_type(self, tp: AttrType) -> Class | None:
        """Return the complex type with the given name, if there is one."""
        return self.container.find(tp.qname, lambda x: x.tag == Tag.COMPLEX_TYPE)

    def has_content(self, source: Class) -> bool:
        """Return whether a complex type allows any elements.

        A restriction repeats the elements of its base type, an extension
        inherits them.
        """
        return any(
            attr.tag in (Tag.ELEMENT, Tag.ANY) and not attr.needs_content
            for attr in source.attrs
        ) or any(
            ext.type.native
            or ((base := self.find_complex_type(ext.type)) and self.has_content(base))
            for ext in source.extensions
            if ext.tag == Tag.EXTENSION
        )
