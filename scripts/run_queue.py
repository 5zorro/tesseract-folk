"""Run a queue of research commands one after another, unattended (5zorro,
2026-11-26: "should we queue up like 5 different runs and have them all write
to a results file then run them all and come back in 7 hrs").

The queue is a JSON file: {"runs": [{"name": ..., "args": [script, arg, ...],
"report": [script, arg, ...]}, ...]}. Each run's `args` are passed to this
project's Python (the same interpreter running this script), its output goes to
`<out>/<name>.log`, and `<out>/status.json` records each run's start, end,
minutes and exit code after every step. A run already recorded with exit code 0
is skipped, so re-running the queue resumes it. After the last run, each run's
`report` command (a --report-only call) is collected into `<out>/summary.txt`.

    python scripts/run_queue.py runs/queue-density/queue.json
    python scripts/run_queue.py runs/queue-density/queue.json --summary-only

Start it detached so it outlives the session that launched it, e.g. from
PowerShell: Start-Process .venv/Scripts/python.exe -ArgumentList
'scripts/run_queue.py','runs/queue-density/queue.json' -WindowStyle Hidden
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def load(path: Path) -> list[dict]:
    runs = json.loads(path.read_text())["runs"]
    names = [r["name"] for r in runs]
    if len(set(names)) != len(names):
        raise SystemExit("queue: run names must be unique")
    return runs


def save(status_path: Path, status: dict) -> None:
    tmp = status_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(status, indent=1))
    tmp.replace(status_path)


def run_all(runs: list[dict], out: Path) -> dict:
    status_path = out / "status.json"
    status = json.loads(status_path.read_text()) if status_path.exists() else {}
    for r in runs:
        if status.get(r["name"], {}).get("exit") == 0:
            continue
        start = time.time()
        status[r["name"]] = {"started": now(), "args": r["args"], "state": "running"}
        save(status_path, status)
        with (out / f"{r['name']}.log").open("w") as log:
            code = subprocess.call([sys.executable, *r["args"]], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        status[r["name"]].update(ended=now(), minutes=round((time.time() - start) / 60, 1), exit=code,
                                 state="done" if code == 0 else "failed")
        save(status_path, status)
    return status


def summarize(runs: list[dict], out: Path, status: dict) -> None:
    parts = [f"Queue summary, written {now()}\n"]
    for r in runs:
        s = status.get(r["name"], {})
        parts.append(f"\n##### {r['name']}: {s.get('state', 'not run')}, exit {s.get('exit')}, "
                     f"{s.get('minutes')} min\n")
        if s.get("exit") == 0 and r.get("report"):
            res = subprocess.run([sys.executable, *r["report"]], cwd=ROOT, capture_output=True, text=True)
            parts.append(res.stdout + res.stderr)
    (out / "summary.txt").write_text("".join(parts))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("queue")
    ap.add_argument("--summary-only", action="store_true")
    a = ap.parse_args()
    path = Path(a.queue)
    runs, out = load(path), path.parent
    out.mkdir(parents=True, exist_ok=True)
    status = (json.loads((out / "status.json").read_text()) if (out / "status.json").exists() else {}) \
        if a.summary_only else run_all(runs, out)
    summarize(runs, out, status)


if __name__ == "__main__":
    main()
