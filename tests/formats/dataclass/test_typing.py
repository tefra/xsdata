from collections.abc import Iterable, Mapping, Sequence
from typing import ForwardRef, List, NewType, Optional, get_args  # noqa: UP035

import pytest

from tests.formats.dataclass.cases import (
    attribute,
    attributes,
    element,
    elements,
    wildcard,
)
from xsdata.formats.dataclass.typing import (
    evaluate,
    evaluate_attribute,
    evaluate_attributes,
    evaluate_element,
    evaluate_elements,
    evaluate_wildcard,
)


def test_evaluate_with_typevar() -> None:
    result = evaluate(type["str"], None)
    assert result is str

    with pytest.raises(TypeError):
        evaluate(type["str", "int"], None)


@pytest.mark.parametrize("container", [list, List, tuple, Iterable, Sequence])  # noqa: UP006
def test_evaluate_resolves_nested_newtype_args(container) -> None:
    count = NewType("Count", int)
    maybe_label = NewType("MaybeLabel", str | None)
    annotation = container[count | maybe_label]
    original_args = get_args(annotation)
    assert evaluate(annotation, {}) == container[int | str | None]
    assert get_args(annotation) == original_args


def test_evaluate_resolves_aliases_in_typing_containers() -> None:
    label = NewType("Label", str)
    labels = NewType("Labels", Mapping[label, label])
    assert evaluate(Optional[labels], {}) == Optional[Mapping[str, str]]  # noqa: UP045
    assert evaluate(type[label], {}) is str


@pytest.mark.parametrize("supertype", ["Value", ForwardRef("Value")])
def test_evaluate_newtype_forward_refs_use_local_namespace(supertype) -> None:
    alias = NewType("Alias", supertype)
    assert evaluate(alias, {"Value": int}, {"Value": str}) is str


@pytest.mark.parametrize("supertype", ["Alias", "list[Alias]"])
def test_evaluate_rejects_recursive_newtypes(supertype) -> None:
    alias = NewType("Alias", supertype)
    with pytest.raises(TypeError, match="Recursive NewType annotations"):
        evaluate(alias, {"Alias": alias})


@pytest.mark.parametrize("case,expected", attribute.tokens)
def test_evaluate_attribute_with_tokens(case, expected) -> None:
    if expected:
        assert expected == evaluate_attribute(case, tokens=True)
    else:
        with pytest.raises(TypeError):
            evaluate_attribute(case, tokens=True)


@pytest.mark.parametrize("case,expected", attribute.not_tokens)
def test_evaluate_attribute_without_tokens(case, expected) -> None:
    if expected:
        assert expected == evaluate_attribute(case, tokens=False)
    else:
        with pytest.raises(TypeError):
            evaluate_attribute(case, tokens=False)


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
