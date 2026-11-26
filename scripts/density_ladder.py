"""Population density against food-patch spacing, 1D-4D (5zorro, 2026-11-26:
"if there is an infinitely sized map, and there is x food that grows only in x
patches x distance apart, what is the stable population size ... lets go ahead
and run in all 4 dimensions. I want to see the relationships here.").

One tile of that infinite map: a wrapped world of side L with one patch of each
food type (`food_patches_per_type` 1), so L is the patch spacing. The patch
radius stays each dimension's M2 radius (so the brains forage the patch shapes
they were trained on) and total food capacity stays nearly fixed as L grows.
Each dimension runs its own kept nursery brains at its M2 hunger (1D from
`snapshots/density-1d`, trained by `ladder.py --worlds coverage --dims 1`).
The top-up floor is low (`--floor`) and the cap high, so the population finds
its own level.

Per tile side, over the late half: population (mean over worlds), density per
cell and per unit of food capacity, cv, share of samples on the floor, births
and top-ups, and collapse causes (stink vs starvation). Per dimension, the
exponent b in population ~ cells^b (least squares on logs, worlds off the
floor): b = 1 means density holds as patches spread out (a per-cell
regulator such as stink); b = 0 means a fixed population per food cluster.

    python scripts/density_ladder.py                       # 1D-4D, ~30-60 min
    python scripts/density_ladder.py --report-only
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import Config, Simulation  # noqa: E402
from ladder import WORLD_SETS, world  # noqa: E402
from m3_ladder import HIDDEN, NURSERIES, hunger_rules  # noqa: E402
from sweep import run_batch  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LOG_EVERY = 250
# dims -> (tile sides, patch radius, hunger, nursery folders). Tiles run from
# about one cluster's patch cells to 4,096 cells in every dimension.
LADDER = {
    1: ([128, 256, 512, 1024, 2048, 4096], WORLD_SETS["coverage"][1][1], 1.0,
        [f"snapshots/density-1d/d1-s1024-r55-h16-n{n}" for n in (100, 101)]),
    2: ([12, 16, 24, 32, 48, 64], WORLD_SETS["time"][2][1], 1.0, NURSERIES[2]),
    3: ([5, 6, 8, 10, 13, 16], WORLD_SETS["time"][3][1], 0.9, NURSERIES[3]),
    4: ([3, 4, 5, 6, 7, 8], WORLD_SETS["time"][4][1], 0.36, NURSERIES[4][:2]),
}
CAUSE_KEYS = {"stink": ("cause_stink",), "starve": ("cause_nutrient_starve", "cause_body_starve")}


def overrides(dims: int, side: int, a) -> dict:
    sides, radius, level, _ = LADDER[dims]
    return {**world((dims, side, radius, HIDDEN, ())), **hunger_rules(level),
            "food_patches_per_type": 1, "min_population": a.floor, "max_population": a.cap,
            "initial_npcs": a.founders}


def food_capacity(o: dict, seed: int) -> dict:
    """The tile's food: total capacity and cells holding a bite of any type."""
    cfg = Config(**{k: v for k, v in o.items() if k != "brains_from"}, seed=seed)
    w = Simulation(cfg).world
    return {"capacity": float(w.capacity.sum()),
            "food_cells": int((w.capacity.max(axis=0) >= cfg.bite_size).sum())}


def job(task: tuple) -> list[dict]:
    dims, side, source, seeds, ticks, opts = task
    o = {**overrides(dims, side, argparse.Namespace(**opts)), "brains_from": str(ROOT / source)}
    rows = run_batch([(dict(o), s, ticks, 0.5, LOG_EVERY) for s in seeds])
    out = []
    for s, r in zip(seeds, rows):
        food = food_capacity(o, s)
        out.append({"dims": dims, "side": side, "cells": side ** dims, "source": Path(source).name, **food,
                    **{k: r[k] for k in ("pop_mean", "pop_cv", "at_floor", "late_births", "late_spawns",
                                         "collapse_rate", "diet_diversity", "zone_types_per_life")},
                    **{name: float(np.nansum([r.get(k, math.nan) for k in keys])) for name, keys in CAUSE_KEYS.items()}})
    return out


def exponent(cells: list[float], pops: list[float]) -> float:
    """b in pop ~ cells^b (least squares on logs); nan with fewer than 2 sizes."""
    x, y = np.log(np.asarray(cells, float)), np.log(np.asarray(pops, float))
    ok = np.isfinite(x) & np.isfinite(y)
    if len(set(x[ok])) < 2:
        return math.nan
    return float(np.polyfit(x[ok], y[ok], 1)[0])


def report(saved: dict) -> None:
    s = saved["settings"]
    print(f"{s['seeds']} seeds x {s['ticks']} ticks (late half), floor {s['floor']}, cap {s['cap']}, "
          f"{s['founders']} founders; one patch per food type per tile")
    rows = saved["rows"]
    for dims in sorted({r["dims"] for r in rows}):
        print(f"\n=== {dims}D (patch radius {LADDER[dims][1]:g}, hunger {LADDER[dims][2]}x) ===")
        print(f"{'side':>5} {'cells':>6} {'food cells':>10} {'capacity':>8} {'pop':>7} {'per cell':>8} "
              f"{'per food':>8} {'cv':>5} {'floor':>6} {'births':>7} {'top-ups':>7} {'stink':>6} {'starve':>6}")
        fit = []
        for side in sorted({r["side"] for r in rows if r["dims"] == dims}):
            c = [r for r in rows if r["dims"] == dims and r["side"] == side]
            m = {k: float(np.nanmean([r[k] for r in c])) for k in
                 ("cells", "food_cells", "capacity", "pop_mean", "pop_cv", "at_floor", "late_births",
                  "late_spawns", "stink", "starve")}
            print(f"{side:>5} {m['cells']:6.0f} {m['food_cells']:10.0f} {m['capacity']:8.0f} {m['pop_mean']:7.1f} "
                  f"{m['pop_mean'] / m['cells']:8.4f} {m['pop_mean'] / m['capacity']:8.4f} {m['pop_cv']:5.2f} "
                  f"{m['at_floor']:6.0%} {m['late_births']:7.0f} {m['late_spawns']:7.0f} "
                  f"{m['stink']:6.0%} {m['starve']:6.0%}")
            fit += [(r["cells"], r["pop_mean"]) for r in c if r["at_floor"] < 0.05]
        b = exponent([f[0] for f in fit], [f[1] for f in fit])
        print(f"population ~ cells^b over worlds off the floor: b = {b:.2f} ({len(fit)} worlds)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, nargs="+", default=sorted(LADDER), choices=sorted(LADDER))
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--ticks", type=int, default=20_000)
    ap.add_argument("--floor", type=int, default=4, help="top-up floor (min_population)")
    ap.add_argument("--cap", type=int, default=4000, help="population cap (max_population)")
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--csv", default="runs/density-ladder.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    a = ap.parse_args()
    path = ROOT / a.csv
    if a.report_only:
        report(json.loads(path.read_text()))
        return
    seeds = list(range(a.seeds))
    opts = {"floor": a.floor, "cap": a.cap, "founders": a.founders}
    tasks = [(d, side, src, seeds, a.ticks, opts) for d in a.dims for side in LADDER[d][0] for src in LADDER[d][3]]
    tasks.sort(key=lambda t: -(t[1] ** t[0]))          # biggest tiles first, so the last wave is short
    print(f"density ladder: {len(tasks)} tasks x {a.seeds} seeds", flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        rows = [r for part in pool.map(job, tasks) for r in part]
    saved = {"settings": {"dims": a.dims, "seeds": a.seeds, "ticks": a.ticks, **opts,
                          "ladder": {str(d): LADDER[d][0] for d in a.dims}}, "rows": rows}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
