"""O3b check (relay leg-20261129-000342; docs/plan-occupations.md slice O3, "O3b"): race a
start pool, unchanged by any nursery, on a race loop's round-0 scenarios in that loop's
world, to tell how much of round 0's attendance the nurseries added or took away.

Rung C's round 0 (one brain) attended less than O3b's round 0 (two nets, frozen forager)
from the same start pool. If the untouched pool attends like O3b's round 0, rung C's
nurseries eroded attending (the frozen forager kept it); if it attends like rung C's
round 0, O3b's nurseries raised it.

    python scripts/o3b_start_race.py --pool snapshots/o2-loopZ-best-2d \\
        --world snapshots/o2-loopC-2d/shared/r0-n0 --csv runs/relay-O3/start-2d.json
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim.nursery import load_brain_pool  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race import race_brains, world_of  # noqa: E402
from o2_race_loop import brain_means, scenario_seeds  # noqa: E402


def play(task: tuple) -> list[dict]:
    pool, k, world, seeds, ticks, founders = task
    entry = load_brain_pool(ROOT / pool)[k]
    rows = race_brains("start", [{"brain": entry["brain"], "merit": float("nan")}], world, seeds, ticks, founders)
    for r in rows:
        r["entry"] = k
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pool", required=True, help="the start pool (a folder load_brain_pool reads)")
    ap.add_argument("--world", required=True, help="a snapshot of the loop's round-0 nurseries (its rules)")
    ap.add_argument("--round", type=int, default=0, help="whose scenarios: the loop's round")
    ap.add_argument("--scenarios", type=int, default=8)
    ap.add_argument("--ticks", type=int, default=1200)
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    world = world_of(ROOT / a.world)
    seeds = scenario_seeds(a.round, a.scenarios)
    n = len(load_brain_pool(ROOT / a.pool))
    tasks = [(a.pool, k, world, seeds, a.ticks, a.founders) for k in range(n)]
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        rows = [r for part in ex.map(play, tasks) for r in part]
    brains = brain_means(rows)
    out = ROOT / a.csv
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"settings": vars(a), "rows": rows}, default=float))
    for key in ("optional", "fed", "collapses"):
        v = np.array([b[key] for b in brains], float)
        print(f"{a.pool}: {len(v)} brains, {key} mean {np.nanmean(v):.3f} (SE {np.nanstd(v, ddof=1) / np.sqrt(len(v)):.3f})")


if __name__ == "__main__":
    main()
