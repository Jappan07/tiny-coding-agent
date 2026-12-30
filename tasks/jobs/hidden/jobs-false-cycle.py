import pytest

from jobs.graph import CycleError, order


def test_shared_need():
    needs = {"report": ["sales", "returns"], "sales": ["login"], "returns": ["login"]}
    out = order(needs)
    assert sorted(out) == ["login", "report", "returns", "sales"]
    for job, others in needs.items():
        assert all(out.index(o) < out.index(job) for o in others)
    assert order({"b": ["a", "a"]}) == ["a", "b"]


@pytest.mark.parametrize("needs", [
    {"a": ["a"]}, {"a": ["b"], "b": ["c"], "c": ["b"]}, {"x": ["y", "z"], "y": ["z"], "z": ["x"]}])
def test_real_cycles(needs):
    with pytest.raises(CycleError):
        order(needs)
