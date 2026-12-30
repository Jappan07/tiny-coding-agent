import operator

from .parser import Parser

SIGNS = {"=": operator.eq, "!=": operator.ne, "<": operator.lt, "<=": operator.le,
         ">": operator.gt, ">=": operator.ge,
         "contains": lambda have, want: str(want).lower() in str(have).lower()}


def field(record, path):
    """Look up a dotted path such as address.city. Missing gives None."""
    for part in path.split("."):
        if not isinstance(record, dict):
            return None
        record = record.get(part)
    return record


def compare(have, sign, want):
    if have is None:
        # A missing field is different from every value, and matches nothing else.
        return sign == "!="
    if sign not in ("=", "!=", "contains") and isinstance(have, str) != isinstance(want, str):
        return False
    return SIGNS[sign](have, want)


def matches(tree, record):
    kind = tree[0]
    if kind == "and":
        return matches(tree[1], record) and matches(tree[2], record)
    if kind == "or":
        return matches(tree[1], record) or matches(tree[2], record)
    if kind == "not":
        return not matches(tree[1], record)
    _, name, sign, want = tree
    return compare(field(record, name), sign, want)


def query(text, records):
    tree = Parser(text).parse()
    return [r for r in records if matches(tree, r)]
