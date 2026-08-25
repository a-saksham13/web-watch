import pytest

from app.enums import DataType, Operator
from app.evaluator import (
    evaluate,
    process_value,
    validate_rule,
)


# ---------------------------------------------------------
# evaluate()
# ---------------------------------------------------------


def test_less_than():
    assert evaluate(
        100,
        Operator.LESS_THAN,
        200
    ) is True


def test_greater_than():
    assert evaluate(
        200,
        Operator.GREATER_THAN,
        100
    ) is True


def test_less_than_or_equal():
    assert evaluate(
        100,
        Operator.LESS_THAN_OR_EQUAL,
        100
    ) is True


def test_greater_than_or_equal():
    assert evaluate(
        100,
        Operator.GREATER_THAN_OR_EQUAL,
        100
    ) is True


def test_equals():
    assert evaluate(
        100,
        Operator.EQUALS,
        100
    ) is True


def test_contains():
    assert evaluate(
        "Applications are open",
        Operator.CONTAINS,
        "Applications"
    ) is True


def test_not_contains():
    assert evaluate(
        "Applications are closed",
        Operator.NOT_CONTAINS,
        "open"
    ) is True


def test_changed():
    assert evaluate(
        "Open",
        Operator.CHANGED,
        previous_value="Closed"
    ) is True


def test_unchanged():
    assert evaluate(
        "Open",
        Operator.CHANGED,
        previous_value="Open"
    ) is False


def test_changed_without_previous_value():
    assert evaluate(
        "Open",
        Operator.CHANGED,
        previous_value=None
    ) is False


def test_exists_true():
    assert evaluate(
        True,
        Operator.EXISTS
    ) is True


def test_exists_false():
    assert evaluate(
        False,
        Operator.EXISTS
    ) is False


# ---------------------------------------------------------
# process_value()
# ---------------------------------------------------------


def test_process_number():
    current, triggered = process_value(
        raw_value="₹29,999",
        data_type=DataType.NUMBER,
        operator=Operator.LESS_THAN,
        expected_value="30000"
    )

    assert current == 29999
    assert triggered is True


def test_process_number_not_triggered():
    current, triggered = process_value(
        raw_value="₹31,000",
        data_type=DataType.NUMBER,
        operator=Operator.LESS_THAN,
        expected_value="30000"
    )

    assert current == 31000
    assert triggered is False


def test_process_text_contains():
    current, triggered = process_value(
        raw_value="Applications are open",
        data_type=DataType.TEXT,
        operator=Operator.CONTAINS,
        expected_value="Applications"
    )

    assert current == "Applications are open"
    assert triggered is True


def test_process_text_changed():
    current, triggered = process_value(
        raw_value="Applications are open",
        data_type=DataType.TEXT,
        operator=Operator.CHANGED,
        expected_value=None,
        previous_value="Applications are closed"
    )

    assert current == "Applications are open"
    assert triggered is True


def test_process_exists_when_element_present():
    current, triggered = process_value(
        raw_value="Some element",
        data_type=DataType.TEXT,
        operator=Operator.EXISTS,
        expected_value=None
    )

    assert current is True
    assert triggered is True


def test_process_exists_when_element_missing():
    current, triggered = process_value(
        raw_value=None,
        data_type=DataType.TEXT,
        operator=Operator.EXISTS,
        expected_value=None
    )

    assert current is False
    assert triggered is False


# ---------------------------------------------------------
# Validation
# ---------------------------------------------------------


def test_valid_number_operator():
    validate_rule(
        DataType.NUMBER,
        Operator.LESS_THAN
    )


def test_valid_text_operator():
    validate_rule(
        DataType.TEXT,
        Operator.CONTAINS
    )


def test_exists_valid_for_number():
    validate_rule(
        DataType.NUMBER,
        Operator.EXISTS
    )


def test_exists_valid_for_text():
    validate_rule(
        DataType.TEXT,
        Operator.EXISTS
    )


def test_invalid_number_operator():
    with pytest.raises(ValueError):
        validate_rule(
            DataType.NUMBER,
            Operator.CONTAINS
        )


def test_invalid_text_operator():
    with pytest.raises(ValueError):
        validate_rule(
            DataType.TEXT,
            Operator.LESS_THAN
        )


# ---------------------------------------------------------
# Invalid inputs
# ---------------------------------------------------------


def test_number_requires_expected_value():
    with pytest.raises(ValueError):
        process_value(
            raw_value="29999",
            data_type=DataType.NUMBER,
            operator=Operator.LESS_THAN,
            expected_value=None
        )


def test_missing_number_value():
    with pytest.raises(ValueError):
        process_value(
            raw_value=None,
            data_type=DataType.NUMBER,
            operator=Operator.LESS_THAN,
            expected_value="30000"
        )


def test_contains_requires_expected_value():
    with pytest.raises(ValueError):
        process_value(
            raw_value="Applications are open",
            data_type=DataType.TEXT,
            operator=Operator.CONTAINS,
            expected_value=None
        )