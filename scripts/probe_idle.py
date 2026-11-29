"""Why idle hunger moved nothing (relay item H, 2026-11-28). The idle-hunger ladder
(`density_ladder.py --lever idle_hunger_multiplier`, 2026-11-26) found no response in
any dimension. Idle hunger only bites when an NPC stands still longer than
`idle_grace_ticks` (5) without doing anything that counts as busy, so this counts how
often that happens.

Runs `density_ladder.py`'s worlds (one tile side per dimension, its nurseries, floor 30
as in the lever ladders) and reports, over the late half:

- idle share: alive NPC-ticks with `idle_streak` past the grace, so hunger runs at the
  multiplier;
- the multiplier's share of all nutrient loss: idle x (m - 1) / (1 + idle x (m - 1));
- idle streaks past the grace: how many start per 1,000 NPC-ticks and their mean ticks past the grace
  (streaks that began before the late half add ticks but no start, so the mean is a little high).

    python scripts/probe_idle.py                       # 2D L=16, 3D L=10, 4D L=7 and L=8
    python scripts/probe_idle.py --tiles 3:8 4:6 --seeds 2 --ticks 6000
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import Config, Simulation  # noqa: E402
from sim.nursery import load_brain_pool, seed_brains  # noqa: E402
from density_ladder import LADDER, ROOT, overrides  # noqa: E402
from sweep import RESEARCH_DEFAULTS  # noqa: E402


def job(task: tuple) -> dict:
    dims, side, source, seed, ticks, floor = task
    opts = argparse.Namespace(patches=1, floor=floor, cap=4000, founders=30, extra={})
    cfg = Config(**{**overrides(dims, side, opts), **RESEARCH_DEFAULTS, "seed": seed})
    sim = Simulation(cfg)
    seed_brains(sim, load_brain_pool(ROOT / source))
    grace, mult = cfg.idle_grace_ticks, cfg.idle_hunger_multiplier
    npc_ticks = idle = starts = 0
    pops = []
    for t in range(ticks):
        sim.batch.step()
        if t < ticks // 2:
            continue
        P = sim.batch.pop
        alive = np.flatnonzero(P.alive)
        s = P.idle_streak[alive]
        npc_ticks += alive.size
        idle += int((s > grace).sum())
        starts += int((s == grace + 1).sum())        # a streak just crossed the grace
        pops.append(alive.size)
    share = idle / max(npc_ticks, 1)
    return {"dims": dims, "side": side, "source": Path(source).name, "seed": seed, "npc_ticks": npc_ticks,
            "idle": idle, "starts": starts, "pop": float(np.mean(pops)), "mult": mult, "share": share}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tiles", nargs="+", default=["2:16", "3:10", "4:7", "4:8"], metavar="DIMS:SIDE")
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--ticks", type=int, default=10_000)
    ap.add_argument("--floor", type=int, default=30, help="top-up floor (the lever ladders used 30)")
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    tiles = [tuple(int(x) for x in t.split(":")) for t in a.tiles]
    tasks = [(d, side, src, seed, a.ticks, a.floor) for d, side in tiles for src in LADDER[d][3]
             for seed in range(a.seeds)]
    with ProcessPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(job, tasks))
    print(f"\nIdle hunger exposure, late half of {a.ticks} ticks, floor {a.floor}")
    print(f"{'dims':>4} {'side':>4} {'nursery':>28} {'pop':>6} {'idle':>6} {'m share':>7} {'streaks':>7} {'len':>5}")
    for d, side in tiles:
        for src in LADDER[d][3]:
            rs = [r for r in rows if (r["dims"], r["side"], r["source"]) == (d, side, Path(src).name)]
            nt, idle, starts = (sum(r[k] for r in rs) for k in ("npc_ticks", "idle", "starts"))
            share, m = idle / max(nt, 1), rs[0]["mult"]
            loss = share * (m - 1) / (1 + share * (m - 1))
            print(f"{d:>4} {side:>4} {Path(src).name:>28} {np.mean([r['pop'] for r in rs]):6.0f} {share:6.1%} "
                  f"{loss:7.1%} {1000 * starts / max(nt, 1):7.2f} {idle / max(starts, 1):5.1f}")


if __name__ == "__main__":
    main()
