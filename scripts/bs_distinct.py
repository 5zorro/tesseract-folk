"""Relay item BS (docs/plan-brain-size.md BS2): compare two exported pools brain by brain, not by pool mean.

An exported brains-arm pool can hold many copies of one brain (gotchas.md "An exported brains-arm pool can be
mostly clones"), so a race averaged over its entries scores the clone. This report reads `t1_walls.py` race
files (run with breeding off, `--set reproduce_min_mass=1000000`, so pools can't crowd their worlds
differently) and, per pool:
- groups entries with identical weights into distinct brains;
- founders' collapses per 1,000 founder-ticks per distinct brain, on the held-out seeds (all but the first
  --train-seeds), with the mean and its standard error over distinct brains;
- the best brain chosen on the first --train-seeds seeds, scored on the held-out seeds (the winner's curse:
  the best of many noisy scores regresses), with its standard error over held-out seeds.

    python scripts/bs_distinct.py --pool snapshots/bs-h16-best-2d --race runs/relay-BS/founders-h16-x0.6-nobreed20.json \\
        --pool snapshots/bs-h32-best-2d --race runs/relay-BS/founders-h32-x0.6-nobreed20.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sim.nursery import load_brain_pool  # noqa: E402


def brain_key(b) -> bytes:
    """A brain's forager weights as one key: equal keys, identical brains (the one home; task_gym uses it)."""
    return b.w1.tobytes() + b.b1.tobytes() + b.w2.tobytes() + b.b2.tobytes()


def distinct(pool: list[dict]) -> list[list[int]]:
    """Entry indices grouped by identical forager weights, in pool order."""
    groups: dict[bytes, list[int]] = {}
    for i, e in enumerate(pool):
        groups.setdefault(brain_key(e["brain"]), []).append(i)
    return list(groups.values())


def rate(rows: list[dict], entries: set, seeds: set) -> float:
    rs = [r for r in rows if r["entry"] in entries and r["seed"] in seeds]
    ticks = sum(r["founder_ticks"] for r in rs)
    return 1000.0 * sum(r["founder_collapses"] for r in rs) / ticks if ticks else float("nan")


def summary(pool: list[dict], rows: list[dict], train_seeds: int) -> dict:
    seeds = sorted({r["seed"] for r in rows})
    if len(seeds) <= train_seeds:
        raise SystemExit(f"{len(seeds)} seeds: need more than --train-seeds {train_seeds} to hold some out")
    train, held = set(seeds[:train_seeds]), seeds[train_seeds:]
    groups = [g for g in distinct(pool) if any(r["entry"] in g for r in rows)]
    per = [rate(rows, set(g), set(held)) for g in groups]
    best = min(groups, key=lambda g: rate(rows, set(g), train))
    per_seed = [rate(rows, set(best), {s}) for s in held]
    return {"distinct": len(groups), "entries": len(pool), "mean": float(np.mean(per)),
            "mean_se": float(np.std(per, ddof=1) / np.sqrt(len(per))) if len(per) > 1 else float("nan"),
            "best_train": rate(rows, set(best), train), "best_held": float(np.mean(per_seed)),
            "best_se": float(np.std(per_seed, ddof=1) / np.sqrt(len(per_seed)))}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pool", action="append", required=True, help="an exported pool (repeat, one per --race)")
    ap.add_argument("--race", action="append", required=True, help="its t1_walls.py race file")
    ap.add_argument("--train-seeds", type=int, default=6, help="seeds that choose the best brain")
    a = ap.parse_args()
    if len(a.pool) != len(a.race):
        raise SystemExit("give one --race per --pool")
    out = []
    for pool, race in zip(a.pool, a.race):
        s = summary(load_brain_pool(ROOT / pool), json.loads((ROOT / race).read_text())["rows"], a.train_seeds)
        out.append(s)
        print(f"{pool}: {s['distinct']} distinct brains of {s['entries']}; held-out founders' collapses per distinct "
              f"brain {s['mean']:.2f} (SE {s['mean_se']:.2f}); best on the first {a.train_seeds} seeds "
              f"{s['best_train']:.2f} -> held out {s['best_held']:.2f} (SE {s['best_se']:.2f})")
    if len(out) == 2:
        (x, y) = out
        print(f"second - first, held-out best: {y['best_held'] - x['best_held']:+.2f} "
              f"({(y['best_held'] - x['best_held']) / np.hypot(x['best_se'], y['best_se']):+.1f} SE); "
              f"per distinct brain: {y['mean'] - x['mean']:+.2f} "
              f"({(y['mean'] - x['mean']) / np.hypot(x['mean_se'], y['mean_se']):+.1f} SE)")


if __name__ == "__main__":
    main()
