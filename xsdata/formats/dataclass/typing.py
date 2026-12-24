import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from types import UnionType
from typing import (
    Any,
    ForwardRef,
    NamedTuple,
    NewType,
    TypeVar,
    Union,
    get_args,
    get_origin,
)

if sys.version_info[:2] >= (3, 13):
    # python 3.13+ requires type_params argument
    from typing import _eval_type as __eval_type  # type: ignore

    def _eval_type(tp: Any, globalns: Any, localns: Any) -> Any:
        return __eval_type(tp, globalns, localns, type_params=())
else:
    from typing import _eval_type  # type: ignore


NONE_TYPE = type(None)
UNION_TYPES = (Union, UnionType)
ITERABLE_TYPES = (list, tuple, Iterable, Sequence)
LIST_CONTAINERS = (Iterable, Sequence)


def _resolve_newtypes(
    annotation: Any, globalns: Any, localns: Any, seen: tuple[Any, ...] = ()
) -> Any:
    """Resolve nominal aliases and their supertypes in the field's namespace."""
    while isinstance(annotation, NewType):
        if annotation in seen:
            raise TypeError("Recursive NewType annotations are not supported")
        seen = (*seen, annotation)
        annotation = annotation.__supertype__
        if isinstance(annotation, str):
            annotation = ForwardRef(annotation)
        annotation = _eval_type(annotation, globalns, localns)

    origin = get_origin(annotation)
    args = get_args(annotation)
    if not args or origin not in UNION_TYPES + ITERABLE_TYPES + (dict, Mapping, type):
        return annotation

    resolved = tuple(
        arg if type(arg) is type else _resolve_newtypes(arg, globalns, localns, seen)
        for arg in args
    )
    if resolved == args:
        return annotation

    if origin in UNION_TYPES:
        # Rebuilding the union flattens any union exposed by an alias.
        return Union[resolved]  # noqa: UP007
    if hasattr(annotation, "copy_with"):
        return annotation.copy_with(resolved)
    return origin[resolved]


def evaluate(tp: Any, globalns: Any, localns: Any = None) -> Any:
    """Analyze/Validate the typing annotation."""
    result = _resolve_newtypes(_eval_type(tp, globalns, localns), globalns, localns)

    # Ugly hack for the Type["str"]
    # Let's switch to ForwardRef("str")
    if get_origin(result) is type:
        args = get_args(result)
        if len(args) != 1:
            raise TypeError

        return args[0]

    return result


class Result(NamedTuple):
    """Analyze Result Object."""

    types: tuple[type[Any], ...]
    factory: Callable | None = None
    tokens_factory: Callable | None = None
    optional: bool = False


def analyze_token_args(origin: Any, args: tuple[Any, ...]) -> tuple[Any]:
    """Analyze token arguments.

    Ensure it only has one argument, filter out ellipsis.

    Args:
        origin: The annotation origin
        args: The annotation arguments

    Returns:
        A tuple that contains only one arg

    Raises:
        TypeError: If the origin is not list or tuple,
            and it has more than one argument

    """
    if origin in ITERABLE_TYPES:
        args = filter_ellipsis(args)
        if len(args) == 1:
            return args

    raise TypeError


def analyze_optional_origin(
    origin: Any, args: tuple[Any, ...], types: tuple[Any, ...]
) -> tuple[Any, ...]:
    """Analyze optional type annotations.

    Remove the NoneType, adjust and return the origin, args and types.

    Args:
        origin: The annotation origin
        args: The annotation arguments
        types: The annotation types

    Returns:
        The old or new origin args and types.
    """
    if origin in UNION_TYPES:
        new_args = filter_none_type(args)
        if len(new_args) == 1:
            return get_origin(new_args[0]), get_args(new_args[0]), new_args

    return origin, args, types


def filter_none_type(args: tuple[Any, ...]) -> tuple[Any, ...]:
    """Filter out none types from args."""
    return tuple(arg for arg in args if arg is not NONE_TYPE)


def filter_ellipsis(args: tuple[Any, ...]) -> tuple[Any]:
    """Filter out ellipsis from args."""
    return tuple(arg for arg in args if arg is not Ellipsis)


def evaluate_text(annotation: Any, tokens: bool = False) -> Result:
    """Run exactly the same validations with attribute."""
    return evaluate_attribute(annotation, tokens)


def evaluate_attribute(annotation: Any, tokens: bool = False) -> Result:
    """Validate annotations for an XML attribute."""
    types = (annotation,)
    origin = get_origin(annotation)
    args = get_args(annotation)
    tokens_factory = None

    if origin in UNION_TYPES:
        optional = NONE_TYPE in args
    else:
        optional = False

    if tokens:
        origin, args, types = analyze_optional_origin(origin, args, types)

        args = analyze_token_args(origin, args)
        tokens_factory = origin
        if tokens_factory in LIST_CONTAINERS:
            tokens_factory = list

        origin = get_origin(args[0])

        if origin in UNION_TYPES:
            args = get_args(args[0])
        elif origin:
            raise TypeError

    if origin in UNION_TYPES:
        types = filter_none_type(args)
    elif origin is None:
        types = args or (annotation,)
    else:
        raise TypeError

    if any(get_origin(tp) for tp in types):
        raise TypeError

    return Result(types=types, tokens_factory=tokens_factory, optional=optional)


def evaluate_attributes(annotation: Any, **_: Any) -> Result:
    """Validate annotations for XML wildcard attributes."""
    if annotation is dict:
        args = ()
    else:
        origin = get_origin(annotation)
        args = get_args(annotation)

        if origin is not dict and origin is not Mapping:
            raise TypeError

    if args and not all(arg is str for arg in args):
        raise TypeError

    # Attributes always have optional=False (nothing else is supported)
    return Result(types=(str,), factory=dict, optional=False)


def evaluate_element(annotation: Any, tokens: bool = False) -> Result:
    """Validate annotations for an XML element."""
    # Only the derived element value field is allowed a typevar
    if isinstance(annotation, TypeVar) and annotation.__bound__ is object:
        annotation = object

    types = (annotation,)
    origin = get_origin(annotation)
    args = get_args(annotation)
    tokens_factory = factory = None

    # Compute optional status from original annotation before any processing
    if origin in UNION_TYPES:
        optional = NONE_TYPE in args
    else:
        optional = False

    origin, args, types = analyze_optional_origin(origin, args, types)

    if tokens:
        args = analyze_token_args(origin, args)

        tokens_factory = origin
        origin, args, types = analyze_optional_origin(
            get_origin(args[0]), get_args(args[0]), args
        )

    if origin in ITERABLE_TYPES:
        args = tuple(arg for arg in args if arg is not Ellipsis)
        if len(args) != 1:
            raise TypeError

        if tokens_factory:
            factory = tokens_factory
            tokens_factory = origin
        else:
            factory = origin

        types = args
        origin = get_origin(args[0])
        args = get_args(args[0])

    if origin in UNION_TYPES:
        types = filter_none_type(args)
    elif origin:
        raise TypeError

    if factory in LIST_CONTAINERS:
        factory = list

    if tokens_factory in LIST_CONTAINERS:
        tokens_factory = list

    return Result(
        types=types,
        factory=factory,
        tokens_factory=tokens_factory,
        optional=optional,
    )


def evaluate_elements(annotation: Any, **_: Any) -> Result:
    """Validate annotations for an XML compound field."""
    result = evaluate_element(annotation, tokens=False)

    for tp in result.types:
        evaluate_element(tp, tokens=False)

    return Result(types=(object,), factory=result.factory, optional=result.optional)


def evaluate_wildcard(annotation: Any, **_: Any) -> Result:
    """Validate annotations for an XML wildcard."""
    origin = get_origin(annotation)
    factory = None

    # Compute optional status from original annotation
    if origin in UNION_TYPES:
        args = get_args(annotation)
        optional = NONE_TYPE in args
    else:
        optional = False

    if origin in UNION_TYPES:
        types = filter_none_type(args)
    elif origin in ITERABLE_TYPES:
        factory = list if origin in LIST_CONTAINERS else origin
        types = filter_ellipsis(get_args(annotation))
    elif origin is None:
        types = (annotation,)
    else:
        raise TypeError

    if len(types) != 1 or object not in types:
        raise TypeError

    return Result(types=types, factory=factory, optional=optional)
