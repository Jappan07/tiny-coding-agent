"""Run the agent on the tasks and count what it fixes.

    python -m tiny_agent.score --check             test the tasks, no agent
    python -m tiny_agent.score --fake perfect      test the loop for free
    python -m tiny_agent.score --budget 2.00       the real thing, spends money
"""

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from . import fake
from .loop import run_agent
from .model import DEFAULT_MODEL, PRICES, Budget, Claude
from .sandbox import Sandbox, build_image
from .tasks import HIDDEN, grade, load_tasks, run_graded
from .tools import Tools


def check(task):
    """A task is fair if only the hidden test can tell the bug is there."""
    problems = []
    if not run_graded(task.broken)[0]:
        problems.append("the visible tests already fail")
    if run_graded({**task.broken, HIDDEN: task.hidden_test})[0]:
        problems.append("the hidden test misses the bug")
    passed, output = run_graded({**task.clean, HIDDEN: task.hidden_test})
    if not passed:
        problems.append(f"the correct code fails:\n{output}")
    return problems


def attempt(task, make_model, max_turns, folder):
    start = time.time()
    row = {"task": task.id, "solved": False, "status": "error", "turns": 0, "cost": 0.0}
    messages, output, made = [], "", {}
    try:
        with Sandbox(task.broken) as box:
            result = run_agent(task.prompt, make_model(task), Tools(box), max_turns)
            row.update(status=result.status, turns=result.turns, cost=round(result.cost, 4))
            messages = result.messages
            # Graded even if it ran out of turns: the fix may already be there.
            row["solved"], output, made = grade(task, box)
    except Exception as e:  # one broken run must not lose the others
        row["error"] = f"{type(e).__name__}: {e}"
    row["seconds"] = round(time.time() - start, 1)
    changed = {k: v for k, v in made.items() if v != task.broken.get(k)}
    (folder / f"{task.id}.json").write_text(json.dumps(
        {**row, "changed_files": changed, "grading": output, "messages": messages}, indent=2))
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    kind = ap.add_mutually_exclusive_group(required=True)
    kind.add_argument("--check", action="store_true")
    kind.add_argument("--fake", choices=["perfect", "idle"])
    kind.add_argument("--budget", type=float, metavar="DOLLARS", help="most to spend in total")
    ap.add_argument("--tasks", nargs="+", metavar="ID")
    ap.add_argument("--model", default=DEFAULT_MODEL, choices=sorted(PRICES))
    ap.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--max-turns", type=int, default=30)
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args()
    if args.budget is not None and not args.budget > 0:
        ap.error("--budget must be more than 0")
    try:
        tasks = load_tasks(args.tasks)
    except ValueError as e:
        ap.error(str(e))
    build_image()

    with ThreadPoolExecutor(args.workers) as pool:
        if args.check:
            bad = 0
            for task, problems in zip(tasks, pool.map(check, tasks)):
                bad += bool(problems)
                print(f"{'BAD' if problems else 'ok ':4} {task.id}", *problems, sep="\n     "
                      if problems else " ")
            raise SystemExit(bad > 0)

        if args.fake:
            make_model = getattr(fake, args.fake)
        else:
            claude = Claude(Budget(args.budget), args.model, args.effort)
            make_model = lambda task: claude  # noqa: E731  (one budget for all tasks)
        folder = Path("runs") / datetime.now().strftime("%Y-%m-%d-%H%M%S")
        folder.mkdir(parents=True)
        rows = []
        for row in pool.map(lambda t: attempt(t, make_model, args.max_turns, folder), tasks):
            rows.append(row)
            print(f"{'solved' if row['solved'] else 'FAILED':7} {row['task']:28} "
                  f"{row['turns']:3} turns  ${row['cost']:.3f}  {row['seconds']:5.1f}s  "
                  f"{row.get('error') or row['status']}", flush=True)

    summary = {"model": f"fake {args.fake}" if args.fake else args.model,
               "effort": None if args.fake else args.effort, "max_turns": args.max_turns,
               "solved": sum(r["solved"] for r in rows), "tasks": len(rows),
               "cost": round(sum(r["cost"] for r in rows), 4), "results": rows}
    (folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"\n{summary['solved']}/{summary['tasks']} solved, ${summary['cost']:.2f}. "
          f"Full transcripts: {folder}")


if __name__ == "__main__":
    main()
