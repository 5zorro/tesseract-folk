"""Relay item T1c (docs/plan-sidescroller.md rung 1): warm brains meet walls for the first time.

Z3's 2D hall (`snapshots/z3-best-2d`, workers bred in item Z's zero-food world) raced in that same
world (z_calibrate.world at hunger --scale, as scripts/view.py builds it), in clonal worlds (every
founder runs one hall entry; o2_race.clonal_world), with Config.walls off, "border" and "rooms".
Per walls setting, over entries x seeds: blocked moves and collapses per 1,000 NPC-ticks, and the
mean population. Nothing is trained; the brains have never met a wall.

    python scripts/t1_walls.py --out runs/relay-T1/walls-2d-x06.json        (the recorded run, 2026-12-05)
    python scripts/t1_walls.py --report-only --out runs/relay-T1/walls-2d-x06.json
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402

WALLS = ("", "border", "rooms")


def one(task: tuple) -> dict:
    """One clonal world: (pool, entry, walls, seed, ticks, scale, founders) -> its counts."""
    import o5b_calibrate
    import z_calibrate
    from m3_ladder import ROOT
    from o2_race import clonal_world
    from sim.nursery import load_brain_pool
    pool, k, walls, seed, ticks, scale, founders = task
    d = o5b_calibrate.parser().parse_args([])   # the measured world's defaults, as the viewer builds it
    d.wage = d.base_wage
    rules = {**z_calibrate.world(2, d, scale), "walls": walls}
    brain = load_brain_pool(ROOT / pool)[k]["brain"]
    sim = clonal_world(rules, seed, founders if founders else d.founders, brain, log_every=ticks + 1)
    npc_ticks = 0
    for _ in range(ticks):                       # one stats window for the whole run (log_every > ticks)
        sim.step()
        npc_ticks += int(sim.pop.live(sim.index).size)
    w = sim.stats.window
    return {"entry": k, "walls": walls, "seed": seed, "npc_ticks": npc_ticks,
            "blocked": int(w.get("blocked_moves", 0)), "collapses": int(w.get("collapses", 0)),
            "population": npc_ticks / ticks}


def report(rows: list[dict]) -> str:
    out = [f"{'walls':<8} {'worlds':>6} {'blocked/1k':>11} {'collapses/1k':>13} {'(se)':>7} {'mean pop':>9}"]
    for walls in WALLS:
        r = [x for x in rows if x["walls"] == walls]
        if not r:
            continue
        per = np.array([1000 * x["collapses"] / max(x["npc_ticks"], 1) for x in r])
        blocked = 1000 * sum(x["blocked"] for x in r) / max(sum(x["npc_ticks"] for x in r), 1)
        out.append(f"{walls or 'none':<8} {len(r):>6} {blocked:>11.1f} {per.mean():>13.2f} "
                   f"{(per.std(ddof=1) / np.sqrt(len(per)) if len(per) > 1 else float('nan')):>7.2f} "
                   f"{np.mean([x['population'] for x in r]):>9.1f}")
    return "\n".join(out)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pool", default="snapshots/z3-best-2d")
    ap.add_argument("--entries", type=int, default=8, help="the hall's first N entries")
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--ticks", type=int, default=3000)
    ap.add_argument("--scale", type=float, default=0.6, help="hunger scale (x0.3, the viewer's default, has no "
                    "collapses to compare; measured in a pilot)")
    ap.add_argument("--founders", type=int, default=0, help="0: o5b_calibrate's default")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if a.report_only:
        if not out.exists():
            sys.exit(f"no results at {out}: run without --report-only first")
        print(report(json.loads(out.read_text(encoding="utf-8"))["rows"]))
        return
    tasks = [(a.pool, k, walls, seed, a.ticks, a.scale, a.founders)
             for walls in WALLS for k in range(a.entries) for seed in range(a.seeds)]
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        rows = list(ex.map(one, tasks))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"settings": vars(a), "rows": rows}, indent=1), encoding="utf-8")
    print(report(rows))


if __name__ == "__main__":
    main()
