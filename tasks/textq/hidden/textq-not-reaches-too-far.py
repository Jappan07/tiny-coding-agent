from textq.engine import query

ROWS = [{"id": i, "a": bool(i & 1) * 1, "b": bool(i & 2) * 1, "c": bool(i & 4) * 1} for i in range(8)]


def check(text, rule):
    assert query(text, ROWS) == [r for r in ROWS if rule(r["a"], r["b"], r["c"])]


def test_not_applies_to_one_term():
    check("not a = 1 and b = 1", lambda a, b, c: not a and b)
    check("not a = 1 or b = 1", lambda a, b, c: not a or b)
    check("c = 1 and not a = 1 and b = 1", lambda a, b, c: c and not a and b)
    check("not not a = 1 and b = 1", lambda a, b, c: a and b)
    check("not (a = 1 and b = 1) and c = 1", lambda a, b, c: not (a and b) and c)
