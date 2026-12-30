# tiny-coding-agent

A small coding agent that fixes bugs in Python repos, the Docker sandbox it works in, and a score that shows whether it works.

**Status: complete, but not scored yet.** Everything is tested with a fake model. It has not been run with a real one, so there is no score to show.

## How it works

1. The agent gets a bug report and a repo, inside a container with no network.
2. It can call four tools: `read_file`, `search`, `edit_file` and `run_tests`.
3. When it stops, its code is copied to a fresh container and graded with a hidden test it never saw.

| File | What it does |
|---|---|
| [`loop.py`](tiny_agent/loop.py) | The agent loop: ask the model, run its tools, send back the results, repeat |
| [`tools.py`](tiny_agent/tools.py), [`inside.py`](tiny_agent/inside.py) | The four tools |
| [`sandbox.py`](tiny_agent/sandbox.py) | The container: no network, no credentials, limits on memory, processes and time |
| [`model.py`](tiny_agent/model.py) | Calls Claude, counts the cost and enforces a spending cap |
| [`tasks.py`](tiny_agent/tasks.py), [`score.py`](tiny_agent/score.py) | Loads the bugs, grades the fixes and reports the score |

## Run it

Needs Python 3.11+ and Docker.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pytest                                        # 35 tests, needs Docker
python -m tiny_agent.score --check            # are the tasks fair?
python -m tiny_agent.score --fake perfect     # whole run with a fake model, free
```

With the real model, which costs money:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
python -m tiny_agent.score --budget 2.00      # never starts a call that could pass the cap
```

Every run saves the full conversations in `runs/`.

## Choices in the loop

- **The history is only ever added to.** Changing an earlier message would lose the prompt cache and make every later call cost more.
- **Mistakes go back to the model as text.** A wrong path or a failed edit is something it can fix, so it does not end the run.
- **A reply that was cut off runs no tools.** Half an edit is worse than none.
- **Running out of turns or money is a normal ending.** The work so far is still graded.

## The tasks

Ten bugs in three small codebases: a shop, a query language and a job runner. Each comes with a report written the way a user would write it. `--check` proves three things about each one:

- the visible tests pass with the bug in place, so they give nothing away
- the hidden test fails with the bug
- the hidden test passes on the correct code

Edited tests are ignored when grading, and code that makes pytest exit early counts as a failure.

## Limits

- Ten small bugs are enough to test the machinery, not to compare agents. A strong model may solve all of them; harder ones are needed before the score means much.
- Python only.
