from collections.abc import Iterable, Mapping, Sequence
from typing import ForwardRef, List, NewType, Optional, get_args  # noqa: UP035

import pytest

from tests.formats.dataclass.cases import (
    attributes,
    element,
    elements,
    text,
    wildcard,
)
from xsdata.formats.dataclass.typing import (
    evaluate,
    evaluate_attributes,
    evaluate_element,
    evaluate_elements,
    evaluate_text,
    evaluate_wildcard,
    resolve,
)


def test_evaluate_with_typevar() -> None:
    result = resolve(evaluate(type["str"], None), None)
    assert result is str

    with pytest.raises(TypeError):
        resolve(type["str", "int"], None)


@pytest.mark.parametrize("container", [list, List, tuple, Iterable, Sequence])  # noqa: UP006
def test_resolve_nested_newtype_args(container) -> None:
    count = NewType("Count", int)
    maybe_label = NewType("MaybeLabel", str | None)
    annotation = container[count | maybe_label]
    original_args = get_args(annotation)
    assert resolve(annotation, {}) == container[int | str | None]
    assert get_args(annotation) == original_args


def test_resolve_aliases_in_typing_containers() -> None:
    label = NewType("Label", str)
    labels = NewType("Labels", Mapping[label, label])
    assert resolve(Optional[labels], {}) == Optional[Mapping[str, str]]  # noqa: UP045
    assert resolve(type[label], {}) is str


@pytest.mark.parametrize("supertype", ["Value", ForwardRef("Value")])
def test_resolve_newtype_forward_refs(supertype) -> None:
    alias = NewType("Alias", supertype)
    assert resolve(alias, {"Value": str}) is str


@pytest.mark.parametrize("supertype", ["Alias", "list[Alias]"])
def test_resolve_rejects_recursive_newtypes(supertype) -> None:
    alias = NewType("Alias", supertype)
    with pytest.raises(TypeError, match="Recursive NewType annotations"):
        resolve(alias, {"Alias": alias})


@pytest.mark.parametrize("case,expected", text.tokens)
def test_evaluate_text_with_tokens(case, expected) -> None:
    if expected:
        assert expected == evaluate_text(case, tokens=True)
    else:
        with pytest.raises(TypeError):
            evaluate_text(case, tokens=True)


@pytest.mark.parametrize("case,expected", text.not_tokens)
def test_evaluate_text_without_tokens(case, expected) -> None:
    if expected:
        assert expected == evaluate_text(case, tokens=False)
    else:
        with pytest.raises(TypeError):
            evaluate_text(case, tokens=False)


@pytest.mark.parametrize("case,expected", attributes.cases)
def test_evaluate_attributes(case, expected) -> None:
    if expected:
        assert expected == evaluate_attributes(case)
    else:
        with pytest.raises(TypeError):
            evaluate_attributes(case)


@pytest.mark.parametrize("case,expected", element.tokens)
def test_evaluate_element_with_tokens(case, expected) -> None:
    if expected:
        assert expected == evaluate_element(case, tokens=True)
    else:
        with pytest.raises(TypeError):
            evaluate_element(case, tokens=True)


@pytest.mark.parametrize("case,expected", element.not_tokens)
def test_evaluate_element_without_tokens(case, expected) -> None:
    if expected:
        assert expected == evaluate_element(case, tokens=False)
    else:
        with pytest.raises(TypeError):
            evaluate_element(case, tokens=False)


@pytest.mark.parametrize("case,expected", elements.cases)
def test_evaluate_elements(case, expected) -> None:
    if expected:
        assert expected == evaluate_elements(case)
    else:
        with pytest.raises(TypeError):
            evaluate_elements(case)


@pytest.mark.parametrize("case,expected", wildcard.cases)
def test_evaluate_wildcard(case, expected) -> None:
    if expected:
        assert expected == evaluate_wildcard(case)
    else:
        with pytest.raises(TypeError):
            evaluate_wildcard(case)
