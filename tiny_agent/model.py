"""Talks to Claude, and refuses to spend more than it was given."""

import json
import threading
from dataclasses import dataclass, field

DEFAULT_MODEL = "claude-opus-5-6"

# US dollars per million tokens, checked December 2026:
# (input, cache write, cache read, output)
PRICES = {
    "claude-opus-5-6": (4.00, 5.00, 0.20, 20.00),
    "claude-sonnet-5-6": (2.00, 2.50, 0.10, 10.00),
}


class BudgetExceeded(Exception):
    """The next call could go over the spending cap, so it was not made."""


@dataclass
class Reply:
    """One answer from the model. `content` must go back into the history unchanged."""

    content: list
    stop_reason: str
    cost: float = 0.0
    tokens: dict = field(default_factory=dict)


class Budget:
    """A spending cap that several agents can share.

    Money is set aside before each call for the most it could cost, then the
    difference is given back. So the cap holds even with calls in parallel.
    """

    def __init__(self, dollars):
        self.cap, self.spent, self.held = dollars, 0.0, 0.0
        self.lock = threading.Lock()

    def hold(self, least, most):
        with self.lock:
            free = self.cap - self.spent - self.held
            if free < least:
                raise BudgetExceeded(f"${self.spent:.2f} of ${self.cap:.2f} spent")
            amount = min(free, most)
            self.held += amount
            return amount

    def settle(self, held, cost):
        with self.lock:
            self.held -= held
            self.spent += cost


class Claude:
    max_tokens, min_tokens = 16_000, 2_000

    def __init__(self, budget, model=DEFAULT_MODEL, effort="medium", client=None):
        if model not in PRICES:
            raise ValueError(f"add {model} to PRICES first, so its cost can be capped")
        if client is None:
            import anthropic
            client = anthropic.Anthropic()
        self.client, self.budget, self.model, self.effort = client, budget, model, effort

    def ask(self, system, messages, tools):
        """Send the whole conversation and return a Reply."""
        price_in, price_write, price_read, price_out = (p / 1e6 for p in PRICES[self.model])
        # Real text has 3 or more bytes per token, so half the bytes is a safe guess.
        most_input = len(json.dumps([system, messages, tools]).encode()) / 2 + 2_000
        fixed = most_input * price_write
        held = self.budget.hold(fixed + self.min_tokens * price_out,
                                fixed + self.max_tokens * price_out)
        cost = held  # if the call dies midway, assume the worst
        try:
            with self.client.messages.stream(
                model=self.model, system=system, messages=messages, tools=tools,
                max_tokens=round((held - fixed) / price_out),
                thinking={"type": "adaptive"}, output_config={"effort": self.effort},
                cache_control={"type": "ephemeral"},  # each turn rereads the last one cheaply
            ) as stream:
                message = stream.get_final_message()
            use = message.usage
            tokens = {"input": use.input_tokens, "output": use.output_tokens,
                      "cache_write": use.cache_creation_input_tokens or 0,
                      "cache_read": use.cache_read_input_tokens or 0}
            cost = (tokens["input"] * price_in + tokens["cache_write"] * price_write
                    + tokens["cache_read"] * price_read + tokens["output"] * price_out)
        finally:
            self.budget.settle(held, cost)
        return Reply(message.to_dict()["content"], message.stop_reason, cost, tokens)
