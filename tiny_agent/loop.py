"""The agent loop: ask the model, run the tools it asks for, send back the
results, and repeat until it stops asking.
"""

from dataclasses import dataclass, field

from .model import BudgetExceeded

SYSTEM = """\
You fix bugs in a small Python repo. You get a bug report and tools to read, search, edit and \
run tests. Find the cause, fix it in the code, and keep the change small. The existing tests do \
not cover the bug, so think of the cases the report implies and check them too. Finish with one \
or two sentences on what was wrong and what you changed."""


@dataclass
class Result:
    status: str  # "done", "max_turns", "budget", or the stop_reason that ended the run
    text: str = ""  # the model's last words
    turns: int = 0  # how many times the model was called
    cost: float = 0.0  # dollars, added up over all replies
    messages: list = field(default_factory=list)


def run_agent(task, model, tools, max_turns=30):
    # The API keeps no memory between calls, so the whole conversation is sent
    # every time. It is only ever added to: changing an earlier message would
    # throw away the prompt cache and make every later call cost more.
    messages = [{"role": "user", "content": task}]
    result = Result("max_turns", messages=messages)

    while result.turns < max_turns:
        try:
            reply = model.ask(SYSTEM, messages, tools.schemas)
        except BudgetExceeded:
            result.status = "budget"
            return result
        result.turns += 1
        result.cost += reply.cost
        result.text = "".join(b["text"] for b in reply.content if b["type"] == "text")
        # Unchanged, because the API checks that thinking blocks were not edited.
        messages.append({"role": "assistant", "content": reply.content})

        if reply.stop_reason == "end_turn":
            result.status = "done"
            return result
        if reply.stop_reason != "tool_use":
            # Cut off ("max_tokens") or declined ("refusal"). Any tool calls in
            # the reply may be incomplete, so none of them are run.
            result.status = reply.stop_reason
            return result
        messages.append({"role": "user", "content": answer(reply.content, tools)})

    return result


def answer(content, tools):
    """Run each tool call in order. The results must all go in one message."""
    results = []
    for block in content:
        if block["type"] == "tool_use":
            done = tools.run(block["name"], block["input"])
            results.append({"type": "tool_result", "tool_use_id": block["id"],
                            "content": done.text, "is_error": done.is_error})
    return results
