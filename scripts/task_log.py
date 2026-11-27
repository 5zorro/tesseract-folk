"""Resumable task logs for long research runs (5zorro, 2026-11-27: "set up the
start queue script to be able to resume if you pass a flag e.g. resume, so it
picks up from where the partial left off (if that partial is not contaminated)").

A task log is a JSON-lines file: a header line {"settings": ..., "code": ...},
then one line per finished task ({"key": [...], ...}), written the moment the
task ends, so a kill loses only the tasks still running.

- `resume=True`: an existing log is reused only if it is clean: the same settings,
  the same code, every line readable. A torn last line (a kill mid-write) is
  dropped, not counted as contamination. Anything else is contamination: the log
  is moved aside to `<name>.stale-<time>.jsonl` (kept, never deleted) and a fresh
  log starts.
- `resume=False`: an existing log is moved aside the same way, so a plain rerun
  always starts fresh and never mixes old rows in by accident.

"Same code" is `code_hash()`: every Python file under the project root loaded in
this process (sim/, the script, the scripts it imports). A change to any of them
between the first start and the resume makes the old rows a different
experiment, so they are not mixed in. Limits: data files (e.g. the nursery
snapshots a ladder loads) are not hashed, so don't retrain a nursery in place
between a start and its resume; and the hash is of the bytes, so a git
line-ending rewrite of an unchanged file also counts as a change (safe: the log
is moved aside, the work is redone).

Tasks recorded as failed are retried on resume (a kill or a broken worker pool
fails tasks that would pass), and the log keeps only the finished ones.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def code_hash(root: Path = ROOT) -> str:
    """sha256 (16 hex) over the project's Python files loaded in this process."""
    root = root.resolve()
    files = set()
    for module in list(sys.modules.values()):
        f = getattr(module, "__file__", None)
        if not f:
            continue
        p = Path(f).resolve()
        if p.suffix == ".py" and root in p.parents and ".venv" not in p.relative_to(root).parts:
            files.add(p)
    h = hashlib.sha256()
    for p in sorted(files):
        h.update(p.relative_to(root).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()[:16]


def normal(x):
    """As it reads back from JSON (tuples become lists, numpy floats plain)."""
    return json.loads(json.dumps(x, default=float))


class TaskLog:
    def __init__(self, path: Path, settings: dict, resume: bool, code: str | None = None):
        self.path = Path(path)
        self.header = normal({"settings": settings, "code": code if code is not None else code_hash()})
        self.entries: list[dict] = []
        self.note = "fresh"
        if self.path.exists():
            reason = self._load() if resume else "starting fresh (no --resume)"
            if reason:
                stale = self._stale_name()
                self.path.replace(stale)
                self.entries = []
                self.note = f"moved the old {self.path.name} aside to {stale.name}: {reason}"
            else:
                retried = sum("error" in e for e in self.entries)
                self.entries = [e for e in self.entries if "error" not in e]
                self.note = (f"resuming: {len(self.entries)} finished task(s) from {self.path.name}"
                             + (f"; retrying {retried} that failed" if retried else ""))
        # (Re)write the file clean: header plus the entries kept (drops a torn last line).
        # Through a temp file, so a kill mid-write can't empty the log.
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text("".join(json.dumps(x) + "\n" for x in [self.header, *self.entries]), encoding="utf-8")
        tmp.replace(self.path)

    def _stale_name(self) -> Path:
        """A name for the old log that no other stale log has (kept, never overwritten)."""
        base = f"{self.path.stem}.stale-{time.strftime('%Y%m%d-%H%M%S')}"
        n, stale = 1, self.path.with_name(base + self.path.suffix)
        while stale.exists():
            n += 1
            stale = self.path.with_name(f"{base}-{n}{self.path.suffix}")
        return stale

    def _load(self) -> str:
        """Read the old log; return why it is contaminated, or "" if it is clean."""
        lines = self.path.read_text(encoding="utf-8").splitlines()
        parsed = []
        for i, line in enumerate(lines):
            if not line.strip():
                continue
            try:
                parsed.append(json.loads(line))
            except json.JSONDecodeError:
                if i == len(lines) - 1:
                    break                                   # torn last line: a kill mid-write
                return f"line {i + 1} is not JSON"
        if not parsed:
            return "it is empty"
        head = parsed[0]
        if head.get("settings") != self.header["settings"]:
            return "its settings differ"
        if head.get("code") != self.header["code"]:
            return "the code changed since it started (sim/ or the scripts)"
        if any("key" not in e for e in parsed[1:]):
            return "an entry has no key"
        self.entries = parsed[1:]
        return ""

    def done(self) -> set[tuple]:
        return {tuple(e["key"]) for e in self.entries}

    def append(self, entry: dict) -> None:
        entry = normal(entry)
        self.entries.append(entry)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
