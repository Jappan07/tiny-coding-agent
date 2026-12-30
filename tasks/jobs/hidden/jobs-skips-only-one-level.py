import pytest

from jobs.retry import GaveUp, attempt
from jobs.runner import Runner


def fail():
    raise RuntimeError("no")


def test_skips_all_the_way_down():
    ran = []
    runner = Runner(sleep=lambda s: None)
    runner.add("a", fail)
    runner.add("b", lambda: ran.append("b"), needs=["a"])
    runner.add("c", lambda: ran.append("c"), needs=["b"])
    runner.add("d", lambda: ran.append("d"), needs=["c"])
    runner.add("e", lambda: ran.append("e"))
    assert runner.run() == {"a": "failed", "b": "skipped", "c": "skipped", "d": "skipped", "e": "ok"}
    assert ran == ["e"]


@pytest.mark.parametrize("retries", [0, 1, 2, 4])
def test_number_of_tries(retries):
    tries, waits = [], []

    def action():
        tries.append(1)
        fail()

    with pytest.raises(GaveUp):
        attempt(action, retries, waits.append)
    assert len(tries) == retries + 1
    assert waits == [1, 2, 4, 8][:retries]


def test_succeeds_on_the_last_try():
    tries = []

    def action():
        tries.append(1)
        return "ok" if len(tries) == 3 else fail()

    assert attempt(action, 2, lambda s: None) == "ok"
