"""Mutation-load check for 4D (relay item Z4; 5zorro's Shelf Z-a answer, 2026-11-29: "cheap
check first"). Does a child made with 120 mutations attend clearly less than one made with 30?

Z3's 4D ladder (docs/plan-occupations.md, "Item Z") started at 120 mutations a child and lost to
the fixed loop (30). This takes Z3's 4D round-1 kept pool (the brains arm's 20 best racers of
round 1, `runs/relay-Z/z3-4d.json`) and makes --children children from random pairs of distinct
parents, as a nursery birth does (crossover, then mutation), three ways from the same draws:
0 mutations (crossover only), 30 and 120. The same uniform and normal draws are used for each, so
the 30-mutation weights are a subset of the 120 ones. Mutation count is the base rate
(`mutations_per_birth` / the net's weights) without the lineage factor (`mutation_lineage`, which
scales it by 1/4..4 in a nursery by the ancestors' collapse rate).

Parents and children are raced as the loop races (`o2_race.race_brains`, clonal worlds) in the
loop's world (`z_calibrate.world`) at --scales (round 1's hunger x0.528, and x1.0), on round 1's
scenarios. The report gives each kind's attendance, fed and collapses, child minus its parents'
mean, and 120 minus 30 paired by child (mean and SE over children).

    python scripts/z4_mutation_load.py
    python scripts/z4_mutation_load.py --report-only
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

from sim import Config  # noqa: E402
from sim.brain import Brain  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race import race_brains  # noqa: E402
from o2_race_loop import brain_means, build_pool, scenario_seeds  # noqa: E402
import z_calibrate  # noqa: E402

KINDS = (0, 30, 120)          # mutations per child (0 = crossover only)
BASE = Config()               # mutation_scale and mutation_rate: the defaults Z3 used (not in its --set)


def child(p: Brain, q: Brain, i: int, mutations: int) -> Brain:
    """Child i of p and q: crossover from draw [74, i], mutation from draw [75, i]."""
    kid = Brain.crossover(p, q, np.random.default_rng([74, i]))
    if mutations == 0:
        return kid
    rate = kid.mutation_rate(BASE.mutation_rate, mutations)
    return kid.mutate(rate, BASE.mutation_scale, np.random.default_rng([75, i]), kid.memory_rate(rate, mutations))


def play(task: tuple) -> list[dict]:
    label, idx, brain, rules, seeds, ticks, founders, scale = task
    rows = race_brains(label, [{"brain": brain, "merit": float("nan")}], rules, seeds, ticks, founders)
    for r in rows:
        r.update(entry=idx, scale=scale)
    return rows


def report(saved: dict) -> None:
    rows, pairs = saved["rows"], saved["pairs"]
    for scale in saved["scales"]:
        mine = [r for r in rows if r["scale"] == scale]
        m = {}
        for b in brain_means(mine):
            m[(b["nursery"], b["entry"])] = b
        print(f"\nhunger x{scale}: {len(pairs)} children per kind, {len(saved['seeds'])} scenarios")
        print(f"{'kind':<14}{'attend':>8}{'fed':>8}{'colls':>8}{'att-par':>9}{'SE':>7}")
        par = {k: m[("parent", k)] for k in range(saved["n_parents"])}
        print(f"{'parents':<14}{np.mean([b['optional'] for b in par.values()]):>8.3f}"
              f"{np.mean([b['fed'] for b in par.values()]):>8.3f}{np.mean([b['collapses'] for b in par.values()]):>8.2f}")
        att = {}
        for kind in saved["kinds"]:
            kids = [m[(f"m{kind}", i)] for i in range(len(pairs))]
            a = np.array([b["optional"] for b in kids])
            pm = np.array([(par[p]["optional"] + par[q]["optional"]) / 2 for p, q in pairs])
            d = a - pm
            att[kind] = a
            print(f"{'m' + str(kind):<14}{a.mean():>8.3f}{np.mean([b['fed'] for b in kids]):>8.3f}"
                  f"{np.mean([b['collapses'] for b in kids]):>8.2f}{d.mean():>+9.3f}{d.std(ddof=1) / np.sqrt(len(d)):>7.3f}")
        for hi, lo in ((120, 30), (30, 0), (120, 0)):
            d = att[hi] - att[lo]
            se = d.std(ddof=1) / np.sqrt(len(d))
            print(f"  attend m{hi} - m{lo}: {d.mean():+.3f} (SE {se:.3f}, z {d.mean() / se:.2f}; "
                  f"{int((d < 0).sum())} of {len(d)} children lower)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--z3", default="runs/relay-Z/z3-4d.json")
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--children", type=int, default=60)
    ap.add_argument("--scales", type=float, nargs="+", default=[0.528, 1.0])
    ap.add_argument("--csv", default="runs/relay-Z/z4-mutation-load.json")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    z3 = json.loads((ROOT / a.z3).read_text())
    s, rec = z3["settings"], next(r for r in z3["rounds"] if r["round"] == a.round)
    assert s["dims"] == 4
    parents = [e["brain"] for e in build_pool(rec["kept"]["brains"], rec["paths"])]
    rng = np.random.default_rng([73, a.round])
    pairs = [tuple(int(x) for x in rng.choice(len(parents), 2, replace=False)) for _ in range(a.children)]
    world_args = argparse.Namespace(food=s["food"], posts=s["posts"], wage=s["wage"], meal_breaks=s["meal_breaks"],
                                    set=s["set"])
    seeds = scenario_seeds(a.round, s["scenarios"])
    tasks = []
    for scale in a.scales:
        rules = z_calibrate.world(4, world_args, scale)
        tasks += [("parent", k, b, rules, seeds, s["race_ticks"], s["founders"], scale) for k, b in enumerate(parents)]
        for kind in KINDS:
            tasks += [(f"m{kind}", i, child(parents[p], parents[q], i, kind), rules, seeds, s["race_ticks"],
                       s["founders"], scale) for i, (p, q) in enumerate(pairs)]
    print(f"{len(tasks)} brain races ({len(parents)} parents + {a.children} x {len(KINDS)} children, "
          f"{len(a.scales)} hungers) x {len(seeds)} scenarios", flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        rows = [r for part in ex.map(play, tasks) for r in part]
    saved = {"source": a.z3, "round": a.round, "scales": a.scales, "kinds": list(KINDS), "pairs": pairs,
             "n_parents": len(parents), "seeds": seeds, "rows": rows}
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
