"""The four tools the model can call, and the code that runs them."""

import json
from dataclasses import dataclass
from pathlib import Path

INSIDE = (Path(__file__).parent / "inside.py").read_text()
MAX_OUTPUT = 8_000  # characters of test output shown to the model


def _tool(name, description, required, optional=None):
    return {"name": name, "description": description, "input_schema": {
        "type": "object", "properties": {**required, **(optional or {})},
        "required": list(required), "additionalProperties": False}}


def _text(description):
    return {"type": "string", "description": description}


SCHEMAS = [
    _tool("read_file", "Read a file from the repo, with line numbers. Long files are cut; "
          "use start_line to continue.",
          {"path": _text("Path from the repo root, such as shop/cart.py")},
          {"start_line": {"type": "integer", "description": "First line to show. Default 1."}}),
    _tool("search", "Find lines that match a Python regular expression. Returns path:line: text.",
          {"pattern": _text("Python regular expression")},
          {"path": _text("File or folder to search. Default: the whole repo.")}),
    _tool("edit_file", "Replace old_text with new_text in a file. old_text must appear exactly "
          "once, so include enough lines around it, without line numbers. To create a file, "
          "pass an empty old_text.",
          {"path": _text("Path from the repo root"), "old_text": _text("Exact text to replace"),
           "new_text": _text("Text to put in its place")}),
    _tool("run_tests", "Run the repo's tests with pytest and return the output.", {},
          {"path": _text("One test file or folder. Default: all tests.")}),
]
_TYPES = {"string": str, "integer": int}


@dataclass
class ToolResult:
    text: str
    is_error: bool = False


def _check(schema, given):
    """Models do sometimes send wrong arguments, so never trust them."""
    if not isinstance(given, dict):
        return "input must be an object"
    known = schema["input_schema"]["properties"]
    for name in schema["input_schema"]["required"]:
        if name not in given:
            return f"missing argument: {name}"
    for name, value in given.items():
        if name not in known:
            return f"unknown argument: {name}"
        if type(value) is not _TYPES[known[name]["type"]]:
            return f"{name} must be of type {known[name]['type']}"


def shorten(text, limit=MAX_OUTPUT):
    """Keep both ends: pytest puts the first failure early and the summary last."""
    if len(text) <= limit:
        return text
    half = limit // 2
    return f"{text[:half]}\n... {len(text) - 2 * half} characters cut ...\n{text[-half:]}"


class Tools:
    schemas = SCHEMAS

    def __init__(self, sandbox):
        self.sandbox = sandbox

    def inside(self, action, **given):
        """Run one action from inside.py. Returns (answer, problem)."""
        request = json.dumps({"action": action, "input": given}).encode()
        code, output = self.sandbox.run(["python", "-I", "-c", INSIDE], stdin=request, timeout=10)
        if code == 124:
            return None, "timed out after 10 seconds"
        try:
            answer = json.loads(output)
        except ValueError:
            return None, shorten(output)
        return answer.get("ok"), answer.get("problem")

    def run(self, name, given):
        """Run a tool the model asked for. Mistakes come back as text, never as exceptions."""
        schema = next((s for s in SCHEMAS if s["name"] == name), None)
        problem = _check(schema, given) if schema else f"there is no tool called {name}"
        if problem:
            return ToolResult(problem, is_error=True)
        if name == "run_tests":
            return self._run_tests(given.get("path", "."))
        answer, problem = self.inside(name, **given)
        return ToolResult(problem, is_error=True) if problem else ToolResult(answer)

    def _run_tests(self, path):
        command = ["python", "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"]
        code, output = self.sandbox.run([*command, "--", path], timeout=60)
        if code == 124:
            output += "\nstopped: over 60 seconds or out of memory"
        # Failing tests are a normal answer (code 1), not a broken tool.
        return ToolResult(shorten(output.strip()), is_error=code not in (0, 1))
