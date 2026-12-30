from textq.engine import query

ROWS = [{"id": 1, "age": 20, "name": "Nonesuch"}, {"id": 2, "age": 40, "name": "Bo"},
        {"id": 3}, {"id": 4, "age": "20", "name": None}]


def ids(text):
    return [r["id"] for r in query(text, ROWS)]


def test_missing_and_mixed():
    assert ids("age < 30") == [1]
    assert ids("age >= 30") == [2]
    assert ids("age != 20") == [2, 3, 4]
    assert ids("age = 20") == [1]
    assert ids('name contains "none"') == [1]
    assert ids('name >= "A"') == [1, 2]
    assert ids("address.city != 5") == [1, 2, 3, 4]
