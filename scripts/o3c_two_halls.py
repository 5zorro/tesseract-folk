"""An NPC assembled from two halls (relay item O3c; 5zorro's Shelf O3 answer, 2026-11-29:
"assemble from two halls"): the forager from a foraging hall of fame, the worker net from the
zero-food ladder's hall (`WORKERS`: 2D Z3's `snapshots/z3-best-2d`, 4D Z5's `snapshots/z5-best-4d`),
both kept as they are (`worker_net`, `freeze_forager`; docs/plan-occupations.md slice O3),
switched by the shift clock. Does it keep both attending and feeding in rung C's wild-food world? A first step toward 5zorro's manager net (subnets from their
own halls, frozen).

1. **Forager hall** (5zorro: "the leg picks it"): the halls the plans warm-start from
   (`m3_ladder.NURSERIES[dims]`: 2D the M2 pools `hdist ... n100` and `n101`; 4D the M3 pools
   `arena-fixed/persist-n100..n103-r35`). Every brain of them is
   raced alone (one net, a worker copy of itself) on --pick-round's scenarios; the best forager
   is the brain with the highest race fed (fed to mate, the loop's own outcome measure).
2. **Pools raced** on --round's scenarios (different seeds from step 1, so the pick isn't
   scored on the scenarios that chose it), in O3b's world of the same dims (rung C's, wild food,
   `worker_net=true, freeze_forager=true`; the world of O3b's round-3 nursery n0):
   - `assembled`: the best forager with each of the 20 worker brains as its worker net;
   - `assembled-20`: the hall's 20 best racers paired by rank with the 20 worker brains;
   - `o3b`: O3b's round-3 brains-arm kept pool (two nets, the forager frozen since round 0);
   - `z3`: the 20 worker brains alone (the same net forages and works: a worker copy of itself;
     the label is kept from the 2D run, where they were Z3's; in 4D they are Z5's);
   - `forager`: the hall's 20 best racers alone.
   In a race only the 30 founders are scored and they never mutate; newborns' workers do
   (freeze_forager holds the forager only), which the race doesn't score.

    python scripts/o3c_two_halls.py                 # 2D
    python scripts/o3c_two_halls.py --dims 4        # 4D
    python scripts/o3c_two_halls.py --dims 4 --report-only
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import Config, Simulation, work  # noqa: E402
from sim.brain import Brain  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from m3_ladder import NURSERIES, ROOT  # noqa: E402
from o2_race import fit, race_brains, world_of  # noqa: E402
from o2_race_loop import brain_means, build_pool, scenario_seeds  # noqa: E402

WORKERS = {2: "snapshots/z3-best-2d", 4: "snapshots/z5-best-4d"}  # the zero-food ladder's hall per dims (item Z, Z5)
POOLS = ("assembled", "assembled-20", "o3b", "z3", "forager")


class Split:
    """--split (the 4D check after two MISSes, private predictions log "item O3c 4D check"): who
    attends. Per on-shift worker-tick (the `optional` part, as `Attend` counts it), whether the
    worker is a founder or a newborn, and for founders whether it is fed (body mass at least
    reproduce_min_mass, the fed measure's own test), and whether it is within reach of the post (as
    Attend counts it in a world without sandbox)."""

    def __init__(self, sim):
        self.sim = sim
        self.ticks = {k: 0 for k in ("founder_fed", "founder_hungry", "newborn")}
        self.near = dict(self.ticks)

    def after_tick(self) -> None:
        sim, cfg = self.sim, self.sim.cfg
        forced = work.forced_ticks(cfg)
        for n in sim.npcs:
            if not n.alive or n.post < 0:
                continue
            cell, start = sim.posts[int(n.post)]
            offset = (sim.tick - start) % cfg.day_length
            if not forced <= offset < cfg.shift_length:
                continue
            k = "newborn" if n.origin != "" else ("founder_fed" if n.body >= cfg.reproduce_min_mass else "founder_hungry")
            self.ticks[k] += 1
            self.near[k] += int(work.within_reach(np.asarray(n.pos), np.asarray(cell), cfg.size))

    def result(self) -> dict:
        return {f"split_{k}_ticks": v for k, v in self.ticks.items()} | {f"split_{k}_near": v for k, v in self.near.items()}


class MemWatch:
    """--clamp-worker-memory: the mean memory units of on-shift workers (every worker with a post,
    as Attend counts them), per world."""

    def __init__(self, sim):
        self.sim, self.total, self.n = sim, 0.0, 0

    def after_tick(self) -> None:
        sim, cfg, P = self.sim, self.sim.cfg, self.sim.pop
        live = sim._by_id(P.live(sim.index))
        w = live[P.post[live] >= 0]
        if not w.size:
            return
        starts = np.array([t for _, t in sim.posts], dtype=np.int64)
        on = w[(sim.tick - starts[P.post[w]]) % cfg.day_length < cfg.shift_length]
        if on.size:
            self.total = self.total + P.memory[on].sum(axis=0)
            self.n += int(on.size)

    def result(self) -> dict:
        return {"mem_sum": np.atleast_1d(self.total).tolist(), "mem_n": self.n}


def clamp_memory(brains: list, rows: list[dict], mem: slice) -> list:
    """The expert's clamp (private predictions log, "item O3c 4D split"): each brain's memory inputs
    held at its own mean on-shift memory from its own race (rows from MemWatch), folded into b1,
    so the net no longer reads the memory but keeps its own set-point."""
    out = []
    for k, w in enumerate(brains):
        sub = [r for r in rows if r["entry"] == k and r["mem_n"]]
        m_bar = np.sum([r["mem_sum"] for r in sub], axis=0) / sum(r["mem_n"] for r in sub)
        w1 = w.w1.copy()
        b1 = w.b1 + w1[:, mem] @ m_bar
        w1[:, mem] = 0.0
        out.append(Brain(w1, b1, w.w2, w.b2, w.memory, w.worker))
    return out


def one(task: tuple) -> list[dict]:
    label, idx, brain, world, seeds, ticks, founders, watch = task
    rows = race_brains(label, [{"brain": brain, "merit": float("nan")}], world, seeds, ticks, founders, watch=watch)
    for r in rows:
        r["entry"] = idx
    return rows


def race_all(ex, items: list, world: dict, seeds: list, ticks: int, founders: int, watch=None) -> list[dict]:
    tasks = [(label, i, b, world, seeds, ticks, founders, watch) for label, i, b in items]
    return [r for part in ex.map(one, tasks) for r in part]


def split_report(rows: list[dict]) -> None:
    print("\nwho attends (--split; share of on-shift worker-ticks at the post, pooled over worlds; "
          "share of the pool's on-shift worker-ticks in brackets)")
    for name in POOLS:
        sub = [r for r in rows if r["nursery"] == name and "split_newborn_ticks" in r]
        if not sub:
            continue
        cells = []
        total = sum(r[f"split_{k}_ticks"] for r in sub for k in ("founder_fed", "founder_hungry", "newborn"))
        for k in ("founder_fed", "founder_hungry", "newborn"):
            t = sum(r[f"split_{k}_ticks"] for r in sub)
            near = sum(r[f"split_{k}_near"] for r in sub)
            cells.append(f"{k} {near / t if t else float('nan'):.3f} ({t / total if total else float('nan'):.2f})")
        print(f"  {name:<14}" + "   ".join(cells))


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
    split_report(saved["rows"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, default=2, choices=sorted(WORKERS))
    ap.add_argument("--o3b", default=None, help="O3b's rows (default runs/relay-O3/o3b-<dims>d.json)")
    ap.add_argument("--pick-round", type=int, default=9, help="scenario set for the forager pick")
    ap.add_argument("--round", type=int, default=10, help="scenario set for the pools' race")
    ap.add_argument("--csv", default=None, help="default runs/relay-O3/o3c-<dims>d.json")
    ap.add_argument("--lead", type=int, default=None,
                    help="worker_lead_ticks for every race (default: O3b's world's, 10); a check, not a rule change")
    ap.add_argument("--pick-from", default=None, help="reuse the forager pick (its race rows) from this saved csv")
    ap.add_argument("--pools", nargs="+", default=list(POOLS), choices=POOLS, help="which pools to race")
    ap.add_argument("--split", action="store_true", help="also measure who attends (the Split watcher)")
    ap.add_argument("--clamp-worker-memory", action="store_true",
                    help="hold the worker hall's memory inputs at each brain's own mean on-shift memory (raced alone first)")
    ap.add_argument("--zero-worker-memory", action="store_true",
                    help="zero the worker hall's input weights on the memory sense (every pool that uses it)")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    csv = ROOT / (a.csv or f"runs/relay-O3/o3c-{a.dims}d.json")
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    o3b = json.loads((ROOT / (a.o3b or f"runs/relay-O3/o3b-{a.dims}d.json")).read_text())
    s, rec = o3b["settings"], next(r for r in o3b["rounds"] if r["round"] == 3)
    world = world_of(Path(rec["paths"]["brains r3 n0"]))
    assert world["worker_net"] and world["freeze_forager"] and world["dims"] == a.dims
    if a.lead is not None:
        world = {**world, "worker_lead_ticks": a.lead}
    probe = Simulation(Config(**{**world, "seed": 0, "initial_npcs": 1}), log_every=10**9)
    ticks, founders = s["race_ticks"], s["founders"]
    # a hall's label is its nursery number ("n100"): 4D's pool names end in "-r35", so not the last part
    halls = {re.search(r"-(n\d+)", Path(p).name).group(1): [fit(e["brain"].with_worker(None), probe)
                                                           for e in load_brain_pool(ROOT / p)]
             for p in NURSERIES[a.dims]}
    workers = [fit(e["brain"], probe) for e in load_brain_pool(ROOT / WORKERS[a.dims])]
    if a.zero_worker_memory:
        # the 4D last attempt (private predictions log, "item O3c 4D split"): the worker hall's brains
        # ignore the memory inputs, which in an assembled NPC only the forager writes (simulation.decide_all)
        mem = probe.sense_layout()["memory"]
        zeroed = []
        for w in workers:
            w1 = w.w1.copy()
            w1[:, mem] = 0.0
            zeroed.append(Brain(w1, w.b1, w.w2, w.b2, w.memory, w.worker))
        workers = zeroed
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        if a.pick_from:     # the pick's races are the run's longest part, and deterministic
            pick_rows = json.loads((ROOT / a.pick_from).read_text())["pick_rows"]
        else:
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
        # a worker net is a forager-shaped net; the worker hall's brains are one net each (no memory net of their own)
        items = ([("assembled", i, forager.with_worker(w.with_worker(None).with_memory(None))) for i, w in enumerate(workers)]
                 + [("assembled-20", i, f.with_worker(w.with_worker(None).with_memory(None)))
                    for i, (f, w) in enumerate(zip(top, workers))]
                 + [("o3b", i, b) for i, b in enumerate(o3b_pool)]
                 + [("z3", i, w) for i, w in enumerate(workers)]
                 + [("forager", i, f) for i, f in enumerate(top)])
        seeds = scenario_seeds(a.round, s["scenarios"])
        mem_rows = []
        if a.clamp_worker_memory:
            mem_rows = race_all(ex, [("z3", i, w) for i, w in enumerate(workers)], world, seeds, ticks, founders,
                                watch=MemWatch)
            clamped = clamp_memory(workers, mem_rows, probe.sense_layout()["memory"])
            items = ([("assembled", i, forager.with_worker(w.with_worker(None).with_memory(None)))
                      for i, w in enumerate(clamped)]
                     + [("z3", i, w) for i, w in enumerate(clamped)])
        items = [it for it in items if it[0] in a.pools]
        rows = race_all(ex, items, world, seeds, ticks, founders, watch=Split if a.split else None)
    saved = {"pick_round": a.pick_round, "round": a.round, "best": f"{best['nursery']} entry {best['entry']}",
             "pick_rows": pick_rows, "rows": rows, "world_from": rec["paths"]["brains r3 n0"], "workers": WORKERS[a.dims],
             "lead": world.get("worker_lead_ticks"), "pick_from": a.pick_from,
             "zero_worker_memory": a.zero_worker_memory, "clamp_worker_memory": a.clamp_worker_memory,
             "mem_rows": mem_rows}
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
