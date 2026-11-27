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
    python scripts/density_ladder.py --lever food_growth_rate --values 0.005 0.01 0.02 0.04 0.08
        # a lever ladder (5zorro: "ladder up to find the emergent relationship"):
        # every tile at every value; reports population per side x value and the
        # elasticity e in population ~ value^e per tile side
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import Config, Simulation  # noqa: E402
from sim.config import parse_overrides  # noqa: E402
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
            "food_patches_per_type": a.patches, "min_population": a.floor, "max_population": a.cap,
            "initial_npcs": a.founders, **a.extra}


def food_capacity(o: dict, seed: int) -> dict:
    """The tile's food: total capacity and cells holding a bite of any type."""
    cfg = Config(**{k: v for k, v in o.items() if k != "brains_from"}, seed=seed)
    w = Simulation(cfg).world
    return {"capacity": float(w.capacity.sum()),
            "food_cells": int((w.capacity.max(axis=0) >= cfg.bite_size).sum())}


def job(task: tuple) -> list[dict]:
    dims, side, source, seeds, ticks, opts, lever, value = task
    if lever:
        opts = {**opts, "patches": int(value)} if lever == "food_patches_per_type" else             {**opts, "extra": {**opts["extra"], lever: value}}
    o = {**overrides(dims, side, argparse.Namespace(**opts)), "brains_from": str(ROOT / source)}
    rows = run_batch([(dict(o), s, ticks, 0.5, LOG_EVERY) for s in seeds])
    out = []
    for s, r in zip(seeds, rows):
        food = food_capacity(o, s)
        out.append({"dims": dims, "side": side, "cells": side ** dims, "source": Path(source).name, "value": value,
                    **food,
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


def lever_report(saved: dict) -> None:
    """A lever ladder: population (and stink's share of collapses) per tile side x
    lever value, the cells exponent b per value, and the elasticity e per side."""
    s, rows = saved["settings"], saved["rows"]
    values = s["values"]
    print(f"lever {s['lever']} = {values}; {s['seeds']} seeds x {s['ticks']} ticks (late half), floor {s['floor']}, "
          f"cap {s['cap']}, {s['founders']} founders, {s['patches']} patch(es) per type, overrides {s['extra']}")
    print("cells: mean population (* = over 5% of samples on the floor); stink = stink's share of collapses")
    for dims in sorted({r["dims"] for r in rows}):
        print(f"\n=== {dims}D (hunger {LADDER[dims][2]}x) ===")
        print(f"{'side':>5} {'cells':>6} | " + " ".join(f"{v:>9g}" for v in values) + " | elasticity e | "
              + " ".join(f"{'stink':>5}" for _ in values))
        for side in sorted({r["side"] for r in rows if r["dims"] == dims}):
            cells, pops, stink, fit = [], [], [], []
            for v in values:
                c = [r for r in rows if r["dims"] == dims and r["side"] == side and r["value"] == v]
                pop = float(np.nanmean([r["pop_mean"] for r in c])) if c else math.nan
                floor = float(np.nanmean([r["at_floor"] for r in c])) if c else math.nan
                cells.append(f"{pop:8.1f}{'*' if floor > 0.05 else ' '}")
                stink.append(f"{float(np.nanmean([r['stink'] for r in c])) if c else math.nan:5.0%}")
                fit += [(v, r["pop_mean"]) for r in c if r["at_floor"] < 0.05]
            e = exponent([f[0] for f in fit], [f[1] for f in fit])
            print(f"{side:>5} {side ** dims:6d} | " + " ".join(cells) + f" | {e:12.2f} | " + " ".join(stink))
        bs = []
        for v in values:
            off = [r for r in rows if r["dims"] == dims and r["value"] == v and r["at_floor"] < 0.05]
            bs.append(exponent([r["cells"] for r in off], [r["pop_mean"] for r in off]))
        print(f"{'b':>5} {'':6} | " + " ".join(f"{b:9.2f}" for b in bs) + "   (population ~ cells^b, off the floor)")


def report(saved: dict) -> None:
    s = saved["settings"]
    if s.get("lever"):
        lever_report(saved)
        return
    print(f"{s['seeds']} seeds x {s['ticks']} ticks (late half), floor {s['floor']}, cap {s['cap']}, "
          f"{s['founders']} founders; {s.get('patches', 1)} patch(es) per food type per tile; "
          f"overrides {s.get('extra', {})}")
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
    ap.add_argument("--patches", type=int, default=1, help="food patches per type per tile")
    ap.add_argument("--lever", default="", help="a Config key to ladder (or food_patches_per_type)")
    ap.add_argument("--values", type=float, nargs="+", default=None, help="the lever's values")
    ap.add_argument("--set", default="", metavar="K=V,...", help="Config overrides for every world (a lever)")
    ap.add_argument("--csv", default="runs/density-ladder.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    a = ap.parse_args()
    path = ROOT / a.csv
    if a.report_only:
        report(json.loads(path.read_text()))
        return
    seeds = list(range(a.seeds))
    try:
        extra = parse_overrides(a.set)
    except ValueError as e:
        ap.error(f"--set: {e}")
    opts = {"floor": a.floor, "cap": a.cap, "founders": a.founders, "patches": a.patches, "extra": extra}
    if bool(a.lever) != bool(a.values):
        ap.error("--lever and --values go together")
    if a.lever and not hasattr(Config(), a.lever):
        ap.error(f"--lever {a.lever}: not a Config key")
    values = a.values or [None]
    tasks = [(d, side, src, seeds, a.ticks, opts, a.lever, v)
             for v in values for d in a.dims for side in LADDER[d][0] for src in LADDER[d][3]]
    tasks.sort(key=lambda t: -(t[1] ** t[0]))          # biggest tiles first, so the last wave is short
    settings = {"dims": a.dims, "seeds": a.seeds, "ticks": a.ticks, **opts, "lever": a.lever, "values": a.values,
                "ladder": {str(d): LADDER[d][0] for d in a.dims}}
    # Each finished task is appended to <csv>.partial.jsonl at once (a kill or one
    # failed task no longer loses the rest; fresh review 2026-11-26), and a rerun
    # with the same settings resumes from it. A failed task is recorded, not fatal.
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".partial.jsonl")
    done, rows, failed = set(), [], []
    if partial.exists():
        lines = [json.loads(x) for x in partial.read_text(encoding="utf-8").splitlines() if x.strip()]
        if lines and lines[0].get("settings") == json.loads(json.dumps(settings, default=float)):
            for x in lines[1:]:
                done.add(tuple(x["key"]))
                (rows.extend(x["rows"]) if "rows" in x else failed.append(x))
        else:
            partial.unlink()
    if not partial.exists():
        partial.write_text(json.dumps({"settings": settings}, default=float) + "\n", encoding="utf-8")
    key = lambda t: [t[0], t[1], t[2], t[7]]                          # noqa: E731 (dims, side, source, value)
    todo = [t for t in tasks if tuple(key(t)) not in done]
    print(f"density ladder: {len(tasks)} tasks x {a.seeds} seeds ({len(tasks) - len(todo)} already done)", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=a.jobs) as pool, partial.open("a", encoding="utf-8") as out:
        futures = {pool.submit(job, t): t for t in todo}
        for i, f in enumerate(as_completed(futures), 1):
            t = futures[f]
            try:
                part = {"key": key(t), "rows": f.result()}
                rows.extend(part["rows"])
            except Exception as e:                              # noqa: BLE001 (recorded, reported, not fatal)
                part = {"key": key(t), "error": f"{type(e).__name__}: {e}"}
                failed.append(part)
            out.write(json.dumps(part, default=float) + "\n")
            out.flush()
            print(f"  {i}/{len(todo)} done ({(time.time() - start) / 60:.1f} min){' FAILED ' + str(key(t)) if 'error' in part else ''}",
                  flush=True)
    saved = {"settings": settings, "rows": rows, "failed": failed}
    path.write_text(json.dumps(saved, default=float))
    report(saved)
    if failed:
        print(f"\n{len(failed)} task(s) failed:")
        for x in failed:
            print(f"  {x['key']}: {x['error'][:200]}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
