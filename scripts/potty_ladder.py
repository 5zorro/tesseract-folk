"""Potty pain ladder (relay item D2, 2026-11-28; 5zorro's design: "ladder the damage
per tick and the duration, scaled like stink_damage"). Does `potty_pain` make
burying pay, and at what strength does it stop being a nudge and start crushing
everyone?

Races the potty run's starting brains (rung B again's best,
`snapshots/o2-loopBZ-best-{2d,4d}`, the --brains best of that exported pool) in the potty
run's world (`snapshots/potty-{2d,4d}`, rung B settings plus compost holes) with
potty_pain x potty_pain_ticks on, two arms per cell:

- **loafer:** the brains as they are (they almost never dig: buried share 0.0001-0.0005 in the
  potty run, plan-occupations "Potty training");
- **digger:** the same brains under `probe_digger.py`'s hand-built digger (a poop on
  a cell with no hole becomes dig, then poop).

Per cell: fed to mate, collapses (every cause, not only potty) per 1,000 founder NPC-ticks, buried share, and the
digger's edge (digger minus loafer) over brains x scenarios. Selection can only
favour burying where the edge is clearly positive; a cell where loafers collapse
far more than in the 0 cell is crushing, not nudging.

    python scripts/potty_ladder.py --dims 2 4
    python scripts/potty_ladder.py --report-only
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

from sim.simulation import Batch  # noqa: E402
import probe_digger  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from o2_race import SEED_BASE, race_brains, world_of  # noqa: E402

WORLD = {2: "snapshots/potty-2d/brains/r3-n0", 4: "snapshots/potty-4d/brains/r3-n0"}
START = {2: "snapshots/o2-loopBZ-best-2d", 4: "snapshots/o2-loopBZ-best-4d"}
DAMAGE = [0.005, 0.01, 0.02, 0.04]      # stink_damage's default is 0.02
TICKS = [3, 10, 30]       # 100 dropped after a smoke run (2026-11-28): at 30-100 both arms sat in pain (the digger's accidents and city poops aren't buried)


def job(task: tuple) -> list[dict]:
    dims, damage, ticks, arm, k, seeds, race_ticks, founders = task
    best = load_brain_pool(ROOT / START[dims])[k]         # an exported pool (no rules), best first
    entry = {"brain": best["brain"], "merit": float(best["fitness"])}
    world = world_of(ROOT / WORLD[dims], {"potty_pain": damage, "potty_pain_ticks": ticks})
    probe_digger._pending.clear()
    Batch.decide_all = probe_digger.digging if arm == "digger" else probe_digger._decide
    try:
        rows = race_brains(f"{dims}D {damage} {ticks} {arm}", [entry], world, seeds, race_ticks, founders)
    finally:
        Batch.decide_all = probe_digger._decide
    return [{**r, "dims": dims, "damage": damage, "ticks": ticks, "arm": arm, "brain": k} for r in rows]


def report(rows: list[dict]) -> None:
    print("\nPotty pain ladder: mean over brains x scenarios (digger edge = digger - loafer, paired)")
    print(f"{'dims':>4} {'damage':>7} {'ticks':>5} | {'loafer fed':>10} {'coll':>6} {'buried':>6} | "
          f"{'digger fed':>10} {'coll':>6} {'buried':>6} | {'edge fed':>8} {'coll':>6} {'n':>4}")
    for dims in sorted({r["dims"] for r in rows}):
        cells = sorted({(r["damage"], r["ticks"]) for r in rows if r["dims"] == dims})
        for damage, ticks in cells:
            out = {}
            for arm in ("loafer", "digger"):
                rs = sorted((r for r in rows if (r["dims"], r["damage"], r["ticks"], r["arm"]) == (dims, damage, ticks, arm)),
                            key=lambda r: (r["brain"], r["seed"]))
                out[arm] = rs
            lo, di = out["loafer"], out["digger"]
            f = lambda rs, k: np.array([r[k] for r in rs], dtype=float)  # noqa: E731
            bur = lambda rs: sum(r["hole_poops"] for r in rs) / max(sum(r["poops"] for r in rs), 1)  # noqa: E731
            ef, ec = f(di, "fed") - f(lo, "fed"), f(di, "collapses") - f(lo, "collapses")
            se = lambda x: x.std(ddof=1) / np.sqrt(len(x)) if len(x) > 1 else float("nan")  # noqa: E731
            print(f"{dims:>4} {damage:>7} {ticks:>5} | {f(lo, 'fed').mean():10.3f} {f(lo, 'collapses').mean():6.2f} "
                  f"{bur(lo):6.3f} | {f(di, 'fed').mean():10.3f} {f(di, 'collapses').mean():6.2f} {bur(di):6.3f} | "
                  f"{ef.mean():+8.3f} {ec.mean():+6.2f} {len(ef):4}  (se {se(ef):.3f} / {se(ec):.2f})")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, nargs="+", default=[2, 4])
    ap.add_argument("--brains", type=int, default=6, help="the start pool's best N brains")
    ap.add_argument("--scenarios", type=int, default=4)
    ap.add_argument("--race-ticks", type=int, default=1200)
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--csv", default="runs/potty-ladder.json")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text())["rows"])
        return
    seeds = [SEED_BASE + 9000 + i for i in range(a.scenarios)]
    cells = [(0.0, 1)] + [(d, t) for d in DAMAGE for t in TICKS]
    tasks = [(dims, d, t, arm, k, seeds, a.race_ticks, a.founders) for dims in a.dims for d, t in cells
             for arm in ("loafer", "digger") for k in range(a.brains)]
    tasks.sort(key=lambda t: -t[0])                 # 4D first: the slowest
    with ProcessPoolExecutor(a.jobs) as ex:
        rows = [r for rs in ex.map(job, tasks) for r in rs]
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps({"settings": vars(a), "rows": rows}, default=float))
    report(rows)


if __name__ == "__main__":
    main()
