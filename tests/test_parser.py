import pytest

from app.parser import parse_number


def test_parse_integer():
    assert parse_number("29999") == 29999


def test_parse_number_with_commas():
    assert parse_number("₹29,999") == 29999


def test_parse_decimal():
    assert parse_number("4.5") == 4.5


def test_parse_dollar_price():
    assert parse_number("$1,299.99") == 1299.99


def test_parse_invalid_number():
    with pytest.raises(ValueError):
        parse_number("not a number")