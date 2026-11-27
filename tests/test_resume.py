"""Resumable research runs (5zorro, 2026-11-27: "be able to resume if you pass a flag
e.g. resume, so it picks up from where the partial left off (if that partial is not
contaminated)"): scripts/task_log.py and scripts/run_queue.py --resume / --fresh."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.task_log import TaskLog

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = {"dims": [2], "values": [0.5, 1]}


def log_with(path, n, code="abc"):
    log = TaskLog(path, SETTINGS, resume=False, code=code)
    for i in range(n):
        log.append({"key": [2, 12, "src", i], "rows": [{"pop": i}]})
    return log


def stale(path):
    return sorted(path.parent.glob(f"{path.stem}.stale-*"))


def test_resume_picks_up_a_clean_log(tmp_path):
    p = tmp_path / "x.partial.jsonl"
    log_with(p, 3)
    back = TaskLog(p, SETTINGS, resume=True, code="abc")
    assert back.done() == {(2, 12, "src", i) for i in range(3)} and "resuming" in back.note
    assert not stale(p)


@pytest.mark.parametrize("change", ["settings", "code"])
def test_a_contaminated_log_is_moved_aside_not_mixed_in(tmp_path, change):
    p = tmp_path / "x.partial.jsonl"
    log_with(p, 3)
    back = TaskLog(p, {**SETTINGS, "dims": [3]} if change == "settings" else SETTINGS, resume=True,
                   code="abc" if change == "settings" else "xyz")
    assert not back.entries and "aside" in back.note
    assert len(stale(p)) == 1 and len(stale(p)[0].read_text().splitlines()) == 4     # kept, not deleted
    assert len(p.read_text().splitlines()) == 1                                        # a fresh header


def test_without_resume_an_old_log_is_moved_aside(tmp_path):
    p = tmp_path / "x.partial.jsonl"
    log_with(p, 2)
    assert not TaskLog(p, SETTINGS, resume=False, code="abc").entries and len(stale(p)) == 1


def test_a_torn_last_line_is_dropped_and_the_log_rewritten(tmp_path):
    p = tmp_path / "x.partial.jsonl"
    log_with(p, 2)
    with p.open("a") as f:
        f.write('{"key": [2, 12, "src", 9], "rows": [{"po')          # killed mid-write
    back = TaskLog(p, SETTINGS, resume=True, code="abc")
    assert len(back.entries) == 2 and not stale(p)
    back.append({"key": [2, 12, "src", 9], "rows": []})
    assert [json.loads(x)["key"][3] for x in p.read_text().splitlines()[1:]] == [0, 1, 9]


def test_failed_tasks_are_retried_on_resume(tmp_path):
    p = tmp_path / "x.partial.jsonl"
    log = log_with(p, 2)
    log.append({"key": [2, 12, "src", 7], "error": "BrokenProcessPool"})
    back = TaskLog(p, SETTINGS, resume=True, code="abc")
    assert (2, 12, "src", 7) not in back.done() and len(back.entries) == 2 and "retrying 1" in back.note


def test_stale_logs_never_overwrite_each_other(tmp_path):
    p = tmp_path / "x.partial.jsonl"
    for _ in range(3):
        log_with(p, 1)
        TaskLog(p, SETTINGS, resume=False, code="abc")
    assert len(stale(p)) >= 3


def test_a_bad_line_in_the_middle_is_contamination(tmp_path):
    p = tmp_path / "x.partial.jsonl"
    log_with(p, 1)
    p.write_text(p.read_text() + "not json\n" + json.dumps({"key": [1], "rows": []}) + "\n")
    assert not TaskLog(p, SETTINGS, resume=True, code="abc").entries and len(stale(p)) == 1


# --- run_queue ----------------------------------------------------------------

CHILD = '''import argparse, pathlib, sys
ap = argparse.ArgumentParser()
ap.add_argument("--fail", action="store_true")
ap.add_argument("--resume", action="store_true")
ap.add_argument("--mark")
a = ap.parse_args()
with open(a.mark, "a") as f:
    f.write(("resume" if a.resume else "run") + "\\n")
sys.exit(1 if a.fail else 0)
'''


def queue(tmp_path, *runs):
    child = tmp_path / "child.py"
    child.write_text(CHILD)
    q = tmp_path / "q" / "queue.json"
    q.parent.mkdir(exist_ok=True)
    q.write_text(json.dumps({"runs": [{"name": n, "args": [str(child), "--mark", str(tmp_path / f"{n}.mark"), *extra]}
                                      for n, extra in runs]}))
    return q


def run_queue(q, *flags):
    return subprocess.run([sys.executable, "scripts/run_queue.py", str(q), *flags], cwd=ROOT,
                          capture_output=True, text=True)


def marks(tmp_path, name):
    p = tmp_path / f"{name}.mark"
    return p.read_text().split() if p.exists() else []


def test_queue_resume_skips_done_runs_and_resumes_the_rest(tmp_path):
    q = queue(tmp_path, ("a", []), ("b", ["--fail"]))
    assert run_queue(q).returncode == 1                        # a run failed: the queue says so
    assert marks(tmp_path, "a") == ["run"] and marks(tmp_path, "b") == ["run"]
    refused = run_queue(q)                                     # a status exists: no silent overwrite
    assert refused.returncode != 0 and "--resume" in refused.stderr
    assert run_queue(q, "--resume").returncode == 1            # b fails again
    assert marks(tmp_path, "a") == ["run"]                     # done: skipped
    assert marks(tmp_path, "b") == ["run", "resume"]           # failed: rerun with --resume passed on
    status = json.loads((q.parent / "status.json").read_text())
    assert status["b"]["resumed"] and status["b"]["pid"] and status["a"]["exit"] == 0


def test_queue_reruns_a_done_run_whose_args_changed(tmp_path):
    q = queue(tmp_path, ("a", []))
    run_queue(q)
    q2 = json.loads(q.read_text())
    q2["runs"][0]["args"] += ["--fail"]
    q.write_text(json.dumps(q2))
    run_queue(q, "--resume")
    assert marks(tmp_path, "a") == ["run", "run"]              # a different run: fresh, no --resume


def test_queue_fresh_moves_the_old_status_aside(tmp_path):
    q = queue(tmp_path, ("a", []))
    run_queue(q)
    assert run_queue(q, "--fresh").returncode == 0
    assert marks(tmp_path, "a") == ["run", "run"]
    assert list(q.parent.glob("status.stale-*.json"))


def test_queue_refuses_unsafe_names(tmp_path):
    q = tmp_path / "queue.json"
    q.write_text(json.dumps({"runs": [{"name": "../x", "args": ["s.py"]}]}))
    assert "name must be" in run_queue(q).stderr
