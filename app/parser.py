import re


def parse_number(value: str) -> float:
    """
    Convert a string containing a number into a float.

    Examples:
        "₹29,999" -> 29999.0
        "$1,299.99" -> 1299.99
        "32.5" -> 32.5
    """

    cleaned = value.replace(",", "").strip()

    match = re.search(
        r"-?\d+(?:\.\d+)?",
        cleaned
    )

    if match is None:
        raise ValueError(
            f"Could not parse a number from: {value}"
        )

    return float(match.group())