"""Turns a query such as  name = "Ann" and age > 30  into tokens."""

from dataclasses import dataclass

WORDS = {"and", "or", "not", "contains"}
SIGNS = ("<=", ">=", "!=", "=", "<", ">", "(", ")")


class QueryError(Exception):
    pass


@dataclass(frozen=True)
class Token:
    kind: str  # "word", "sign", "name", "value" or "end"
    value: object


def _string(text, start):
    """Read a quoted string. A backslash keeps the next character as it is."""
    out, i = [], start + 1
    while i < len(text):
        if text[i] == "\\" and i + 1 < len(text):
            out.append(text[i + 1])
            i += 2
        elif text[i] == '"':
            return "".join(out), i + 1
        else:
            out.append(text[i])
            i += 1
    raise QueryError("a string is not closed")


def tokens(text):
    out, i = [], 0
    while i < len(text):
        c = text[i]
        if c.isspace():
            i += 1
        elif c == '"':
            value, i = _string(text, i)
            out.append(Token("value", value))
        elif sign := next((s for s in SIGNS if text.startswith(s, i)), None):
            out.append(Token("sign", sign))
            i += len(sign)
        elif c.isdigit() or c == "-":
            j = i + 1
            while j < len(text) and (text[j].isdigit() or text[j] == "."):
                j += 1
            try:
                out.append(Token("value", float(text[i:j])))
            except ValueError:
                raise QueryError(f"bad number: {text[i:j]}") from None
            i = j
        elif c.isalpha() or c == "_":
            j = i
            while j < len(text) and (text[j].isalnum() or text[j] in "_."):
                j += 1
            word = text[i:j]
            known = word.lower() in WORDS
            out.append(Token("word", word.lower()) if known else Token("name", word))
            i = j
        else:
            raise QueryError(f"unexpected character: {c}")
    return out + [Token("end", None)]
