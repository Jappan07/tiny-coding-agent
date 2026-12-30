"""Stand-ins for the model. They cost nothing and need no account."""

import copy

from .model import Reply


def say(text, stop_reason="end_turn"):
    return Reply([{"type": "text", "text": text}], stop_reason)


def call(*calls, stop_reason="tool_use"):
    """call(("id", "tool_name", {...}), ...)"""
    return Reply([{"type": "tool_use", "id": i, "name": n, "input": given}
                  for i, n, given in calls], stop_reason)


class Scripted:
    """Gives prepared replies in order and records what it was asked."""

    def __init__(self, replies):
        self.replies, self.asked = list(replies), []

    def ask(self, system, messages, tools):
        self.asked.append(copy.deepcopy(messages))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def perfect(task):
    """Knows the answer. Should score 100%, or the loop or grading is broken."""
    wrong = [name for name in task.clean if task.clean[name] != task.broken[name]]
    edits = [(f"edit{i}", "edit_file", {"path": name, "old_text": task.broken[name],
                                        "new_text": task.clean[name]})
             for i, name in enumerate(wrong)]
    return Scripted([call(*[(f"read{i}", "read_file", {"path": n}) for i, n in enumerate(wrong)]),
                     call(*edits), call(("test", "run_tests", {})), say("Fixed.")])


def idle(task):
    """Gives up at once. Should score 0%."""
    return Scripted([say("I could not find it.")])
