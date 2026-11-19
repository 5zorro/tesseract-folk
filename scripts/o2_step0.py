"""O2 step 0 (docs/plan-occupations.md): measure before changing any rule.

1. **Supply:** in play worlds started from each dimension's M2 nursery pools
   (Q = 3, no posts, the dimension's M2 hunger), how much food a forager eats
   per tick, and how births, top-ups and collapses change as wild food gets
   scarcer (`food_growth_rate` x --scarcity). This sets O2's wage and the
   scarcity where foragers without work rarely breed.
2. **Work-phase cost:** seconds per tick of a batch of worlds with 0, 10 and
   --many-posts posts (O1's rules; one worker per post; every NPC an adult), to see whether O1's
   per-worker loop needs vectorizing before every adult works.

    python scripts/o2_step0.py                 # 2D and 4D
    python scripts/o2_step0.py --report-only
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import Config  # noqa: E402
from sim.simulation import Batch  # noqa: E402
from ladder import physics_tag  # noqa: E402
from m3_ladder import NURSERIES, ROOT  # noqa: E402
from mr1_ladder import play_rules  # noqa: E402
from sweep import Run  # noqa: E402

LOG_EVERY = 250
QUEUE = 3
SHIFT = Config().shift_length
METRICS = (("eaten/tick", "intake"), ("eaten/shift", "intake_shift"), ("fed to mate", "fed"), ("births", "late_births"),
           ("top-ups", "late_spawns"), ("pop", "pop_mean"), ("at floor", "at_floor"),
           ("collapses", "collapse_rate"), ("low nutr", "min_nutrient"))


class Intake:
    """Food eaten per NPC per tick, from each slot's `eaten` totals tick to tick.
    A total that fell (the stats sample zeroes them; a reused slot starts at
    zero) counts from zero, so the tick of a reset is undercounted a little."""

    def __init__(self, sim, since: int):
        self.sim, self.since = sim, since
        self.prev = np.zeros(0)
        self.eaten = 0.0
        self.npc_ticks = 0
        self.adult_ticks = 0
        self.fed_ticks = 0

    def after_tick(self) -> None:
        sim = self.sim
        live = sim._by_id(sim.pop.live(sim.index))
        now = sim.pop.eaten.sum(axis=1)
        if sim.tick > self.since and live.size:
            prev = np.zeros_like(now)                   # slots may have grown since the last tick
            n = min(prev.size, self.prev.size)
            prev[:n] = self.prev[:n]
            e = now[live]
            d = e - prev[live]
            self.eaten += float(np.where(d < 0, e, d).sum())
            self.npc_ticks += int(live.size)
            P, cfg = sim.pop, sim.cfg
            adult = P.age[live] >= cfg.adult_age
            self.adult_ticks += int(adult.sum())
            self.fed_ticks += int((adult & (P.body[live] >= cfg.reproduce_min_mass)).sum())
        self.prev = now.copy()

    def fed_share(self) -> float:
        """Share of adult NPC-ticks with the body mass to mate (reproduce_min_mass)."""
        return self.fed_ticks / self.adult_ticks if self.adult_ticks else float("nan")

    def per_tick(self) -> float:
        return self.eaten / self.npc_ticks if self.npc_ticks else float("nan")


def supply(task: tuple) -> list[dict]:
    """One pool at one scarcity: every seed in one batch."""
    dims, source, level, seeds, ticks = task
    base = play_rules(dims, QUEUE, {})
    growth = round(base.get("food_growth_rate", Config().food_growth_rate) * level, 10)
    overrides = {**play_rules(dims, QUEUE, {"food_growth_rate": growth}), "brains_from": str(ROOT / source)}
    runs = [Run(dict(overrides), s, ticks, 0.5, LOG_EVERY) for s in seeds]
    intakes = [Intake(r.sim, ticks // 2) for r in runs]
    batch = Batch([r.sim for r in runs])
    for _ in range(ticks):
        for r in runs:
            r.before_tick()
        batch.step()
        for r, i in zip(runs, intakes):
            r.after_tick()
            i.after_tick()
    out = []
    for r, i in zip(runs, intakes):
        row = {"dims": dims, "source": Path(source).name, "scarcity": level, **r.result()}
        row["intake"] = i.per_tick()
        row["intake_shift"] = row["intake"] * SHIFT
        row["fed"] = i.fed_share()
        out.append(row)
    return out


def timing(dims: int, posts: int, worlds: int, warm: int, ticks: int) -> dict:
    """Seconds per tick of a batch of `worlds` worlds with `posts` posts each."""
    overrides = {**play_rules(dims, QUEUE, {"n_posts": posts, "adult_age": 0}), "brains_from": str(ROOT / NURSERIES[dims][0])}
    runs = [Run(dict(overrides), s, warm + ticks, 0.5, LOG_EVERY) for s in range(worlds)]
    batch = Batch([r.sim for r in runs])
    for _ in range(warm):
        batch.step()
    workers = []
    start = time.perf_counter()
    for _ in range(ticks):
        batch.step()
        workers.append(int((batch.pop.post[batch.pop.alive] >= 0).sum()) if posts else 0)
    seconds = (time.perf_counter() - start) / ticks
    return {"dims": dims, "posts": posts, "worlds": worlds, "sec_per_tick": seconds,
            "workers_per_world": float(np.mean(workers)) / worlds}


def report(saved: dict) -> None:
    rows = saved["rows"]
    for dims in sorted({r["dims"] for r in rows}):
        mine = [r for r in rows if r["dims"] == dims]
        print(f"\n=== {dims}D supply: mean over pools and seeds (late half), by food_growth_rate x ===")
        print(f"{'scarcity':>9s} " + " ".join(f"{m[0]:>11s}" for m in METRICS))
        for level in sorted({r["scarcity"] for r in mine}, reverse=True):
            here = [r for r in mine if r["scarcity"] == level]
            print(f"{level:9.2f} " + " ".join(f"{np.nanmean([r.get(k, np.nan) for r in here]):11.4g}"
                                              for _, k in METRICS))
    if saved.get("timing"):
        print("\n=== work-phase cost: seconds per tick for the whole batch ===")
        for t in saved["timing"]:
            print(f"{t['dims']}D, {t['worlds']} worlds, {t['posts']:3d} posts: {t['sec_per_tick'] * 1000:7.1f} ms "
                  f"({t['workers_per_world']:.1f} workers per world)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, nargs="+", default=[2, 4])
    ap.add_argument("--scarcity", type=float, nargs="+", default=[1.0, 0.7, 0.5, 0.35, 0.25])
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--ticks", type=int, default=10_000)
    ap.add_argument("--many-posts", type=int, default=50)
    ap.add_argument("--timing-worlds", type=int, default=4)
    ap.add_argument("--timing-ticks", type=int, default=500)
    ap.add_argument("--no-timing", action="store_true")
    ap.add_argument("--csv", default="runs/o2-step0.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    seeds = list(range(a.seeds))
    tasks = [(d, src, lv, seeds, a.ticks) for d in a.dims for src in NURSERIES[d] for lv in a.scarcity]
    tasks.sort(key=lambda t: -t[0])                     # 4D first: the slow ones
    print(f"O2 step 0: {len(tasks)} supply cells x {a.seeds} seeds x {a.ticks} ticks, physics"
          f"{physics_tag() or ' (old)'}", flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        rows = [r for cell in pool.map(supply, tasks) for r in cell]
    print("timing the work phase (one process, nothing else running)", flush=True)
    times = [] if a.no_timing else [timing(d, p, a.timing_worlds, 200, a.timing_ticks) for d in a.dims for p in (0, 10, a.many_posts)]
    settings = {"dims": a.dims, "scarcity": a.scarcity, "seeds": a.seeds, "ticks": a.ticks, "queue": QUEUE,
                "physics": physics_tag()}
    saved = {"settings": settings, "rows": rows, "timing": times}
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
