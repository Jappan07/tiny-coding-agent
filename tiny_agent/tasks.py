"""Loads the bugs in tasks/ and grades a fix.

Each project holds correct code. A task swaps a few lines of it for wrong ones,
so the correct code doubles as the answer key.
"""

import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from .sandbox import Sandbox
from .tools import Tools

TASKS = Path(__file__).resolve().parent.parent / "tasks"
HIDDEN = "tests/test_hidden.py"


@dataclass(frozen=True)
class Task:
    id: str
    package: str
    report: str
    clean: dict  # path: text, with the correct code
    broken: dict  # what the agent gets
    hidden_test: str  # never enters the agent's sandbox

    @property
    def prompt(self):
        listing = "\n".join(sorted(self.broken))
        return f"{self.report}\n\nFiles in the repo:\n{listing}"


def load_tasks(ids=None):
    tasks = []
    for file in sorted(TASKS.glob("*/tasks.json")):
        repo = file.parent / "repo"
        clean = {p.relative_to(repo).as_posix(): p.read_text() for p in sorted(repo.rglob("*.py"))}
        for item in json.loads(file.read_text()):
            broken = dict(clean)
            for change in item["bug"]:
                name, good = change["file"], change["good"]
                if broken[name].count(good) != 1:
                    raise ValueError(f"{item['id']}: a 'good' text must be in {name} exactly once")
                broken[name] = broken[name].replace(good, change["bad"])
            hidden = (file.parent / "hidden" / f"{item['id']}.py").read_text()
            tasks.append(Task(item["id"], file.parent.name, item["report"], clean, broken, hidden))
    unknown = set(ids or ()) - {t.id for t in tasks}
    if unknown:
        raise ValueError(f"no such task: {', '.join(sorted(unknown))}")
    return [t for t in tasks if not ids or t.id in ids]


def run_graded(files):
    """Run all tests in a fresh sandbox. Returns (passed, output)."""
    with Sandbox(files) as box:
        code, output = box.run(["python", "-m", "pytest", "-q", "--no-header",
                                "-p", "no:cacheprovider", "--junitxml=/tmp/report.xml"], timeout=60)
        _, report = box.run(["cat", "/tmp/report.xml"])
    try:
        counts = ET.fromstring(report).find("testsuite").attrib
    except (ET.ParseError, AttributeError):
        return False, output  # pytest never finished, whatever the exit code says
    clean = all(int(counts[k]) == 0 for k in ("errors", "failures", "skipped"))
    return code == 0 and clean and int(counts["tests"]) > 0, output


def grade(task, sandbox):
    """Grade what the agent left behind. Returns (solved, output, its files).

    Only the package's own .py files are taken. Tests come from the original
    repo, so editing or deleting a test gains nothing.
    """
    made, problem = Tools(sandbox).inside("snapshot", path=task.package)
    if problem:
        return False, problem, {}
    kept = {k: v for k, v in task.broken.items() if not k.startswith(task.package + "/")}
    solved, output = run_graded({**kept, **made, HIDDEN: task.hidden_test})
    return solved, output, made
