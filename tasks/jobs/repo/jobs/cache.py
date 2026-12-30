from collections import OrderedDict


class Cache:
    """Keeps the most recently used results, each for a limited time."""

    def __init__(self, size, seconds, clock):
        self.size, self.seconds, self.clock = size, seconds, clock
        self.items = OrderedDict()  # key: (value, expires at), least recently used first

    def get(self, key, default=None):
        if key not in self.items:
            return default
        value, expires = self.items[key]
        if self.clock() >= expires:
            del self.items[key]
            return default
        self.items.move_to_end(key)
        return value

    def put(self, key, value):
        now = self.clock()
        self.items.pop(key, None)
        if len(self.items) >= self.size:
            for old in [k for k, (_, expires) in self.items.items() if now >= expires]:
                del self.items[old]
        while len(self.items) >= self.size:
            self.items.popitem(last=False)
        self.items[key] = (value, now + self.seconds)
