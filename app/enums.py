from enum import Enum


class DataType(str, Enum):
    NUMBER = "number"
    TEXT = "text"


class Operator(str, Enum):
    LESS_THAN = "less_than"
    GREATER_THAN = "greater_than"
    LESS_THAN_OR_EQUAL = "less_than_or_equal"
    GREATER_THAN_OR_EQUAL = "greater_than_or_equal"
    EQUALS = "equals"
    CONTAINS = "contains"
    NOT_CONTAINS = "not_contains"
    CHANGED = "changed"
    EXISTS = "exists"