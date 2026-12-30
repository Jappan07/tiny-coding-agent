import pytest

from textq.engine import query
from textq.lexer import QueryError

PEOPLE = [
    {"name": "Ann", "age": 34, "address": {"city": "Pune"}},
    {"name": "Bob", "age": 19, "address": {"city": "Delhi"}},
    {"name": "Cy", "age": 52, "address": {"city": "Pune"}},
]


def names(text):
    return [p["name"] for p in query(text, PEOPLE)]


def test_comparisons():
    assert names("age >= 34") == ["Ann", "Cy"]
    assert names('address.city = "Pune" and age < 40') == ["Ann"]
    assert names('name contains "B"') == ["Bob"]


def test_and_binds_tighter_than_or():
    assert names('name = "Bob" or age > 30 and age < 40') == ["Ann", "Bob"]
    assert names('(name = "Bob" or age > 30) and age < 40') == ["Ann", "Bob"]
    assert names('(name = "Cy" or age > 30) and age < 40') == ["Ann"]


def test_not():
    assert names("not age > 30") == ["Bob"]
    assert names("not (age > 30)") == ["Bob"]


@pytest.mark.parametrize("bad", ["age >", "age", "(age > 3", 'name = "x', "age > 3 4", "= 3"])
def test_errors(bad):
    with pytest.raises(QueryError):
        names(bad)
