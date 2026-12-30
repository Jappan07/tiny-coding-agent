"""Tests for everything around the loop. The sandbox ones need Docker."""

import threading
import time
from types import SimpleNamespace

import pytest

from tiny_agent.model import Budget, BudgetExceeded, Claude
from tiny_agent.sandbox import Sandbox, build_image
from tiny_agent.tasks import grade, load_tasks
from tiny_agent.tools import Tools, shorten

FILES = {"app/__init__.py": "", "app/calc.py": "def add(a, b):\n    return a - b\n",
         "app/twice.py": "x = 1\nx = 1\n",
         "tests/test_calc.py": "from app.calc import add\n\ndef test_add():\n    assert add(2, 2) == 4\n"}


@pytest.fixture(scope="module", autouse=True)
def image():
    build_image()


@pytest.fixture(scope="module")
def shared():
    with Sandbox(FILES) as box:
        yield Tools(box)


@pytest.fixture
def tools():
    with Sandbox(FILES) as box:
        yield Tools(box)


def test_read_and_search(shared):
    assert shared.run("read_file", {"path": "app/calc.py"}).text == "1\tdef add(a, b):\n2\t    return a - b"
    assert shared.run("search", {"pattern": r"def \w+"}).text.splitlines() == [
        "app/calc.py:1: def add(a, b):", "tests/test_calc.py:3: def test_add():"]
    assert shared.run("search", {"pattern": "zzz"}).text == "no matches"


def test_edit_then_tests_pass(tools):
    before = tools.run("run_tests", {})
    assert "1 failed" in before.text and not before.is_error
    assert not tools.run("edit_file", {"path": "app/calc.py", "old_text": "a - b", "new_text": "a + b"}).is_error
    assert "1 passed" in tools.run("run_tests", {"path": "tests/test_calc.py"}).text
    assert not tools.run("edit_file", {"path": "app/new/mod.py", "old_text": "", "new_text": "é = 1\n"}).is_error
    assert "é = 1" in tools.run("read_file", {"path": "app/new/mod.py"}).text


@pytest.mark.parametrize("name, given, says", [
    ("read_file", {"path": "nope.py"}, "no such file"),
    ("read_file", {"path": "../etc/passwd"}, "outside the repo"),
    ("read_file", {"path": "/etc/passwd"}, "outside the repo"),
    ("read_file", {"path": "app/calc.py", "start_line": 99}, "start_line must be"),
    ("read_file", {"path": "app/calc.py", "start_line": True}, "must be of type integer"),
    ("read_file", {}, "missing argument"),
    ("read_file", {"path": "a", "lines": 3}, "unknown argument"),
    ("read_file", "app/calc.py", "must be an object"),
    ("search", {"pattern": "("}, "bad regular expression"),
    ("search", {"pattern": "(a|a)*$", "path": "app/nope"}, "no files under"),
    ("edit_file", {"path": "app/twice.py", "old_text": "x = 1", "new_text": ""}, "found 2 times"),
    ("edit_file", {"path": "app/calc.py", "old_text": "zzz", "new_text": ""}, "found 0 times"),
    ("edit_file", {"path": "app/calc.py", "old_text": "", "new_text": ""}, "only be empty for a new file"),
    ("run_tests", {"path": "tests/nope.py"}, "nope.py"),
    ("delete_everything", {}, "no tool called"),
])
def test_mistakes_come_back_as_text(shared, name, given, says):
    result = shared.run(name, given)
    assert result.is_error and says in result.text


def test_sandbox_is_closed_off(shared):
    probe = ("import socket, os\n"
             "try: socket.create_connection(('1.1.1.1', 53), 2); print('NETWORK')\n"
             "except OSError: pass\n"
             "try: open('/usr/x', 'w'); print('WROTE')\n"
             "except OSError: pass\n"
             "print('uid', os.getuid(), [k for k in os.environ if 'ANTHROPIC' in k or 'TOKEN' in k])")
    assert shared.sandbox.run(["python", "-c", probe])[1].strip() == "uid 1000 []"


def test_endless_command_is_stopped(shared):
    start = time.time()
    code, _ = shared.sandbox.run(["python", "-c", "while True: pass"], timeout=1)
    assert code == 124 and time.time() - start < 10


def test_shorten_keeps_both_ends():
    text = shorten("a" * 9000 + "END")
    assert text.startswith("aaa") and text.endswith("END") and len(text) < 8100


def test_grading_cannot_be_cheated():
    [task] = load_tasks(["shop-saved-cart"])
    with Sandbox(task.broken) as box:
        assert not grade(task, box)[0]
        # Rewriting tests, adding pytest hooks or leaving early must not count as a fix.
        box.write({"tests/test_shop.py": "def test_x(): pass\n", "conftest.py":
                   "def pytest_collection_modifyitems(items): items.clear()\n"})
        assert not grade(task, box)[0]
        box.write({"shop/__init__.py": "import os\nos._exit(0)\n"})
        assert not grade(task, box)[0]
        box.write({"shop/__init__.py": "", "shop/cart.py": task.clean["shop/cart.py"]})
        solved, output, _ = grade(task, box)
        assert solved, output


class FakeClient:
    """Stands in for the Anthropic SDK and records the request."""

    def __init__(self, usage=None, error=None):
        self.usage, self.error, self.sent = usage, error, []
        self.messages = self

    def stream(self, **request):
        self.sent.append(request)
        if self.error:
            raise self.error
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def get_final_message(self):
        return SimpleNamespace(usage=self.usage, stop_reason="end_turn",
                               to_dict=lambda: {"content": [{"type": "text", "text": "hi"}]})


def usage(**given):
    return SimpleNamespace(**{"input_tokens": 0, "output_tokens": 0,
                              "cache_creation_input_tokens": None, "cache_read_input_tokens": None, **given})


def test_cost_is_counted_from_usage():
    budget = Budget(5)
    client = FakeClient(usage(input_tokens=1000, output_tokens=2000,
                              cache_creation_input_tokens=4000, cache_read_input_tokens=100_000))
    reply = Claude(budget, client=client).ask("s", [], [])
    assert reply.cost == pytest.approx(0.004 + 0.04 + 0.02 + 0.02)
    assert budget.spent == pytest.approx(reply.cost) and budget.held == pytest.approx(0)
    assert client.sent[0]["max_tokens"] == Claude.max_tokens


def test_little_money_means_shorter_answers_then_none():
    client = FakeClient(usage())
    Claude(Budget(0.10), client=client).ask("s", [], [])
    assert Claude.min_tokens <= client.sent[0]["max_tokens"] < 5000
    with pytest.raises(BudgetExceeded):
        Claude(Budget(0.02), client=client).ask("s", [], [])
    assert len(client.sent) == 1


def test_failed_call_counts_as_the_most_it_could_cost():
    budget = Budget(5)
    with pytest.raises(ConnectionError):
        Claude(budget, client=FakeClient(error=ConnectionError())).ask("s", [], [])
    assert budget.spent > 0.3 and budget.held == pytest.approx(0)


def test_parallel_calls_cannot_pass_the_cap():
    budget, made = Budget(1.0), []

    def spend():
        for _ in range(20):
            try:
                held = budget.hold(0.04, 0.3)
            except BudgetExceeded:
                return
            made.append(held)
            budget.settle(held, held)

    threads = [threading.Thread(target=spend) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert made and budget.spent <= 1.0 + 1e-9
