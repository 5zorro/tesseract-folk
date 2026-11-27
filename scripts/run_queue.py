"""Run a queue of research commands one after another, unattended (5zorro,
2026-11-26: "should we queue up like 5 different runs and have them all write
to a results file then run them all and come back in 7 hrs").

The queue is a JSON file: {"runs": [{"name": ..., "args": [script, arg, ...],
"report": [script, arg, ...]}, ...]}. Each run's `args` are passed to this
project's Python (the same interpreter running this script), its output goes to
`<out>/<name>.log`, and `<out>/status.json` records each run's start, end,
minutes, exit code and process ids after every step. After the last run, each
run's `report` command (a --report-only call) is collected into
`<out>/summary.txt`.

    python scripts/run_queue.py runs/queue-x/queue.json            # a new queue
    python scripts/run_queue.py runs/queue-x/queue.json --resume   # pick up after a kill
    python scripts/run_queue.py runs/queue-x/queue.json --fresh    # start over
    python scripts/run_queue.py runs/queue-x/queue.json --summary-only

Resuming (5zorro, 2026-11-27: "be able to resume if you pass a flag e.g. resume,
so it picks up from where the partial left off (if that partial is not
contaminated)"): with `--resume`, a run that finished with exit 0 and the same
args is skipped; any other run is rerun, and if its script takes `--resume`
(it says so in its --help) that flag is passed on, so the script picks up its own
clean partial log (scripts/task_log.py checks settings and code). A finished run
whose args changed in the queue is rerun from scratch. Without a flag, a queue
that already has a status file is refused rather than overwritten; `--fresh` moves
the old status file aside and runs everything again (scripts that keep partial
logs move theirs aside too when not given `--resume`).

Launch it from the session as a background shell (5zorro, 2026-11-27: "always
launch this through the gui so that you get the update and resume when it
finishes"): the Code tab shows it and notices when it ends. Chain two queues
in one background command (`a && b`). A background shell dies with the session;
`--resume` picks it up again.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = re.compile(r"^[A-Za-z0-9._-]+$")          # a run's name becomes a file name


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def load(path: Path) -> list[dict]:
    runs = json.loads(path.read_text(encoding="utf-8"))["runs"]
    names = []
    for i, r in enumerate(runs):
        if not isinstance(r.get("name"), str) or not NAME.match(r["name"]):
            raise SystemExit(f"queue: run {i}: name must be letters, digits, '.', '_' or '-'")
        for field in ("args", "report"):
            v = r.get(field, [])
            if not (isinstance(v, list) and all(isinstance(x, str) for x in v)) or (field == "args" and not v):
                raise SystemExit(f"queue: run {r['name']}: {field} must be a list of strings")
        names.append(r["name"])
    if len(set(names)) != len(names):
        raise SystemExit("queue: run names must be unique")
    return runs


def save(status_path: Path, status: dict) -> None:
    tmp = status_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(status, indent=1), encoding="utf-8")
    for attempt in range(10):                    # Windows refuses the replace while a reader has it open
        try:
            tmp.replace(status_path)
            return
        except PermissionError:
            time.sleep(0.2 * (attempt + 1))
    tmp.replace(status_path)


def takes_resume(script: str) -> bool:
    """Does this script accept --resume? (asks its --help, so nothing is guessed)."""
    res = subprocess.run([sys.executable, script, "--help"], cwd=ROOT, capture_output=True, text=True,
                         encoding="utf-8", errors="replace")
    return res.returncode == 0 and "--resume" in res.stdout


def run_all(runs: list[dict], out: Path, resume: bool) -> dict:
    status_path = out / "status.json"
    status = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else {}
    for r in runs:
        old = status.get(r["name"], {})
        if old.get("exit") == 0 and old.get("args") == r["args"]:
            print(f"{r['name']}: done before, skipped", flush=True)
            continue
        args = list(r["args"])
        picked_up = resume and bool(old) and old.get("args") == r["args"] and takes_resume(args[0])
        if picked_up:
            args.append("--resume")
        start = time.time()
        status[r["name"]] = {"started": now(), "args": r["args"], "resumed": picked_up, "state": "running",
                             "runner_pid": os.getpid()}
        save(status_path, status)
        print(f"{r['name']}: started{' (resuming its partial log)' if picked_up else ''}", flush=True)
        with (out / f"{r['name']}.log").open("a" if picked_up else "w", encoding="utf-8") as log:
            child = subprocess.Popen([sys.executable, *args], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
            status[r["name"]]["pid"] = child.pid
            save(status_path, status)
            code = child.wait()
        status[r["name"]].update(ended=now(), minutes=round((time.time() - start) / 60, 1), exit=code,
                                 state="done" if code == 0 else "failed")
        save(status_path, status)
        print(f"{r['name']}: {status[r['name']]['state']} (exit {code}, {status[r['name']]['minutes']} min)",
              flush=True)
    return status


def summarize(runs: list[dict], out: Path, status: dict) -> None:
    parts = [f"Queue summary, written {now()}\n"]
    for r in runs:
        s = status.get(r["name"], {})
        parts.append(f"\n##### {r['name']}: {s.get('state', 'not run')}, exit {s.get('exit')}, "
                     f"{s.get('minutes')} min\n")
        if r.get("report") and s.get("state") in ("done", "failed"):
            # A failed ladder still saves the rows of the tasks that finished, so its
            # report is shown too (2026-11-27: both stink ladders' tables were missing).
            res = subprocess.run([sys.executable, *r["report"]], cwd=ROOT, capture_output=True, text=True,
                                 encoding="utf-8", errors="replace")
            parts.append(res.stdout + res.stderr)
    (out / "summary.txt").write_text("".join(parts), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("queue")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--resume", action="store_true", help="skip finished runs, resume interrupted ones")
    mode.add_argument("--fresh", action="store_true", help="move the old status aside and run everything")
    mode.add_argument("--summary-only", action="store_true")
    a = ap.parse_args()
    path = Path(a.queue)
    runs, out = load(path), path.parent
    out.mkdir(parents=True, exist_ok=True)
    status_path = out / "status.json"
    if a.summary_only:
        status = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else {}
    else:
        if status_path.exists() and not a.resume:
            if not a.fresh:
                raise SystemExit(f"{status_path} exists: pass --resume to pick it up or --fresh to start over")
            status_path.replace(status_path.with_name(f"status.stale-{time.strftime('%Y%m%d-%H%M%S')}.json"))
        status = run_all(runs, out, resume=a.resume)
    summarize(runs, out, status)
    if not a.summary_only and any(status.get(r["name"], {}).get("exit") != 0 for r in runs):
        raise SystemExit(1)      # a failed run shows in the end-of-run notice, not only in status.json


if __name__ == "__main__":
    main()
