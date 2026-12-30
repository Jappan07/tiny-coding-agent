class GaveUp(Exception):
    pass


def delays(retries, first=1, limit=60):
    """Seconds to wait before each retry: 1, 2, 4, ... but never over the limit."""
    return [min(first * 2 ** n, limit) for n in range(retries)]


def attempt(action, retries, sleep, first=1, limit=60):
    """Run action once, then up to `retries` more times."""
    waits = delays(retries, first, limit)
    for n in range(retries + 1):
        try:
            return action()
        except Exception as e:
            if n == retries:
                raise GaveUp(str(e)) from e
            sleep(waits[n])
