from .graph import order
from .retry import GaveUp, attempt


class Runner:
    def __init__(self, sleep, retries=2):
        self.sleep, self.retries = sleep, retries
        self.actions, self.needs = {}, {}

    def add(self, name, action, needs=()):
        if name in self.actions:
            raise ValueError(f"{name} already exists")
        self.actions[name], self.needs[name] = action, list(needs)

    def run(self):
        """Run everything. Returns {name: "ok", "failed" or "skipped"}.

        A job is skipped when something it needs did not end "ok".
        """
        state = {}
        for name in order(self.needs):
            if name not in self.actions:
                state[name] = "failed"
            elif any(state[other] != "ok" for other in self.needs[name]):
                state[name] = "skipped"
            else:
                try:
                    attempt(self.actions[name], self.retries, self.sleep)
                    state[name] = "ok"
                except GaveUp:
                    state[name] = "failed"
        return state
