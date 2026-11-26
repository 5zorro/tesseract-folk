"""Head-to-head races of fixed brain pools in chosen worlds (5zorro, 2026-11-21:
"lets do a zero food world then see how its best brains fare in a world
with food and occupations").

Each pool (a folder `load_brain_pool` reads, e.g. one `o2_race_loop.py
--export` wrote) races in each world (the rules of a snapshot, via
o2_race.world_of) on the same shared scenarios (o2_race.race_brains: clonal
worlds, common random numbers). Scenario seeds are new (SEED_BASE + 9000 + i),
so no pool has raced them before. Per world and pool: mean over brains of
optional attendance, fed to mate, collapses and the eat_pack share, each with
its standard error over brains; and, luck removed, Spearman of attendance
with fed and with collapses over every raced brain in that world.

    python scripts/o2_head_to_head.py --dims 4
    python scripts/o2_head_to_head.py --report-only --csv runs/o2-h2h-4d.json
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
from o2_floor import spearman  # noqa: E402
from o2_race import SEED_BASE, race_brains, world_of  # noqa: E402

CHUNK = 5            # brains per task, so the last wave doesn't idle (fourth review's gap)


def defaults(dims: int) -> tuple[dict, dict]:
    """The worlds (rung B's, the zero-food loop's) and pools for one dimension."""
    d = f"{dims}d"
    worlds = {"rung B": f"snapshots/o2-loopB-{d}/shared/r0-n0", "zero food": f"snapshots/o2-loopZ-{d}/shared/r0-n0"}
    pools = {"start": f"snapshots/o2-rungB-start-{d}", "rung B best": f"snapshots/o2-loopB-best-{d}",
             "zero-food best": f"snapshots/o2-loopZ-best-{d}", "zero-food control": f"snapshots/o2-loopZ-control-{d}"}
    return worlds, pools


def pairs(items: list[str]) -> dict:
    out = {}
    for item in items:
        name, _, path = item.partition("=")
        if not path:
            raise SystemExit(f"expected NAME=PATH, got {item!r}")
        if name in out:
            raise SystemExit(f"{name!r} is named twice")
        out[name] = path
    return out


def play(task: tuple) -> list[dict]:
    world_name, world_path, pool_name, pool_path, lo, hi, seeds, ticks, founders = task
    world = world_of(ROOT / world_path)
    entries = [{"brain": e["brain"], "merit": float("nan")} for e in load_brain_pool(ROOT / pool_path)[lo:hi]]
    rows = race_brains(pool_name, entries, world, seeds, ticks, founders)
    for r in rows:
        r.update(world=world_name, pool=pool_name, entry=r["entry"] + lo)
    return rows


def brain_means(rows: list[dict]) -> list[dict]:
    keys = sorted({(r["world"], r["pool"], r["entry"]) for r in rows})
    out = []
    for w, p, e in keys:
        here = [r for r in rows if (r["world"], r["pool"], r["entry"]) == (w, p, e)]
        eats = sum(r["eats"] for r in here)
        out.append({"world": w, "pool": p, "entry": e,
                    "optional": float(np.nanmean([r["optional"] for r in here])),
                    "fed": float(np.nanmean([r["fed"] for r in here])),
                    "collapses": float(np.nanmean([r["collapses"] for r in here])),
                    "eat_pack": sum(r["eats_pack"] for r in here) / eats if eats else float("nan")})
    return out


def report(saved: dict) -> None:
    s = saved["settings"]
    print(f"{s['dims']}D, {s['scenarios']} scenarios x {s['ticks']} ticks, {s['founders']} founders; pools {s['pools']}")
    means = brain_means(saved["rows"])
    for world in s["worlds"]:
        here = [m for m in means if m["world"] == world]
        print(f"\n=== in the {world} world ({s['worlds'][world]}): mean +- se over brains ===")
        print(f"{'pool':18s} {'n':>3s} {'attendance':>15s} {'fed':>15s} {'collapses':>15s} {'eat_pack':>9s}")
        for pool in s["pools"]:
            b = [m for m in here if m["pool"] == pool]
            if not b:
                continue
            cells = []
            for k in ("optional", "fed", "collapses"):
                v = np.array([m[k] for m in b], float)
                v = v[np.isfinite(v)]
                se = np.std(v, ddof=1) / np.sqrt(len(v)) if len(v) > 1 else float("nan")
                cells.append(f"{np.mean(v) if len(v) else float('nan'):7.3f} +-{se:6.3f}")
            print(f"{pool:18s} {len(b):3d} " + " ".join(f"{c:>15s}" for c in cells)
                  + f" {np.nanmean([m['eat_pack'] for m in b]):9.4f}")
        ok = [m for m in here if all(np.isfinite(m[k]) for k in ("optional", "fed", "collapses"))]
        att = [m["optional"] for m in ok]
        print(f"does attending pay here? Spearman attendance vs fed {spearman(att, [m['fed'] for m in ok]):+.2f}"
              f" / vs collapses {spearman(att, [m['collapses'] for m in ok]):+.2f} ({len(ok)} of {len(here)} brains)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, default=4)
    ap.add_argument("--worlds", nargs="+", default=None, help="NAME=SNAPSHOT (default: rung B and zero food)")
    ap.add_argument("--pools", nargs="+", default=None, help="NAME=FOLDER (default: start, rung B best, "
                    "zero-food best and control)")
    ap.add_argument("--scenarios", type=int, default=8)
    ap.add_argument("--ticks", type=int, default=1200)
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--csv", default=None, help="default runs/o2-h2h-<dims>d.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    csv = ROOT / (a.csv or f"runs/o2-h2h-{a.dims}d.json")
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    worlds, pools = defaults(a.dims)
    worlds = pairs(a.worlds) if a.worlds else worlds
    pools = pairs(a.pools) if a.pools else pools
    seeds = [SEED_BASE + 9000 + i for i in range(a.scenarios)]
    tasks = []
    for wn, wp in worlds.items():
        for pn, pp in pools.items():
            n = len(load_brain_pool(ROOT / pp))
            tasks += [(wn, wp, pn, pp, lo, min(lo + CHUNK, n), seeds, a.ticks, a.founders) for lo in range(0, n, CHUNK)]
    print(f"head to head: {len(tasks)} tasks ({len(worlds)} worlds x {len(pools)} pools)", flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        rows = [r for part in pool.map(play, tasks) for r in part]
    saved = {"settings": {"dims": a.dims, "worlds": worlds, "pools": pools, "scenarios": a.scenarios,
                          "ticks": a.ticks, "founders": a.founders, "seeds": seeds}, "rows": rows}
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
