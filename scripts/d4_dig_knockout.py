"""Dig knock-out race (relay item D4; 5zorro's Shelf D-b answer, 2026-11-29: "knock-out,
then maybe rerun"). Is burying selected for itself, riding along with being fed, or luck?

D3's potty rounds (docs/plan-occupations.md, "Potty rounds") raised burying in 2D's brains
arm. This takes round 3's brains-arm brains that bury (buried > --min-buried, 16 of 120 in
D3) and races each twice on round 3's own scenarios in round 3's world: intact, and with
the dig output forced off (its output row's weights zeroed and its bias -1e9, so its
chance is exactly 0; newborns inherit it, and mutation can't bring it back). The knock-out
lives here, not in `sim/` or a world rule.

Readings (the item's): selected for itself = dig off gives more collapses (founders, or the
world's potty collapses) with fed unchanged; hitchhiking = fed drops; luck = no change.
Each is judged by brain: off minus intact, mean over the scenarios, then mean and SE over
the brains. The intact race must reproduce D3's saved brain means (same code rules:
fingerprints unchanged since), which the report checks.

    python scripts/d4_dig_knockout.py
    python scripts/d4_dig_knockout.py --report-only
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

from sim.brain import Brain  # noqa: E402
from sim.snapshot import load_snapshot  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race import race_brains, world_of  # noqa: E402
from o2_race_loop import brain_means, merit_of, scenario_seeds  # noqa: E402

OFF_BIAS = -1e9     # far below any logit: exp() of it is exactly 0 after the max is taken off
KEYS = ("fed", "collapses", "optional", "buried", "potty_share")


def dig_off(brain: Brain, dig: int) -> Brain:
    """`brain` with output `dig` silenced (the worker net's too, if it has one)."""
    w2, b2 = brain.w2.copy(), brain.b2.copy()
    w2[dig] = 0.0
    b2[dig] = OFF_BIAS
    worker = dig_off(brain.worker, dig) if brain.worker is not None else None
    return Brain(brain.w1.copy(), brain.b1.copy(), w2, b2, brain.memory, worker)


def one(task: tuple) -> list[dict]:
    label, path, entry, arm, world, seeds, ticks, founders = task
    e = load_snapshot(Path(path), log_every=10**9).hall_of_fame[entry]
    brain = e["brain"]
    if arm == "off":
        sim_actions = load_snapshot(Path(path), log_every=10**9).actions
        assert sim_actions[-1] == "dig", sim_actions
        brain = dig_off(brain, len(sim_actions) - 1)
    rows = race_brains(f"{arm}|{label}", [{"brain": brain, "merit": merit_of(e)}], world, seeds, ticks, founders)
    for r in rows:
        r["entry"] = entry
    return rows


def world_collapses(rows: list[dict], cause: str) -> float:
    """Mean over scenarios of the world's collapses of `cause` (every NPC, newborns too)."""
    return float(np.mean([r.get(f"collapse_{cause}", 0) for r in rows]))


def report(saved: dict) -> None:
    rows, d3 = saved["rows"], {(b["nursery"], b["entry"]): b for b in saved["d3_brains"]}
    by = {}
    for r in rows:
        arm, label = r["nursery"].split("|", 1)
        by.setdefault((label, r["entry"]), {}).setdefault(arm, []).append(r)
    keys = sorted(by)
    print(f"{len(keys)} brains x {len(by[keys[0]]['intact'])} scenarios, round {saved['round']}, "
          f"buried > {saved['min_buried']}")
    # 1. the intact race reproduces D3's saved means
    worst = 0.0
    for k in keys:
        m = brain_means(by[k]["intact"])[0]
        worst = max(worst, max(abs(m[x] - d3[k][x]) for x in ("fed", "collapses", "optional")))
    print(f"intact vs D3's saved brain means: largest difference {worst:.2e} (fed, collapses, optional)")
    # 2. the knock-out worked
    dug = sum(r["holes_dug"] for k in keys for r in by[k]["off"])
    print(f"dig off: holes dug {dug} (must be 0); intact: {sum(r['holes_dug'] for k in keys for r in by[k]['intact'])}")
    # 3. paired by brain: off minus intact
    print(f"\n{'measure':<22}{'intact':>10}{'off':>10}{'off-int':>10}{'SE':>9}{'z':>7}  brains up/down")
    table = {}
    for name, f in (("fed", lambda rs: brain_means(rs)[0]["fed"]),
                    ("collapses (founders)", lambda rs: brain_means(rs)[0]["collapses"]),
                    ("attendance", lambda rs: brain_means(rs)[0]["optional"]),
                    ("buried", lambda rs: brain_means(rs)[0]["buried"]),
                    ("world potty colls", lambda rs: world_collapses(rs, "potty")),
                    ("world all colls", lambda rs: sum(world_collapses(rs, c) for c in
                                                       {k[len("collapse_"):] for k in rs[0] if k.startswith("collapse_")})),
                    ("accidents", lambda rs: float(np.mean([r["accidents"] for r in rs]))),
                    ("poop actions", lambda rs: float(np.mean([r["poops"] for r in rs]))),
                    ("hole poops", lambda rs: float(np.mean([r["hole_poops"] for r in rs])))):
        a = np.array([f(by[k]["intact"]) for k in keys])
        b = np.array([f(by[k]["off"]) for k in keys])
        d = b - a
        se = d.std(ddof=1) / np.sqrt(len(d))
        z = d.mean() / se if se > 0 else float("nan")
        table[name] = {"intact": a.mean(), "off": b.mean(), "diff": d.mean(), "se": se}
        print(f"{name:<22}{a.mean():>10.4f}{b.mean():>10.4f}{d.mean():>+10.4f}{se:>9.4f}{z:>7.2f}"
              f"  {int((d > 0).sum())}/{int((d < 0).sum())}")
    fed, col, pot = table["fed"], table["collapses (founders)"], table["world potty colls"]
    up = col["diff"] > 2 * col["se"] or pot["diff"] > 2 * pot["se"]
    fed_drop = fed["diff"] < -2 * fed["se"]
    reading = ("hitchhiking (fed drops)" if fed_drop else
               "selected for itself (collapses up, fed unchanged)" if up else "luck / no effect (neither moves)")
    print(f"\nreading (the item's rule, 2 SE): {reading}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--d3", default="runs/relay-D/d3/potty-pain-2d.json")
    ap.add_argument("--round", type=int, default=3)
    ap.add_argument("--min-buried", type=float, default=0.005)
    ap.add_argument("--csv", default="runs/relay-D/d4/knockout-2d.json")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    d3 = json.loads((ROOT / a.d3).read_text())
    s, rec = d3["settings"], next(r for r in d3["rounds"] if r["round"] == a.round)
    chosen = [b for b in rec["brains"] if b["nursery"].startswith("brains ") and b["buried"] > a.min_buried]
    world = world_of(Path(rec["paths"]["brains r%d n0" % a.round]))   # as run_round: the first nursery's rules
    seeds = scenario_seeds(a.round, s["scenarios"])
    tasks = [(b["nursery"], rec["paths"][b["nursery"]], b["entry"], arm, world, seeds, s["race_ticks"], s["founders"])
             for b in chosen for arm in ("intact", "off")]
    print(f"{len(chosen)} brains x 2 arms x {len(seeds)} scenarios x {s['race_ticks']} ticks", flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        rows = [r for part in ex.map(one, tasks) for r in part]
    csv.parent.mkdir(parents=True, exist_ok=True)
    saved = {"round": a.round, "min_buried": a.min_buried, "source": a.d3, "seeds": seeds, "rows": rows,
             "d3_brains": chosen}
    csv.write_text(json.dumps(saved))
    report(saved)


if __name__ == "__main__":
    main()
