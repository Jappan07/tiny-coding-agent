"""Runs inside the container: does one file operation, given as JSON on stdin.

Sent to the container as text by tools.py, so it can only use the standard library.
"""

import json
import os
import re
import sys

ROOT = "/work"
MAX_LINES, MAX_MATCHES, MAX_WIDTH = 300, 50, 300


class Problem(Exception):
    """Something the model did wrong and can fix. The text is shown to it."""


def locate(path):
    full = os.path.realpath(os.path.join(ROOT, path))
    if full != ROOT and not full.startswith(ROOT + "/"):
        raise Problem(f"{path} is outside the repo")
    return full


def load(path):
    full = locate(path)
    if not os.path.isfile(full):
        raise Problem(f"no such file: {path}")
    with open(full, encoding="utf-8", errors="replace", newline="") as f:
        return f.read()


def files(path="."):
    top = locate(path)
    if os.path.isfile(top):
        return [os.path.relpath(top, ROOT)]
    found = []
    for folder, folders, names in os.walk(top):
        folders[:] = [f for f in folders if not f.startswith(".") and f != "__pycache__"]
        found += [os.path.relpath(os.path.join(folder, n), ROOT) for n in names]
    if not found:
        raise Problem(f"no files under {path}")
    return sorted(found)


def read_file(path, start_line=1):
    lines = load(path).splitlines()
    if not lines:
        return "(empty file)"
    if not 1 <= start_line <= len(lines):
        raise Problem(f"start_line must be from 1 to {len(lines)}")
    shown = lines[start_line - 1:start_line - 1 + MAX_LINES]
    text = "\n".join(f"{n}\t{line}" for n, line in enumerate(shown, start_line))
    last = start_line + len(shown) - 1
    if last < len(lines):
        text += f"\n(stopped at line {last} of {len(lines)}; use start_line to read on)"
    return text


def search(pattern, path="."):
    try:
        regex = re.compile(pattern)
    except re.error as e:
        raise Problem(f"bad regular expression: {e}")
    hits = []
    for name in files(path):
        for n, line in enumerate(load(name).splitlines(), 1):
            if regex.search(line):
                if len(hits) == MAX_MATCHES:
                    hits.append(f"(more than {MAX_MATCHES} matches; narrow the search)")
                    return "\n".join(hits)
                hits.append(f"{name}:{n}: {line[:MAX_WIDTH]}")
    return "\n".join(hits) or "no matches"


def edit_file(path, old_text, new_text):
    full = locate(path)
    if old_text == "":
        if os.path.exists(full):
            raise Problem(f"{path} exists; old_text may only be empty for a new file")
        os.makedirs(os.path.dirname(full), exist_ok=True)
        text = new_text
    else:
        before = load(path)
        count = before.count(old_text)
        if count != 1:
            raise Problem(f"old_text was found {count} times in {path}; it must match exactly once")
        text = before.replace(old_text, new_text)
    with open(full, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return f"saved {path}"


def snapshot(path):
    """Every regular .py file under a folder, for grading."""
    return {name: load(name) for name in files(path)
            if name.endswith(".py") and not os.path.islink(os.path.join(ROOT, name))}


ACTIONS = {f.__name__: f for f in (files, read_file, search, edit_file, snapshot)}

if __name__ == "__main__":
    request = json.load(sys.stdin)
    try:
        answer = {"ok": ACTIONS[request["action"]](**request["input"])}
    except (Problem, OSError) as e:
        answer = {"problem": str(e)}
    print(json.dumps(answer))
