"""An NPC assembled from two halls (relay item O3c; 5zorro's Shelf O3 answer, 2026-11-29:
"assemble from two halls"): the forager from a foraging hall of fame, the worker net from Z3's
2D zero-food hall (`snapshots/z3-best-2d`), both kept as they are (`worker_net`, `freeze_forager`;
docs/plan-occupations.md slice O3), switched by the shift clock. Does it keep both attending and
feeding in rung C's wild-food world? A first step toward 5zorro's manager net (subnets from their
own halls, frozen).

1. **Forager hall** (5zorro: "the leg picks it"): the halls the plans warm-start 2D from
   (`m3_ladder.NURSERIES[2]`, the M2 pools `hdist ... n100` and `n101`). Every brain of both is
   raced alone (one net, a worker copy of itself) on --pick-round's scenarios; the best forager
   is the brain with the highest race fed (fed to mate, the loop's own outcome measure).
2. **Pools raced** on --round's scenarios (different seeds from step 1, so the pick isn't
   scored on the scenarios that chose it), in O3b's 2D world (rung C's, wild food,
   `worker_net=true, freeze_forager=true`; the world of O3b's round-3 nursery n0):
   - `assembled`: the best forager with each of Z3's 20 worker brains as its worker net;
   - `assembled-20`: the hall's 20 best racers paired by rank with the 20 worker brains;
   - `o3b`: O3b's round-3 brains-arm kept pool (two nets, the forager frozen since round 0);
   - `z3`: Z3's 20 alone (the same net forages and works: a worker copy of itself);
   - `forager`: the hall's 20 best racers alone.
   In a race only the 30 founders are scored and they never mutate; newborns' workers do
   (freeze_forager holds the forager only), which the race doesn't score.

    python scripts/o3c_two_halls.py
    python scripts/o3c_two_halls.py --report-only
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

from sim import Config, Simulation  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from m3_ladder import NURSERIES, ROOT  # noqa: E402
from o2_race import fit, race_brains, world_of  # noqa: E402
from o2_race_loop import brain_means, build_pool, scenario_seeds  # noqa: E402

WORKERS = "snapshots/z3-best-2d"
POOLS = ("assembled", "assembled-20", "o3b", "z3", "forager")


def one(task: tuple) -> list[dict]:
    label, idx, brain, world, seeds, ticks, founders = task
    rows = race_brains(label, [{"brain": brain, "merit": float("nan")}], world, seeds, ticks, founders)
    for r in rows:
        r["entry"] = idx
    return rows


def race_all(ex, items: list, world: dict, seeds: list, ticks: int, founders: int) -> list[dict]:
    tasks = [(label, i, b, world, seeds, ticks, founders) for label, i, b in items]
    return [r for part in ex.map(one, tasks) for r in part]


def summarize(rows: list[dict]) -> dict:
    out = {}
    for b in brain_means(rows):
        out.setdefault(b["nursery"], []).append(b)
    return out


def report(saved: dict) -> None:
    pick = summarize(saved["pick_rows"])
    print(f"forager pick (round {saved['pick_round']}'s scenarios): best = {saved['best']}")
    for hall, bs in pick.items():
        fed = np.array([b["fed"] for b in bs])
        print(f"  {hall}: {len(bs)} brains, fed mean {fed.mean():.3f}, best {fed.max():.3f}, "
              f"attend {np.mean([b['optional'] for b in bs]):.3f}")
    pools = summarize(saved["rows"])
    print(f"\npools on round {saved['round']}'s scenarios (mean over brains; SE in brackets)")
    print(f"{'pool':<14}{'n':>4}{'attend':>16}{'fed':>16}{'collapses':>16}{'worker ticks':>14}")
    for name in POOLS:
        bs = pools.get(name, [])
        if not bs:
            continue
        cells = []
        for k in ("optional", "fed", "collapses"):
            v = np.array([b[k] for b in bs])
            cells.append(f"{v.mean():>9.3f} ({v.std(ddof=1) / np.sqrt(len(v)):.3f})")
        print(f"{name:<14}{len(bs):>4}{''.join(f'{c:>16}' for c in cells)}{np.mean([b['worker_ticks'] for b in bs]):>14.1f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--o3b", default="runs/relay-O3/o3b-2d.json")
    ap.add_argument("--pick-round", type=int, default=9, help="scenario set for the forager pick")
    ap.add_argument("--round", type=int, default=10, help="scenario set for the pools' race")
    ap.add_argument("--csv", default="runs/relay-O3/o3c-2d.json")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    o3b = json.loads((ROOT / a.o3b).read_text())
    s, rec = o3b["settings"], next(r for r in o3b["rounds"] if r["round"] == 3)
    world = world_of(Path(rec["paths"]["brains r3 n0"]))
    assert world["worker_net"] and world["freeze_forager"] and world["dims"] == 2
    probe = Simulation(Config(**{**world, "seed": 0, "initial_npcs": 1}), log_every=10**9)
    ticks, founders = s["race_ticks"], s["founders"]
    halls = {Path(p).name.split("-")[-1]: [fit(e["brain"].with_worker(None), probe) for e in load_brain_pool(ROOT / p)]
             for p in NURSERIES[2]}
    workers = [fit(e["brain"], probe) for e in load_brain_pool(ROOT / WORKERS)]
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        pick_seeds = scenario_seeds(a.pick_round, s["scenarios"])
        pick_rows = race_all(ex, [(f"hall {h}", i, b) for h, bs in halls.items() for i, b in enumerate(bs)],
                             world, pick_seeds, ticks, founders)
        means = brain_means(pick_rows)
        best = max(means, key=lambda b: b["fed"])
        hall = best["nursery"].split(" ")[1]
        ranked = sorted((b for b in means if b["nursery"] == best["nursery"]), key=lambda b: -b["fed"])
        top = [halls[hall][b["entry"]] for b in ranked[:len(workers)]]
        forager = halls[hall][best["entry"]]
        o3b_pool = [e["brain"] for e in build_pool(rec["kept"]["brains"], rec["paths"])]
        # a worker net is a forager-shaped net; Z3's brains are one net each (no memory net of their own)
        items = ([("assembled", i, forager.with_worker(w.with_worker(None).with_memory(None))) for i, w in enumerate(workers)]
                 + [("assembled-20", i, f.with_worker(w.with_worker(None).with_memory(None)))
                    for i, (f, w) in enumerate(zip(top, workers))]
                 + [("o3b", i, b) for i, b in enumerate(o3b_pool)]
                 + [("z3", i, w) for i, w in enumerate(workers)]
                 + [("forager", i, f) for i, f in enumerate(top)])
        seeds = scenario_seeds(a.round, s["scenarios"])
        rows = race_all(ex, items, world, seeds, ticks, founders)
    saved = {"pick_round": a.pick_round, "round": a.round, "best": f"{best['nursery']} entry {best['entry']}",
             "pick_rows": pick_rows, "rows": rows, "world_from": rec["paths"]["brains r3 n0"]}
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
