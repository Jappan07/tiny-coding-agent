import random

from shop.money import split


def test_parts_add_up():
    rng = random.Random(1)
    for _ in range(300):
        weights = [rng.randint(0, 999) for _ in range(rng.randint(1, 8))]
        total = rng.randint(0, 5000)
        parts = split(total, weights)
        assert len(parts) == len(weights)
        if sum(weights):
            assert sum(parts) == total
            for part, weight in zip(parts, weights):
                assert abs(part - total * weight / sum(weights)) < 1


def test_report():
    assert sorted(split(100, [333, 333, 333])) == [33, 33, 34]
