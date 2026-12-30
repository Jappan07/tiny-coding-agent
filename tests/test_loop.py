"""What the loop must do, one rule at a time. Free to run: no model, no Docker."""

import pytest

from tiny_agent.fake import Scripted, call, say
from tiny_agent.loop import run_agent
from tiny_agent.model import BudgetExceeded, Reply
from tiny_agent.tools import SCHEMAS, ToolResult


class FakeTools:
    schemas = SCHEMAS

    def __init__(self):
        self.ran = []

    def run(self, name, given):
        self.ran.append((name, given))
        if name == "broken":
            return ToolResult("no such file", is_error=True)
        return ToolResult(f"result of {name}")


def go(*replies, max_turns=30):
    model, tools = Scripted(replies), FakeTools()
    return run_agent("fix the bug", model, tools, max_turns), model, tools


def results_in(message):
    assert message["role"] == "user"
    return [b for b in message["content"] if b["type"] == "tool_result"]


def test_1_stops_when_the_model_is_done():
    result, model, tools = go(say("All good."))
    first = model.asked[0]
    assert len(first) == 1 and first[0]["role"] == "user" and "fix the bug" in str(first[0])
    assert (result.status, result.text, result.turns) == ("done", "All good.", 1)
    assert tools.ran == []


def test_2_keeps_the_reply_unchanged():
    content = [{"type": "thinking", "thinking": "", "signature": "abc"},
               {"type": "text", "text": "Looking."},
               {"type": "tool_use", "id": "t1", "name": "search", "input": {"pattern": "x"}}]
    _, model, _ = go(Reply(content, "tool_use"), say("ok"))
    assert model.asked[1][1] == {"role": "assistant", "content": content}


def test_3_runs_the_tool_and_answers_with_its_id():
    _, model, tools = go(call(("t1", "read_file", {"path": "a.py"})),
                         call(("t2", "broken", {})), say("ok"))
    assert tools.ran == [("read_file", {"path": "a.py"}), ("broken", {})]
    [good] = results_in(model.asked[1][-1])
    assert good["tool_use_id"] == "t1" and "result of read_file" in str(good["content"])
    assert not good.get("is_error")
    [bad] = results_in(model.asked[2][-1])
    assert bad["tool_use_id"] == "t2" and bad["is_error"] is True
    assert "no such file" in str(bad["content"])


def test_4_several_tools_are_answered_in_one_message():
    _, model, _ = go(call(("t1", "search", {}), ("t2", "broken", {}), ("t3", "run_tests", {})),
                     say("ok"))
    assert len(model.asked[1]) == 3
    assert [r["tool_use_id"] for r in results_in(model.asked[1][-1])] == ["t1", "t2", "t3"]


def test_5_history_only_grows():
    _, model, _ = go(*[call((f"t{i}", "search", {})) for i in range(4)], say("ok"))
    for before, after in zip(model.asked, model.asked[1:]):
        assert after[:len(before)] == before and len(after) == len(before) + 2


def test_6_stops_after_max_turns():
    result, model, _ = go(*[call((f"t{i}", "search", {})) for i in range(9)], max_turns=3)
    assert (result.status, result.turns, len(model.asked)) == ("max_turns", 3, 3)


def test_7_running_out_of_money_is_a_normal_ending():
    result, _, _ = go(call(("t1", "search", {})), BudgetExceeded("spent"))
    assert (result.status, result.turns) == ("budget", 1)
    assert len(result.messages) == 3


@pytest.mark.parametrize("reason", ["max_tokens", "refusal"])
def test_8_a_reply_that_was_cut_off_runs_no_tools(reason):
    result, _, tools = go(call(("t1", "edit_file", {"path": "a"}), stop_reason=reason))
    assert (result.status, tools.ran) == (reason, [])


def test_cost_adds_up():
    first, last = call(("t1", "search", {})), say("ok")
    first.cost, last.cost = 0.25, 0.5
    assert go(first, last)[0].cost == 0.75
