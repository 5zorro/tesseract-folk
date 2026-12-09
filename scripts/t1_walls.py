"""Relay item T1c (docs/plan-sidescroller.md rung 1): warm brains meet walls for the first time.

Z3's 2D hall (`snapshots/z3-best-2d`, workers bred in item Z's zero-food world) raced in that same
world (z_calibrate.world at hunger --scale, as scripts/view.py builds it), in clonal worlds (every
founder runs one hall entry; o2_race.clonal_world), with Config.walls off, "border" and "rooms".
Per walls setting, over entries x seeds: blocked moves and collapses per 1,000 NPC-ticks, the
mean population, and the founders' own collapses per 1,000 founder-ticks (item E1: pools that
breed differently crowd their worlds differently, so only the founders compare on equal numbers). Nothing is trained; the brains have never met a wall.

    python scripts/t1_walls.py --out runs/relay-T1/walls-2d-x06.json        (the recorded run, 2026-12-05)
    python scripts/t1_walls.py --report-only --out runs/relay-T1/walls-2d-x06.json

Card E1-b option b (2026-12-08): the posts' walk goes around walls by default since then
(Config.walk_around_walls); `--set walk_around_walls=false` measures the straight walk, as T1c, E1 and
WL step 0 did. `--walls rooms border` limits the arms.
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
    """One clonal world: (pool, entry, walls, seed, ticks, scale, founders[, overrides]) -> its counts."""
    import o5b_calibrate
    import z_calibrate
    from m3_ladder import ROOT
    from o2_race import clonal_world
    from sim.nursery import load_brain_pool
    # overrides optional: relay item WL's probe (runs/relay-WL/probe_walk.py, local) calls with the 7-tuple
    pool, k, walls, seed, ticks, scale, founders, *extra = task
    d = o5b_calibrate.parser().parse_args([])   # the measured world's defaults, as the viewer builds it
    d.wage = d.base_wage
    rules = {**z_calibrate.world(2, d, scale), "walls": walls, **(extra[0] if extra else {})}
    brain = load_brain_pool(ROOT / pool)[k]["brain"]
    sim = clonal_world(rules, seed, founders if founders else d.founders, brain, log_every=ticks + 1)
    P = sim.pop
    founder_ids = np.sort(P.id[P.live(sim.index)])      # item E1: founders only, so pools that breed
    last = np.zeros(founder_ids.size, dtype=np.int64)   # differently compare on equal numbers
    npc_ticks = founder_ticks = 0
    for _ in range(ticks):                       # one stats window for the whole run (log_every > ticks)
        sim.step()
        live = P.live(sim.index)
        npc_ticks += int(live.size)
        found = live[np.isin(P.id[live], founder_ids)]
        founder_ticks += int(found.size)
        last[np.searchsorted(founder_ids, P.id[found])] = P.collapses[found]   # a founder's count only grows
    w = sim.stats.window
    return {"entry": k, "walls": walls, "seed": seed, "npc_ticks": npc_ticks,
            "blocked": int(w.get("blocked_moves", 0)), "collapses": int(w.get("collapses", 0)),
            "population": npc_ticks / ticks, "founder_ticks": founder_ticks,
            "founder_collapses": int(last.sum())}


def se(per: np.ndarray) -> float:
    """The standard error of a mean over worlds."""
    return per.std(ddof=1) / np.sqrt(len(per)) if len(per) > 1 else float("nan")


def founder_column(r: list[dict]) -> str:
    """The founders' own collapses per 1,000 founder-ticks (item E1; runs before it lack the count)."""
    if not all("founder_ticks" in x for x in r):
        return f" {'n/a':>12}"
    per = np.array([1000 * x["founder_collapses"] / max(x["founder_ticks"], 1) for x in r])
    return f" {per.mean():>12.2f} {se(per):>6.2f}"


def report(rows: list[dict]) -> str:
    out = [f"{'walls':<8} {'worlds':>6} {'blocked/1k':>11} {'collapses/1k':>13} {'(se)':>7} {'mean pop':>9}"
           f" {'founders/1k':>12} {'(se)':>6}"]
    for walls in WALLS:
        r = [x for x in rows if x["walls"] == walls]
        if not r:
            continue
        per = np.array([1000 * x["collapses"] / max(x["npc_ticks"], 1) for x in r])
        blocked = 1000 * sum(x["blocked"] for x in r) / max(sum(x["npc_ticks"] for x in r), 1)
        out.append(f"{walls or 'none':<8} {len(r):>6} {blocked:>11.1f} {per.mean():>13.2f} "
                   f"{se(per):>7.2f} "
                   f"{np.mean([x['population'] for x in r]):>9.1f}" + founder_column(r))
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
    ap.add_argument("--walls", nargs="+", default=["none", "border", "rooms"], choices=("none", "border", "rooms"),
                    help="the walls arms to run")
    ap.add_argument("--set", default="", metavar="K=V,...", help="Config overrides for every world")
    ap.add_argument("--out", required=True)
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if a.report_only:
        if not out.exists():
            sys.exit(f"no results at {out}: run without --report-only first")
        print(report(json.loads(out.read_text(encoding="utf-8"))["rows"]))
        return
    from sim.config import parse_overrides
    extra = parse_overrides(a.set)
    arms = ["" if w == "none" else w for w in a.walls]
    tasks = [(a.pool, k, walls, seed, a.ticks, a.scale, a.founders, extra)
             for walls in arms for k in range(a.entries) for seed in range(a.seeds)]
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        rows = list(ex.map(one, tasks))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"settings": vars(a), "rows": rows}, indent=1), encoding="utf-8")
    print(report(rows))


if __name__ == "__main__":
    main()
