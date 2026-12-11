"""Relay item HU4 step HU4d: where breeding breaks for the hunters (the AI-LLM's probe). A birth needs two NPCs that
can mate (adult, body >= `reproduce_min_mass`, health > 0.5, past the cooldown: `reference._can_mate`), on the same
cell or one step apart, both having signalled `mate` within `mate_window` ticks. This counts each link on one run,
over the late half, per pool, **in 2D only** (the hunting world, the forager pools and their world are 2D's):

- ready: the share of adult NPC-ticks that can mate ("fed to mate" plus the health and cooldown terms);
- chose: the share of ready NPC-ticks whose brain picked `mate` (`Batch.decide_all`, before the reaction queue);
- took: the share of ready NPC-ticks whose `mate` was the action taken (after the queue, `Batch.queued`);
- near: the share of ready NPC-ticks with another ready NPC in reach (the cell and its face neighbours), at the start
  of the tick (mating itself pairs by the cells after the moves, so this is the chance of meeting, not the rule);
- took and near: both at once (a birth also needs the partner to have signalled);
- births per 1,000 NPC-ticks.

Worlds: the hunting world (`hu2_ladder.world_rules`, --creatures of kind A, wild food off, hunger x1) for each --pools
entry (a snapshot folder or `random`), and with --forager the 2D forager pools (`m3_ladder.NURSERIES`) in the plain
world with wild food, the known case where these NPCs breed.

    python scripts/hu4_mate_probe.py --pools random snapshots/hu4-gym-2d-d snapshots/hu4-nursery-2d-c64r2-s101 \
        --creatures 64 --forager --out runs/relay-HU4/mate-probe-2d.json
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

from hu2_ladder import LOG_EVERY, RANDOM, world_rules  # noqa: E402
from m3_ladder import NURSERIES, ROOT  # noqa: E402
from o2_check import rules  # noqa: E402
from sweep import Run  # noqa: E402

KEYS = ("adult", "ready", "chose", "took", "near", "took_near")


def links(ready: np.ndarray, chose: np.ndarray, took: np.ndarray, cells: list[tuple],
          reach: list[set]) -> dict:
    """One tick's counts. ready/chose/took: bools per NPC; cells: each NPC's cell; reach: each NPC's cell and its
    face neighbours. `near` counts a ready NPC with another ready NPC whose cell is in its reach."""
    ready_cells: dict = {}
    for i in np.flatnonzero(ready):
        ready_cells.setdefault(cells[i], []).append(i)
    near = np.zeros(len(cells), dtype=bool)
    for i in np.flatnonzero(ready):
        near[i] = any(j != i for c in reach[i] for j in ready_cells.get(c, ()))
    return {"ready": int(ready.sum()), "chose": int((ready & chose).sum()), "took": int((ready & took).sum()),
            "near": int(near.sum()), "took_near": int((took & near).sum())}


def probe(task: tuple) -> dict:
    label, overrides, seed, ticks = task
    r = Run(dict(overrides), seed, ticks, 0.5, LOG_EVERY)
    sim, batch = r.sim, r.sim.batch
    cfg = sim.cfg
    mate = sim.actions.index("mate")
    seen: dict = {}
    # The hooks: Batch._step calls self.decide_all and then self.queued, so instance attributes set here take over
    # for this world's batch alone (a batch of one); they pass every result through unchanged.
    counts = dict.fromkeys(KEYS, 0)
    counts["npc_ticks"] = 0
    decide, queue = batch.decide_all, batch.queued

    def decide_all(order):
        seen["chose"] = decide(order)
        return seen["chose"]

    def queued(order, decided):
        actions = queue(order, decided)
        if sim.tick > ticks // 2 and order.size:
            P = batch.pop
            adult = P.age[order] >= cfg.adult_age
            ready = batch._able(order)[order]           # the engine's own can-mate rule
            cells = [tuple(int(v) for v in P.pos[s]) for s in order]
            reach = [{c, *sim.world.adjacent(c)} if ready[i] else set() for i, c in enumerate(cells)]
            one = links(ready, seen["chose"] == mate, actions == mate, cells, reach)
            for k, v in one.items():
                counts[k] += v
            counts["adult"] += int(adult.sum())
            counts["npc_ticks"] += int(order.size)
        return actions

    batch.decide_all, batch.queued = decide_all, queued
    births0 = None
    for t in range(ticks):
        r.before_tick()
        if t == ticks // 2:
            births0 = sum(h.get("births", 0) for h in sim.stats.history)
        sim.step()
        r.after_tick()
    counts["births"] = sum(h.get("births", 0) for h in sim.stats.history) - (births0 or 0)
    return {"label": label, "seed": seed, **counts}


def tasks(a) -> list[tuple]:
    out = []
    hunt = world_rules({"dims": 2, "hunger": 1.0, "creatures": f"{a.creatures}+0", "food": 0.0})
    for pool in a.pools:
        o = dict(hunt) if pool == RANDOM else {**hunt, "brains_from": str(ROOT / pool)}
        out += [(f"hunt c{a.creatures} {Path(pool).name}", o, s, a.ticks) for s in range(a.seeds)]
    if a.forager:
        plain = rules(2, "no work", 1.0, 0, 0.0)
        for pool in NURSERIES[2]:
            out += [(f"forage {Path(pool).name[-4:]}", {**plain, "brains_from": str(ROOT / pool)}, s, a.ticks)
                    for s in range(a.seeds)]
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pools", nargs="+", default=[RANDOM])
    ap.add_argument("--creatures", type=int, default=64)
    ap.add_argument("--forager", action="store_true", help="add the 2D forager pools in the plain world")
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--ticks", type=int, default=5000)
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.ticks % (2 * LOG_EVERY):
        ap.error(f"--ticks must be a multiple of {2 * LOG_EVERY}: births are counted from the stats windows "
                 f"(every {LOG_EVERY} ticks), the rest tick by tick, over the late half")
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        rows = list(ex.map(probe, tasks(a)))
    out = ROOT / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"settings": vars(a), "rows": rows}))
    print("late half, summed over seeds; ready per adult NPC-tick, the rest per ready NPC-tick; births per 1,000")
    print(f"{'pool':44s} {'ready':>6s} {'chose':>6s} {'took':>6s} {'near':>6s} {'took+near':>9s} {'births':>7s}")
    for label in dict.fromkeys(r["label"] for r in rows):
        s = {k: sum(r[k] for r in rows if r["label"] == label) for k in (*KEYS, "npc_ticks", "births")}
        rd = max(s["ready"], 1)
        print(f"{label:44s} {s['ready'] / max(s['adult'], 1):6.3f} {s['chose'] / rd:6.3f} {s['took'] / rd:6.3f} "
              f"{s['near'] / rd:6.3f} {s['took_near'] / rd:9.4f} {1000 * s['births'] / max(s['npc_ticks'], 1):7.3f}")


if __name__ == "__main__":
    main()
