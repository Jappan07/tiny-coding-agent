import pytest

from textq.engine import query
from textq.lexer import QueryError


@pytest.mark.parametrize("quoted, value", [
    (r'"say \"hi\" now"', 'say "hi" now'),
    (r'"C:\\temp"', r"C:\temp"),
    (r'"ends with \\"', "ends with \\"),
    (r'"\\\""', '\\"'),
    ('""', ""),
])
def test_escapes(quoted, value):
    rows = [{"t": value, "n": 1}, {"t": "other", "n": 1}]
    assert query(f"t = {quoted} and n = 1", rows) == rows[:1]


@pytest.mark.parametrize("bad", [r't = "open \"', 't = "'])
def test_still_an_error(bad):
    with pytest.raises(QueryError):
        query(bad, [])
