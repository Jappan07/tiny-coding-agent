"""Grammar, loosest binding first:

    either  = both ("or" both)*
    both    = negated ("and" negated)*
    negated = "not" negated | "(" either ")" | test
    test    = name sign value | name "contains" value
"""

from .lexer import QueryError, Token, tokens


class Parser:
    def __init__(self, text):
        self.tokens, self.at = tokens(text), 0

    def peek(self):
        return self.tokens[self.at]

    def next(self):
        self.at += 1
        return self.tokens[self.at - 1]

    def accept(self, kind, value):
        if self.peek() == Token(kind, value):
            self.at += 1
            return True
        return False

    def parse(self):
        tree = self.either()
        if self.peek().kind != "end":
            raise QueryError(f"unexpected {self.peek().value!r}")
        return tree

    def either(self):
        tree = self.both()
        while self.accept("word", "or"):
            tree = ("or", tree, self.both())
        return tree

    def both(self):
        tree = self.negated()
        while self.accept("word", "and"):
            tree = ("and", tree, self.negated())
        return tree

    def negated(self):
        if self.accept("word", "not"):
            return ("not", self.negated())
        if self.accept("sign", "("):
            tree = self.either()
            if not self.accept("sign", ")"):
                raise QueryError("missing )")
            return tree
        return self.test()

    def test(self):
        name = self.next()
        if name.kind != "name":
            raise QueryError("expected a field name")
        sign = self.next()
        if sign.value in ("(", ")", "and", "or", "not", None):
            raise QueryError(f"expected a comparison after {name.value}")
        value = self.next()
        if value.kind != "value":
            raise QueryError(f"expected a value after {sign.value}")
        return ("test", name.value, sign.value, value.value)
