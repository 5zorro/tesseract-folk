"""5zorro's zero-food world (docs/plan-occupations.md, 2026-11-21): the
hand-built worker check over carry room x wage.

No wild food (`food_growth_rate` 0, `initial_food_fraction` 0); newcomers get
the unemployment wage until their first shift tick (`--no-dole` to drop it); a worker's own
post hurts it off shift (`post_pain`); carry room is a ratio of body weight
(`carry_body_ratio`). Otherwise rung B's world: 2 posts, the pack wage in
`--meal-breaks` payments, no forced part (walked in once, then free). Two arms
from the rung B start pools: naive (the brains) and worker (o2_check's
StayAtWork: stays the whole shift, eats its pack whenever its lowest nutrient
is under --pack-hunger, on shift too, signals mate at the post whenever able,
and steps off its post off shift). If
the worker can't hold its population on births, the world is wrong, not the
brains.

    python scripts/o2_zero_food.py
    python scripts/o2_zero_food.py --report-only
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

from sim.config import parse_overrides  # noqa: E402
from ladder import physics_tag  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_check import check  # noqa: E402

SOURCES = {2: "snapshots/o2-rungB-start-2d", 4: "snapshots/o2-rungB-start-4d"}
ZERO_FOOD = dict(initial_food_fraction=0.0, wage_rule="pack", eat_pack_action=True, forced_share=0.0)
METRICS = (("fed", "fed"), ("births", "late_births"), ("top-ups", "late_spawns"), ("pop", "pop_mean"),
           ("collapses", "collapse_rate"), ("pain", "pain_share"), ("hunger", "hunger_share"),
           ("wage share", "wage_share"), ("unpaid", "unpaid"), ("dole", "dole"), ("pack eats", "pack_eat_share"))


def zero_food(ratio: float, pain: float, extra: dict, dole: bool = True) -> dict:
    return {**ZERO_FOOD, "carry_body_ratio": ratio, "post_pain": pain, "unemployment_dole": dole, **extra}


def run_cell(task: tuple) -> list[dict]:
    dims, arm, ratio, wage, seeds, ticks, posts, breaks, pain, extra, pack, dole = task
    rules = zero_food(ratio, pain, extra, dole)
    rows = check((dims, arm, SOURCES[dims], seeds, ticks, 0.0, posts, wage, False, breaks, rules, pack))
    for r in rows:
        r.update(ratio=ratio, wage=wage, pack_eat_share=r["eats_pack"] / r["eats"] if r.get("eats") else np.nan)
    return rows


def report(saved: dict) -> None:
    rows = saved["rows"]
    print(f"settings: {saved['settings']}")
    for dims in sorted({r["dims"] for r in rows}):
        print(f"\n=== {dims}D: mean over seeds (late half) ===")
        print(f"{'ratio':>5s} {'wage':>5s} {'arm':7s} " + " ".join(f"{m[0]:>10s}" for m in METRICS))
        cells = sorted({(r["ratio"], r["wage"], r["arm"]) for r in rows if r["dims"] == dims})
        for ratio, wage, arm in cells:
            here = [r for r in rows if r["dims"] == dims and (r["ratio"], r["wage"], r["arm"]) == (ratio, wage, arm)]
            print(f"{ratio:5g} {wage:5g} {arm:7s} "
                  + " ".join(f"{np.nanmean([r.get(k, np.nan) for r in here]):10.4g}" for _, k in METRICS))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, nargs="+", default=[2, 4])
    ap.add_argument("--ratios", type=float, nargs="+", default=[0.5, 1.0, 3.0])
    ap.add_argument("--wages", type=float, nargs="+", default=[2.5, 4.0, 6.0])
    ap.add_argument("--arms", nargs="+", default=["naive", "worker"], choices=["naive", "worker"])
    ap.add_argument("--pain", type=float, default=0.01)
    ap.add_argument("--posts", type=int, default=2)
    ap.add_argument("--meal-breaks", type=int, default=5)
    ap.add_argument("--pack-hunger", type=float, default=1.01, help="the worker eats its pack below this "
                    "lowest nutrient (above 1 = whenever it carries food)")
    ap.add_argument("--no-mating", action="store_true", help="the worker doesn't signal mate on shift "
                    "(the first grid, 2026-11-21)")
    ap.add_argument("--no-dole", action="store_true", help="no unemployment wage (the first grids, 2026-11-21)")
    ap.add_argument("--set", default="", help="extra rules, e.g. carry_capacity=2")
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--ticks", type=int, default=10_000)
    ap.add_argument("--csv", default="runs/o2-zero-food-check.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    seeds = list(range(a.seeds))
    extra = parse_overrides(a.set)
    pack = {"pack_hunger": a.pack_hunger, "on_shift": True, "leave": True, "mate": not a.no_mating}
    tasks = [(d, arm, ratio, wage, seeds, a.ticks, a.posts, a.meal_breaks, a.pain, extra, pack, not a.no_dole)
             for d in a.dims for ratio in a.ratios for wage in a.wages for arm in a.arms]
    tasks.sort(key=lambda t: -t[0])
    print(f"zero-food check: {len(tasks)} cells x {a.seeds} seeds x {a.ticks} ticks", flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        rows = [r for cell in pool.map(run_cell, tasks) for r in cell]
    settings = {"dole": not a.no_dole, "dims": a.dims, "ratios": a.ratios, "wages": a.wages, "pain": a.pain, "posts": a.posts,
                "meal_breaks": a.meal_breaks, "pack_worker": pack, "set": extra, "sources": SOURCES,
                "seeds": a.seeds, "ticks": a.ticks, "zero_food": ZERO_FOOD, "physics": physics_tag()}
    saved = {"settings": settings, "rows": rows}
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
