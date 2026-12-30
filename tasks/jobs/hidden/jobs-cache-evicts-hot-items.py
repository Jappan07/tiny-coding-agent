from jobs.cache import Cache


def make(size):
    now = [0]
    return Cache(size, 10, lambda: now[0]), now


def test_reading_keeps_an_item():
    cache, _ = make(2)
    cache.put("hot", 1)
    cache.put("cold", 2)
    cache.get("hot")
    cache.put("new", 3)
    assert [cache.get(k) for k in ("hot", "cold", "new")] == [1, None, 3]


def test_expired_items_go_first():
    cache, now = make(2)
    cache.put("old", 1)
    now[0] = 5
    cache.put("live", 2)
    now[0] = 9
    cache.get("old")  # most recently used, but about to expire
    now[0] = 11
    cache.put("new", 3)
    assert [cache.get(k) for k in ("old", "live", "new")] == [None, 2, 3]


def test_reading_does_not_extend_life_and_size_holds():
    cache, now = make(2)
    cache.put("a", 1)
    now[0] = 9
    cache.get("a")
    now[0] = 10
    assert cache.get("a") is None
    for i in range(5):
        cache.put(i, i)
    assert [cache.get(i) for i in range(5)] == [None, None, None, 3, 4]
