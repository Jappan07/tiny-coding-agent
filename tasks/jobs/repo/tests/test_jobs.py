import pytest

from jobs.cache import Cache
from jobs.graph import CycleError, order
from jobs.retry import delays
from jobs.runner import Runner


def fail():
    raise RuntimeError("no")


def test_order():
    assert order({"c": ["b"], "b": ["a"]}) == ["a", "b", "c"]
    with pytest.raises(CycleError):
        order({"a": ["b"], "b": ["a"]})


def test_cache():
    now = [0]
    cache = Cache(2, 10, lambda: now[0])
    cache.put("a", 1)
    assert cache.get("a") == 1
    now[0] = 10
    assert cache.get("a") is None


def test_delays():
    assert delays(4) == [1, 2, 4, 8]
    assert delays(3, first=30) == [30, 60, 60]


def test_runner():
    runner = Runner(sleep=lambda s: None)
    runner.add("load", lambda: 1)
    runner.add("save", lambda: 1, needs=["load"])
    assert runner.run() == {"load": "ok", "save": "ok"}


def test_failed_need_skips_job():
    runner = Runner(sleep=lambda s: None)
    runner.add("load", fail)
    runner.add("save", lambda: 1, needs=["load"])
    assert runner.run() == {"load": "failed", "save": "skipped"}
