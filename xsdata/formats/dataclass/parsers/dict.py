import copy
from collections.abc import Iterable, Sequence
from contextlib import suppress
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any, get_args, get_origin

from xsdata.exceptions import ParserError
from xsdata.formats.converter import converter
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.models.elements import XmlMeta, XmlVar
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.utils import ParserUtils
from xsdata.formats.types import T
from xsdata.utils import collections
from xsdata.utils.constants import EMPTY_MAP


@dataclass
class DictDecoder:
    """Bind a dictionary or a list of dictionaries to data models.

    Args:
        config: Parser configuration
        context: The models context instance

    Attributes:
        winners: The best class per object and candidates. The nested objects are
            part of every attempt to bind their parents, without it the attempts
            multiply per level.
        subclasses: The sorted subclasses per declared types, for one document
        candidates: The matching classes and their best scores per classes, keys
            and kinds of values, for one document
    """

    config: ParserConfig = field(default_factory=ParserConfig)
    context: XmlContext = field(default_factory=XmlContext)
    winners: dict[tuple[int, tuple[type, ...]], tuple[dict, type | None]] | None = (
        field(init=False, default=None, repr=False, compare=False)
    )
    subclasses: dict[tuple[type, ...], tuple[type, ...]] = field(
        init=False, default_factory=dict, repr=False, compare=False
    )
    candidates: dict[tuple, list[tuple[XmlMeta, tuple[float, int], set[str]]]] = field(
        init=False, default_factory=dict, repr=False, compare=False
    )

    def decode(self, data: list | dict, clazz: type[T] | None = None) -> T:
        """Parse the input stream into the target class type.

        If no clazz is provided, the binding context will try
        to locate it from imported dataclasses.

        Args:
            data: A dictionary or list of dictionaries
            clazz: The target class type to decode the input data

        Returns:
            An instance of the specified class representing the decoded content.
        """
        # Models can be imported between two documents, and the candidates pile up
        self.subclasses = {}
        self.candidates = {}
        tp = self.verify_type(clazz, data)
        if not isinstance(data, list):
            return self.bind_dataclass(data, tp)

        return [self.bind_dataclass(obj, tp) for obj in data]  # type: ignore

    def verify_type(self, clazz: type[T] | None, data: dict | list) -> type[T]:
        """Verify the given data matches the given clazz.

        If no clazz is provided, the binding context will try
        to locate it from imported dataclasses.

        Args:
            clazz: The target class type to parse  object
            data: The loaded dictionary or list of dictionaries

        Returns:
            The clazz type to bind the loaded data.
        """
        if clazz is None:
            return self.detect_type(data)

        try:
            origin = get_origin(clazz)
            list_type = False
            if origin is list:
                list_type = True
                args = get_args(clazz)

                if len(args) != 1 or not self.context.class_type.is_model(args[0]):
                    raise TypeError

                clazz = args[0]
            elif origin is not None:
                raise TypeError
        except TypeError:
            raise ParserError(f"Invalid clazz argument: {clazz}")

        if list_type != isinstance(data, list):
            if list_type:
                raise ParserError("Document is object, expected array")
            raise ParserError("Document is array, expected object")

        return clazz  # type: ignore

    def detect_type(self, data: dict | list) -> type[T]:
        """Locate the target clazz type from the data keys.

        Args:
            data: The loaded dictionary or list of dictionaries

        Returns:
            The clazz type to bind the loaded data.
        """
        if not data:
            raise ParserError("Document is empty, can not detect type")

        keys = data[0].keys() if isinstance(data, list) else data.keys()
        clazz: type[T] | None = self.context.find_type_by_fields(
            set(keys), self.config.globalns
        )

        if clazz:
            return clazz

        raise ParserError(f"Unable to locate model with properties({list(keys)})")

    def bind_dataclass(self, data: dict, clazz: type[T]) -> T:
        """Create a new instance of the given class type with the given data.

        Args:
            data: The loaded data
            clazz: The target class type to bind the input data

        Returns:
            An instance of the class type representing the parsed content.
        """
        if data.keys() == self.context.class_type.derived_keys:
            return self.bind_derived_dataclass(data, clazz)

        meta = self.context.build(clazz, globalns=self.config.globalns)

        params = {}
        for key, value in data.items():
            var = self.find_var(meta.find_vars(key), key, value)

            if var is None:
                if self.config.fail_on_unknown_properties:
                    raise ParserError(f"Unknown property {clazz.__qualname__}.{key}")
                continue

            if var.wrapper:
                value = value[var.local_name]

            value = self.bind_value(meta, var, value)
            if var.init:
                params[var.name] = value
            else:
                ParserUtils.validate_fixed_value(meta, var, value)

        text = meta.text
        if text and text.name not in params and ParserUtils.accepts_empty_text(text):
            params[text.name] = ParserUtils.parse_var(
                meta=meta,
                var=text,
                config=self.config,
                value="",
                ns_map=EMPTY_MAP,
            )

        create = self.config.class_factory or self.context.class_type.create
        try:
            return create(clazz, params)
        except TypeError as e:
            ParserUtils.reject_missing(meta, params, self.context.class_type)
            raise ParserError(e)

    def bind_derived_dataclass(self, data: dict, clazz: type[T]) -> Any:
        """Bind the input data to the given class type.

        Examples:
            {
                "qname": "foo",
                "type": "my:type",
                "value": {"prop": "value"}
            }

        Args:
            data: The derived element dictionary
            clazz: The target class type to bind the input data

        Returns:
            An instance of the class type representing the parsed content.
        """
        qname = data["qname"]
        xsi_type = data["type"]
        params = data["value"]

        generic = self.context.class_type.derived_element

        if clazz is generic:
            real_clazz: type[T] | None = None
            if xsi_type:
                real_clazz = self.context.find_type(xsi_type)

            if real_clazz is None:
                raise ParserError(
                    f"Unable to locate derived model "
                    f"with properties({list(params.keys())})"
                )
        else:
            real_clazz = self.context.fetch(
                clazz, xsi_type=xsi_type, globalns=self.config.globalns
            ).clazz

        value = self.bind_dataclass(params, real_clazz)
        return generic(qname=qname, type=xsi_type, value=value)

    def bind_best_dataclass(self, data: dict, classes: Iterable[type[T]]) -> T:
        """Bind the input data to all the given classes and return best match.

        Args:
            data: The derived element dictionary
            classes: The target class types to try, the one with the fewest
                fields missing from the data wins on a tie, then the first one

        Returns:
            An instance of one of the class types representing the parsed content.
        """
        decoder = self
        winners = self.winners
        if winners is None:
            winners = {}
            decoder = copy.copy(self)
            decoder.config = replace(self.config, fail_on_converter_warnings=True)
            decoder.winners = winners

        classes = tuple(classes)
        key = (id(data), classes)
        if key in winners:
            _, winner = winners[key]
            obj = decoder.bind_dataclass(data, winner) if winner else None
        else:
            obj, winner = decoder.find_best_match(data, classes)
            # Keep the data as well, to protect the id from being reused
            winners[key] = data, winner

        if obj:
            return obj

        raise ParserError(
            f"Failed to bind object with properties({list(data.keys())}) "
            f"to any of the {[cls.__qualname__ for cls in classes]}"
        )

    def find_best_match(
        self, data: dict, classes: tuple[type, ...]
    ) -> tuple[Any, type | None]:
        """Bind the input data to all the given classes and return the best match.

        Args:
            data: The loaded data
            classes: The target class types to try

        Returns:
            The instance with the best score and its class type, or a tuple
            of none if the data doesn't fit any.
        """
        obj = None
        winner = None
        max_score = (-1.0, 0)
        bound: set[tuple[type, ...]] = set()
        for meta, best, names in self.find_candidates(data, classes):
            # The first class wins a tie, more classes with
            # the same fields can't beat it
            owners = meta.get_field_owners()
            if owners in bound or (winner and best <= max_score):
                continue

            candidate: Any = None
            with suppress(Exception):
                candidate = self.bind_dataclass(data, meta.clazz)

            if candidate is None:
                continue

            bound.add(owners)

            # A default value says nothing about how well the data fits
            score = self.context.class_type.score_object(candidate, names), best[1]
            if score > max_score:
                max_score = score
                obj = candidate
                winner = meta.clazz

        return obj, winner

    def find_candidates(
        self, data: dict, classes: tuple[type, ...]
    ) -> list[tuple[XmlMeta, tuple[float, int], set[str]]]:
        """Find the classes that have all the fields of the data.

        Args:
            data: The loaded data
            classes: The target class types to try

        Returns:
            The metadata of the classes, with the best score they can get, the
            negative number of fields missing from the data, and the names of
            the class fields that are in the data.
        """
        # The best score only depends on the types of the values, and if they are []
        kinds = tuple([value != [] and type(value) for value in data.values()])
        shape = classes, tuple(data), kinds
        candidates = self.candidates.get(shape)
        if candidates is not None:
            return candidates

        keys = set(data)
        candidates = []
        for clazz in classes:
            if not self.context.class_type.is_model(clazz):
                continue

            if self.context.local_names_match(keys, clazz, self.config.globalns):
                meta = self.context.build(clazz)
                missing = -len(meta.get_field_names() - keys)
                names = {var.name for key in keys for var in meta.find_vars(key)}
                candidates.append((meta, (self.best_score(meta, data), missing), names))

        self.candidates[shape] = candidates
        return candidates

    @classmethod
    def best_score(cls, meta: XmlMeta, data: dict) -> float:
        """Return the best score the class can get, without binding the data.

        The weights have to match the class type `score_object`.

        Args:
            meta: The xml meta instance of the class
            data: The loaded data

        Returns:
            The upper limit of the score.
        """
        score = 0.0
        for key, value in data.items():
            for var in meta.find_vars(key):
                if value is None:
                    if var.default is not None:
                        score += 1.0 if isinstance(var.default, str) else 1.5
                    elif var.elements and any(
                        choice.default is not None for choice in var.elements.values()
                    ):
                        score += 1.5
                elif var.tokens or var.list_element:
                    if value != []:
                        score += 1.5
                elif isinstance(value, str) and all(
                    issubclass(tp, str) for tp in var.types
                ):
                    score += 1.0
                else:
                    score += 1.5

        return score

    def bind_value(
        self,
        meta: XmlMeta,
        var: XmlVar,
        value: Any,
        recursive: bool = False,
    ) -> Any:
        """Main entry point for binding values.

        Args:
            meta: The parent xml meta instance
            var: The xml var descriptor for the field
            value: The data value
            recursive: Whether this is a recursive call

        Returns:
            The parsed object
        """
        # xs:anyAttributes get it out of the way, it's the mapping exception!
        if var.is_attributes:
            return dict(value)

        # Repeating element, recursively bind the values
        if not recursive and var.list_element and collections.is_array(value):
            assert var.factory is not None
            return var.factory(
                self.bind_value(meta, var, val, recursive=True) for val in value
            )

        # If not dict this is a text or tokens value.
        if not isinstance(value, dict):
            return self.bind_text(meta, var, value)

        keys = value.keys()
        if keys == self.context.class_type.any_keys:
            # Bind data to AnyElement dataclass
            return self.bind_dataclass(value, self.context.class_type.any_element)

        if keys == self.context.class_type.derived_keys:
            # Bind data to AnyElement dataclass
            return self.bind_derived_value(meta, var, value)

        # Bind data to a user defined dataclass
        return self.bind_complex_type(meta, var, value)

    def bind_text(self, meta: XmlMeta, var: XmlVar, value: Any) -> Any:
        """Bind text/tokens value entrypoint.

        Args:
            meta: The parent xml meta instance
            var: The xml var descriptor for the field
            value: The data value

        Returns:
            The parsed tokens or text value.
        """
        if var.is_elements:
            # Compound field we need to match the value to one of the choice elements
            check_subclass = self.context.class_type.is_model(value)
            choice = var.find_value_choice(value, check_subclass)
            if choice:
                return self.bind_text(meta, choice, value)

            if value is None:
                return value

            raise ParserError(
                f"Failed to bind '{value}' "
                f"to {meta.clazz.__qualname__}.{var.name} field"
            )

        if var.any_type or var.is_wildcard:
            # field can support any object return the value as it is
            return value

        if value is None:
            return ParserUtils.parse_value(
                None, var.types, var.default, tokens_factory=var.tokens_factory
            )

        if type(value) is not str:
            value = converter.serialize(value)

        # Convert value according to the field types
        return ParserUtils.parse_var(
            meta=meta,
            var=var,
            config=self.config,
            value=value,
            ns_map=EMPTY_MAP,
        )

    def bind_complex_type(self, meta: XmlMeta, var: XmlVar, data: dict) -> Any:
        """Bind complex values entrypoint.

        Args:
            meta: The parent xml meta instance
            var: The xml var descriptor for the field
            data: The complex data value

        Returns:
            The parsed dataclass instance.
        """
        if var.is_clazz_union:
            # Union of dataclasses
            return self.bind_declared_dataclass(data, var.types)
        if var.elements:
            # Compound field with multiple choices
            return self.bind_declared_dataclass(data, var.element_types)
        if var.any_type or var.is_wildcard:
            # xs:anyType element, check all meta classes
            return self.bind_declared_dataclass(data, meta.element_types)

        if var.clazz is None:
            raise ParserError(
                f"Failed to bind object with properties({list(data.keys())}) "
                f"to {meta.clazz.__qualname__}.{var.name} field"
            )

        # field annotation might be an abstract/base type
        if var.clazz.__subclasses__():
            subclasses = self.sorted_subclasses((var.clazz,))
            return self.bind_best_dataclass(data, (var.clazz, *subclasses))

        return self.bind_dataclass(data, var.clazz)

    def bind_declared_dataclass(self, data: dict, types: Sequence[type]) -> Any:
        """Bind the data to the best match of the declared types of a field.

        The subclasses are only tried when none of the declared types bind,
        otherwise they could win over another declared type.

        Args:
            data: The complex data value
            types: The declared types of the field

        Returns:
            The parsed dataclass instance.
        """
        try:
            return self.bind_best_dataclass(data, types)
        except ParserError:
            with suppress(ParserError):
                subclasses = self.sorted_subclasses(tuple(types))
                return self.bind_best_dataclass(data, subclasses)
            raise

    def sorted_subclasses(self, types: tuple[type, ...]) -> tuple[type, ...]:
        """Return all the subclasses of the given types.

        Any class comes before its own subclasses, then later classes
        come first.

        Args:
            types: The declared types of a field

        Returns:
            The unique subclasses in the order they should be tried.
        """
        result = self.subclasses.get(types)
        if result is not None:
            return result

        subclasses = [
            subclass
            for tp in types
            if self.context.class_type.is_model(tp)
            for subclass in self.context.get_subclasses(tp)
        ]
        ordered = sorted(reversed(subclasses), key=lambda c: len(c.__mro__))  # noqa: C414
        result = tuple(dict.fromkeys(ordered))
        self.subclasses[types] = result
        return result

    def bind_derived_value(self, meta: XmlMeta, var: XmlVar, data: dict) -> Any:
        """Bind derived data entrypoint.

        The data is representation of a derived element, e.g. {
            "qname": "foo",
            "type": "my:type"
            "value": Any
        }

        The data value can be a primitive value or a complex value.

        Args:
            meta: The parent xml meta instance
            var: The xml var descriptor for the field
            data: The derived element data

        Returns:
            The parsed object.
        """
        qname = data["qname"]
        xsi_type = data["type"]
        params = data["value"]

        if var.elements:
            choice = var.find_choice(qname)
            if choice is None:
                raise ParserError(
                    f"Unable to locate compound element"
                    f" {meta.clazz.__qualname__}.{var.name}[{qname}]"
                )
            return self.bind_derived_value(meta, choice, data)

        if not isinstance(params, dict):
            # Is this scenario still possible???
            value = self.bind_text(meta, var, params)
        elif xsi_type and var.clazz:
            globalns = self.config.globalns
            metas = [
                self.context.fetch(tp, xsi_type=xsi_type, globalns=globalns)
                for tp in var.types
                if self.context.class_type.is_model(tp)
            ]
            named = [meta for meta in metas if meta.target_qname == xsi_type]
            classes = [meta.clazz for meta in named or metas]
            if len(classes) > 1:
                value = self.bind_best_dataclass(params, classes)
            else:
                value = self.bind_dataclass(params, classes[0])
        elif xsi_type and (var.any_type or var.is_wildcard):
            clazz: type | None = self.context.find_type(xsi_type)

            if clazz is None:
                raise ParserError(f"Unable to locate xsi:type `{xsi_type}`")

            value = self.bind_dataclass(params, clazz)
        elif var.clazz or xsi_type:
            value = self.bind_complex_type(meta, var, params)
        else:
            value = self.bind_best_dataclass(params, meta.element_types)

        generic = self.context.class_type.derived_element
        return generic(qname=qname, value=value, type=xsi_type)

    @classmethod
    def find_var(
        cls,
        xml_vars: Sequence[XmlVar],
        key: str,
        value: Any,
    ) -> XmlVar | None:
        """Match the name to a xml variable.

        Args:
            xml_vars: A list of xml vars
            key: A key from the loaded data
            value: The data assigned to the key

        Returns:
            One of the xml vars, if all search attributes match, None otherwise.
        """
        for var in xml_vars:
            if var.local_name == key and not var.wrapper:
                if cls.accepts_value(var, value):
                    return var
            elif (
                var.wrapper == key
                and isinstance(value, dict)
                and var.local_name in value
                and cls.accepts_value(var, value[var.local_name])
            ):
                return var
        return None

    @classmethod
    def accepts_value(cls, var: XmlVar, value: Any) -> bool:
        """Return whether the var and the value are both arrays or neither is.

        The tokens of a compound field and an enum member with a list of values
        are also arrays in the data.

        Args:
            var: The xml var instance
            value: The data value

        Returns:
            The boolean result.
        """
        if value is None and var.nillable and not var.list_element:
            # Nillable tokens fields are also optional
            return True

        is_array = collections.is_array(value)
        if is_array == (var.list_element or var.tokens):
            return True

        if is_array and any(choice.tokens for choice in var.elements.values()):
            return True

        return is_array and any(
            collections.is_array(member.value)
            for tp in var.types
            if issubclass(tp, Enum)
            for member in tp
        )
