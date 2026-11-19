"""O2: why do workers collapse from stink? (docs/plan-occupations.md, after the check)

The o2_check worlds (naive and worker arms, food x 0.02, rung A's rules),
measured over the late half, every --every ticks:
- **poop near work:** the share of the world's poop lying within reach of a
  workplace, against the share of cells there (1x = no more than anywhere);
- **stink near work:** mean stink within reach of a workplace / the world's
  mean, and the share of those cells above `stink_threshold` (it hurts there);
- **workers in stink:** the share of worker-ticks on shift spent on a cell
  above the threshold, and the same for everyone off shift;
- **poops vs accidents:** chosen poops and bowel "accidents" per NPC-tick,
  and mean body mass (a meal grows the body, and metabolism moves 1% of the
  body to the bowel each tick).

    python scripts/o2_stink.py
    python scripts/o2_stink.py --report-only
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

from sim.simulation import Batch  # noqa: E402
from sim.world import wrapped_delta  # noqa: E402
from m3_ladder import NURSERIES, ROOT  # noqa: E402
from o2_check import StayAtWork, rules  # noqa: E402
from sweep import Run  # noqa: E402

LOG_EVERY = 250
ARMS = ("no work", "naive", "worker")
METRICS = (("poop near", "poop_near"), ("stink near", "stink_near"), ("cells >thr", "near_over"),
           ("on shift >thr", "shift_in_stink"), ("off shift >thr", "off_in_stink"),
           ("poops/1k", "poops"), ("accidents/1k", "accidents"), ("body", "body"))


def near_mask(sim) -> np.ndarray:
    """Cells within reach (L1 <= 1) of any workplace."""
    w, size = sim.world, sim.cfg.size
    grid = np.indices(w.shape).reshape(sim.cfg.dims, -1).T
    mask = np.zeros(len(grid), bool)
    for cell, _ in sim.posts:
        mask |= np.abs(wrapped_delta(grid, np.array(cell), size)).sum(axis=1) <= 1
    return mask.reshape(w.shape)


class Probe:
    def __init__(self, sim, since: int, every: int):
        self.sim, self.since, self.every = sim, since, every
        self.mask = near_mask(sim) if sim.posts else None
        self.rows: list[dict] = []

    def after_tick(self) -> None:
        sim = self.sim
        if sim.tick <= self.since or sim.tick % self.every:
            return
        w, cfg, P = sim.world, sim.cfg, sim.pop
        live = sim._by_id(P.live(sim.index))
        over = w.stink > cfg.stink_threshold
        stink_at = np.array([over[tuple(p)] for p in P.pos[live]], bool) if live.size else np.zeros(0, bool)
        on = np.zeros(live.size, bool)
        if sim.posts and live.size:
            post = P.post[live]
            starts = np.array([sim.posts[k][1] if k >= 0 else 0 for k in post])
            on = (post >= 0) & ((sim.tick - starts) % cfg.day_length < cfg.shift_length)
        row = {"shift_in_stink": float(stink_at[on].mean()) if on.any() else np.nan,
               "off_in_stink": float(stink_at[~on].mean()) if (~on).any() else np.nan,
               "body": float(P.body[live].mean()) if live.size else np.nan}
        if self.mask is not None:
            share = self.mask.mean()
            total = w.poop.sum()
            row["poop_near"] = float(w.poop[self.mask].sum() / total / share) if total > 0 else np.nan
            row["stink_near"] = float(w.stink[self.mask].mean() / max(w.stink.mean(), 1e-12))
            row["near_over"] = float(over[self.mask].mean())
        self.rows.append(row)

    def summary(self) -> dict:
        return {k: float(np.nanmean([r.get(k, np.nan) for r in self.rows])) for _, k in METRICS
                if k not in ("poops", "accidents")}


def probe(task: tuple) -> list[dict]:
    dims, arm, source, seeds, ticks, food, posts, wage, every, outhouses = task
    overrides = {**rules(dims, arm, food, posts, wage, outhouses), "brains_from": str(ROOT / source)}
    runs = [Run(dict(overrides), s, ticks, 0.5, LOG_EVERY) for s in seeds]
    probes = [Probe(r.sim, ticks // 2, every) for r in runs]
    worker = StayAtWork()
    batch = Batch([r.sim for r in runs])
    npc_ticks = [0] * len(runs)
    for _ in range(ticks):
        for r in runs:
            r.before_tick()
            if arm == "worker":
                r.sim.overrides = {n.id: worker for n in r.sim.npcs}
        batch.step()
        for j, (r, p) in enumerate(zip(runs, probes)):
            r.after_tick()
            p.after_tick()
            if r.sim.tick > ticks // 2:
                npc_ticks[j] += r.sim.pop.count(r.sim.index)
    out = []
    for r, p, n in zip(runs, probes, npc_ticks):
        late = [h for h in r.sim.stats.history if h["tick"] > ticks // 2]
        row = {"dims": dims, "arm": arm, "source": Path(source).name, "seed": r.seed, **p.summary()}
        row["poops"] = 1000 * sum(h.get("poops", 0) for h in late) / n if n else np.nan
        row["accidents"] = 1000 * sum(h.get("accidents", 0) for h in late) / n if n else np.nan
        out.append(row)
    return out


def report(saved: dict) -> None:
    rows = saved["rows"]
    for dims in sorted({r["dims"] for r in rows}):
        print(f"\n=== {dims}D: mean over pools and seeds (late half) ===")
        print(f"{'arm':9s} " + " ".join(f"{m[0]:>14s}" for m in METRICS))
        for arm in ARMS:
            here = [r for r in rows if r["dims"] == dims and r["arm"] == arm]
            if here:
                print(f"{arm:9s} " + " ".join(f"{np.nanmean([r.get(k, np.nan) for r in here]):14.3g}"
                                              for _, k in METRICS))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, nargs="+", default=[2, 4])
    ap.add_argument("--food", type=float, default=0.02)
    ap.add_argument("--posts", type=int, default=2)
    ap.add_argument("--wage", type=float, default=2.5)
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--ticks", type=int, default=10_000)
    ap.add_argument("--every", type=int, default=25)
    ap.add_argument("--outhouses", action="store_true")
    ap.add_argument("--csv", default="runs/o2-stink.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    seeds = list(range(a.seeds))
    tasks = [(d, arm, src, seeds, a.ticks, a.food, a.posts, a.wage, a.every, a.outhouses)
             for d in a.dims for src in NURSERIES[d] for arm in ARMS]
    tasks.sort(key=lambda t: -t[0])
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        rows = [r for cell in pool.map(probe, tasks) for r in cell]
    saved = {"settings": vars(a), "rows": rows}
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
