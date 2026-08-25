from .enums import DataType, Operator
from .parser import parse_number


NUMERIC_OPERATORS = {
    Operator.LESS_THAN,
    Operator.GREATER_THAN,
    Operator.LESS_THAN_OR_EQUAL,
    Operator.GREATER_THAN_OR_EQUAL,
    Operator.EQUALS,
}

TEXT_OPERATORS = {
    Operator.EQUALS,
    Operator.CONTAINS,
    Operator.NOT_CONTAINS,
    Operator.CHANGED,
}

GENERAL_OPERATORS = {
    Operator.EXISTS,
}


def validate_rule(
    data_type: DataType | str,
    operator: Operator | str
) -> None:
    """
    Validate whether an operator is compatible with a data type.

    `exists` is a general operator and is valid for both
    number and text monitors.
    """

    if isinstance(data_type, str):
        data_type = DataType(data_type)

    if isinstance(operator, str):
        operator = Operator(operator)

    # `exists` is valid for both data types.
    if operator in GENERAL_OPERATORS:
        return

    if data_type == DataType.NUMBER:
        if operator not in NUMERIC_OPERATORS:
            raise ValueError(
                f"Operator '{operator.value}' is not supported "
                f"for data type '{data_type.value}'"
            )

    elif data_type == DataType.TEXT:
        if operator not in TEXT_OPERATORS:
            raise ValueError(
                f"Operator '{operator.value}' is not supported "
                f"for data type '{data_type.value}'"
            )

    else:
        raise ValueError(
            f"Unsupported data type: {data_type}"
        )


def evaluate(
    current_value,
    operator: Operator | str,
    expected_value=None,
    previous_value=None
) -> bool:
    """
    Evaluate a condition using already-parsed values.
    """

    if isinstance(operator, str):
        operator = Operator(operator)

    if operator == Operator.LESS_THAN:
        return current_value < expected_value

    if operator == Operator.GREATER_THAN:
        return current_value > expected_value

    if operator == Operator.LESS_THAN_OR_EQUAL:
        return current_value <= expected_value

    if operator == Operator.GREATER_THAN_OR_EQUAL:
        return current_value >= expected_value

    if operator == Operator.EQUALS:
        return current_value == expected_value

    if operator == Operator.CONTAINS:
        return expected_value.lower() in current_value.lower()

    if operator == Operator.NOT_CONTAINS:
        return expected_value.lower() not in current_value.lower()

    if operator == Operator.CHANGED:
        return (
            previous_value is not None
            and current_value != previous_value
        )

    if operator == Operator.EXISTS:
        return current_value is True

    raise ValueError(
        f"Unsupported operator: {operator}"
    )


def process_value(
    raw_value: str | None,
    data_type: DataType | str,
    operator: Operator | str,
    expected_value: str | None,
    previous_value: str | None = None
):
    """
    Convert the raw scraped value into the appropriate type,
    then evaluate the configured rule.

    Returns:
        (current_value, triggered)
    """

    if isinstance(data_type, str):
        data_type = DataType(data_type)

    if isinstance(operator, str):
        operator = Operator(operator)

    validate_rule(
        data_type=data_type,
        operator=operator
    )

    # `exists` is special:
    # it only asks whether the selected element was found.
    # It does not need an expected value or data type conversion.
    if operator == Operator.EXISTS:
        current_value = raw_value is not None

        triggered = evaluate(
            current_value=current_value,
            operator=operator
        )

        return current_value, triggered

    if raw_value is None:
        raise ValueError(
            "Cannot process a missing value "
            f"for operator '{operator.value}'"
        )

    if data_type == DataType.NUMBER:
        current_value = parse_number(raw_value)

        if expected_value is None:
            raise ValueError(
                f"Operator '{operator.value}' requires "
                "an expected value"
            )

        expected = parse_number(expected_value)

        previous = (
            parse_number(previous_value)
            if previous_value is not None
            else None
        )

    elif data_type == DataType.TEXT:
        current_value = raw_value.strip()

        expected = (
            expected_value.strip()
            if expected_value is not None
            else None
        )

        if operator in {
            Operator.EQUALS,
            Operator.CONTAINS,
            Operator.NOT_CONTAINS,
        } and expected is None:
            raise ValueError(
                f"Operator '{operator.value}' requires "
                "an expected value"
            )

        previous = previous_value

    else:
        raise ValueError(
            f"Unsupported data type: {data_type}"
        )

    triggered = evaluate(
        current_value=current_value,
        operator=operator,
        expected_value=expected,
        previous_value=previous
    )

    return current_value, triggered