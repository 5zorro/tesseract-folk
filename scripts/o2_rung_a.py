"""O2 rung A (docs/plan-occupations.md): does selection at work raise attendance?

Each dimension's M2 pools (m3_ladder.NURSERIES, Q = 3) train nurseries
(NURSERY_RULES, --train-ticks, one per --nursery-seeds) in two arms with the
same scarce wild food (--food x):
- **rung A:** o2_check's world (shared workplaces, the walk for the forced
  first half of each shift, the wage eaten as --meal-breaks meals graded by
  ticks at the post, outhouses; 2D random workplaces, 4D a ring);
- **control:** no work (separates "more scarce-food selection" from
  "selection at work").
Scored in rung A's play world (--seeds x --ticks, late half) with three
brain sets: **naive** (the M2 pool as it is), **control** and **rung A**.

Measures (late half): attendance in the optional half (the share of
optional-half worker-ticks within reach of the post: the part selection
can move), attendance in the forced half, wage share, births, top-ups,
collapses, fed to mate. Compared by nursery (rung A vs control, same pool
and nursery seed) and against the pool's naive brains. No pass bar
(5zorro): the report shows the trend.

    python scripts/o2_rung_a.py
    python scripts/o2_rung_a.py --report-only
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

from sim import Config, Simulation, work  # noqa: E402
from sim.nursery import load_brain_pool, seed_brains  # noqa: E402
from sim.simulation import Batch  # noqa: E402
from sim.snapshot import save_snapshot  # noqa: E402
from sim.world import wrapped_delta  # noqa: E402
from ladder import physics_tag  # noqa: E402
from m3_ladder import NURSERIES, ROOT  # noqa: E402
from mr1_ladder import META, nursery_rules, reusable  # noqa: E402
from o2_check import LAYOUT, QUEUE, RUNG_A, rules, work_rules  # noqa: E402
from o2_step0 import Intake  # noqa: E402
from sweep import Run  # noqa: E402

LOG_EVERY = 250
TRAINED = ("control", "rung A")
ARMS = ("naive",) + TRAINED
METRICS = (("optional", "optional"), ("forced", "forced"), ("wage share", "wage_share"),
           ("births", "late_births"), ("top-ups", "late_spawns"), ("collapses", "collapse_rate"),
           ("fed to mate", "fed"))


class Attend:
    """Worker-ticks on shift after `since`, split into the forced and the
    optional part, and how many of each were within reach of the post (read
    after each tick, from where the workers ended it)."""

    def __init__(self, sim, since: int):
        self.sim, self.since = sim, since
        self.ticks = {"forced": 0, "optional": 0}
        self.near = {"forced": 0, "optional": 0}
        if sim.posts:
            self.cells = np.array([c for c, _ in sim.posts], dtype=np.int64)
            self.starts = np.array([t for _, t in sim.posts], dtype=np.int64)

    def after_tick(self) -> None:
        sim = self.sim
        if not sim.posts or sim.tick <= self.since:
            return
        cfg, P = sim.cfg, sim.pop
        live = sim._by_id(P.live(sim.index))
        w = live[P.post[live] >= 0]
        if not w.size:
            return
        post = P.post[w]
        offset = (sim.tick - self.starts[post]) % cfg.day_length
        on = offset < cfg.shift_length
        forced = offset < work.forced_ticks(cfg)
        near = np.abs(wrapped_delta(P.pos[w], self.cells[post], cfg.size)).sum(axis=1) <= 1
        for part, mask in (("forced", on & forced), ("optional", on & ~forced)):
            self.ticks[part] += int(mask.sum())
            self.near[part] += int((mask & near).sum())

    def share(self, part: str) -> float:
        return self.near[part] / self.ticks[part] if self.ticks[part] else float("nan")


def trained_path(out: Path, source: str, arm: str, nseed: int, ticks: int) -> Path:
    tag = "a" if arm == "rung A" else "c"
    return out / f"{Path(source).name}-q{QUEUE}-{tag}-n{nseed}-t{ticks}{physics_tag()}"


def train(task: tuple) -> str:
    dims, source, arm, nseed, ticks, out, s = task
    path = trained_path(Path(out), source, arm, nseed, ticks)
    extra = work_rules(dims, "naive" if arm == "rung A" else "no work", s["food"], s["posts"], s["wage"],
                       True, s["meal_breaks"])
    rules_ = nursery_rules(dims, QUEUE, nseed, extra)
    if reusable(path, rules_, source, ticks):
        return f"kept {path.name}"
    sim = Simulation(Config(**rules_), log_every=1000)
    seed_brains(sim, load_brain_pool(ROOT / source))
    sim.run(ticks)
    save_snapshot(sim, path)
    (path / META).write_text(json.dumps({"source": source, "arm": arm, "nseed": nseed, "ticks": ticks}))
    return f"trained {path.name}"


def score(task: tuple) -> list[dict]:
    """One brain set in rung A's play world: every seed in one batch."""
    dims, arm, source, nseed, brains, seeds, ticks, s = task
    overrides = {**rules(dims, "naive", s["food"], s["posts"], s["wage"], True, s["meal_breaks"]),
                 "brains_from": str(brains)}
    runs = [Run(dict(overrides), seed, ticks, 0.5, LOG_EVERY) for seed in seeds]
    attends = [Attend(r.sim, ticks // 2) for r in runs]
    intakes = [Intake(r.sim, ticks // 2) for r in runs]
    batch = Batch([r.sim for r in runs])
    for _ in range(ticks):
        for r in runs:
            r.before_tick()
        batch.step()
        for r, a, i in zip(runs, attends, intakes):
            r.after_tick()
            a.after_tick()
            i.after_tick()
    out = []
    for r, a, i in zip(runs, attends, intakes):
        late = [h for h in r.sim.stats.history if h["tick"] > ticks // 2]
        shift = sum(h.get("work_shift_ticks", 0) for h in late)
        out.append({"dims": dims, "arm": arm, "source": Path(source).name, "nseed": nseed, **r.result(),
                    "optional": a.share("optional"), "forced": a.share("forced"),
                    "wage_share": sum(h.get("work_post_ticks", 0) for h in late) / shift if shift else float("nan"),
                    "fed": i.fed_share()})
    return out


def cell_means(rows: list[dict], key: str, by_pool: bool = False) -> dict:
    """Mean of `key` per nursery (pool, nursery seed), or per pool."""
    cells: dict = {}
    for r in rows:
        cells.setdefault(r["source"] if by_pool else (r["source"], r["nseed"]), []).append(r[key])
    return {k: float(np.nanmean(v)) if np.isfinite(v).any() else float("nan") for k, v in cells.items()}


def compare(a: dict, b: dict, pooled: bool) -> tuple[float, int, int]:
    """Mean change a - b over nurseries, and nurseries down / up. With `pooled`,
    b is per pool (naive) and each nursery meets its pool's value."""
    d = np.array([v - b[k[0] if pooled else k] for k, v in a.items() if (k[0] if pooled else k) in b], float)
    d = d[np.isfinite(d)]
    return (float(d.mean()) if d.size else float("nan")), int((d < 0).sum()), int((d > 0).sum())


def report(saved: dict) -> None:
    rows = saved["rows"]
    print(f"settings: {saved['settings']}")
    for dims in sorted({r["dims"] for r in rows}):
        mine = [r for r in rows if r["dims"] == dims]
        arm = {a: [r for r in mine if r["arm"] == a] for a in ARMS}
        n = len({(r["source"], r["nseed"]) for r in arm["rung A"]})
        print(f"\n=== {dims}D: {n} nurseries; mean over nurseries (naive: over pools), late half ===")
        print(f"{'arm':10s} " + " ".join(f"{m[0]:>11s}" for m in METRICS))
        for name in ARMS:
            if arm[name]:
                means = [cell_means(arm[name], k, name == "naive") for _, k in METRICS]
                print(f"{name:10s} " + " ".join(f"{np.nanmean(list(m.values())):11.4g}" for m in means))
        if arm["rung A"]:
            for base, pooled in (("control", False), ("naive", True)):
                if not arm[base]:
                    continue
                cells = []
                for _, k in METRICS:
                    mean, down, up = compare(cell_means(arm["rung A"], k), cell_means(arm[base], k, pooled), pooled)
                    cells.append(f"{mean:+.3g} {down}/{up}")
                print(f"{'A - ' + base[:4]:10s} " + " ".join(f"{c:>11s}" for c in cells))
        pools = sorted({r["source"] for r in mine})
        print("births by pool: " + "; ".join(
            f"{name} " + "/".join(f"{np.mean([r['late_births'] for r in arm[name] if r['source'] == p]):.0f}"
                                  for p in pools) for name in ARMS if arm[name]))
        print("change rows: mean change, then nurseries down/up")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, nargs="+", default=[2, 4])
    ap.add_argument("--food", type=float, default=0.02)
    ap.add_argument("--posts", type=int, default=2)
    ap.add_argument("--wage", type=float, default=2.5)
    ap.add_argument("--meal-breaks", type=int, default=5)
    ap.add_argument("--nursery-seeds", type=int, nargs="+", default=[200, 201, 202])
    ap.add_argument("--train-ticks", type=int, default=60_000)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--ticks", type=int, default=10_000)
    ap.add_argument("--out", default="snapshots/o2a")
    ap.add_argument("--csv", default="runs/o2-rung-a.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    s = {"food": a.food, "posts": a.posts, "wage": a.wage, "meal_breaks": a.meal_breaks}
    out, seeds = ROOT / a.out, list(range(a.seeds))
    trains = [(d, src, arm, n, a.train_ticks, str(out), s)
              for d in a.dims for src in NURSERIES[d] for arm in TRAINED for n in a.nursery_seeds]
    trains.sort(key=lambda t: -t[0])                    # 4D first: the slow ones
    print(f"O2 rung A: training {len(trains)} nurseries ({a.train_ticks} ticks, Q = {QUEUE}), "
          f"physics{physics_tag() or ' (old)'}", flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        for msg in pool.map(train, trains):
            print(" ", msg, flush=True)
        scores = [(d, "naive", src, -1, ROOT / src, seeds, a.ticks, s) for d in a.dims for src in NURSERIES[d]]
        scores += [(d, arm, src, n, trained_path(out, src, arm, n, a.train_ticks), seeds, a.ticks, s)
                   for d in a.dims for src in NURSERIES[d] for arm in TRAINED for n in a.nursery_seeds]
        scores.sort(key=lambda t: -t[0])
        print(f"scoring {len(scores)} brain sets x {a.seeds} seeds x {a.ticks} ticks", flush=True)
        rows = [r for cell in pool.map(score, scores) for r in cell]
    settings = {**vars(a), "queue": QUEUE, "rung_a": RUNG_A, "layout": LAYOUT, "outhouses": True,
                "physics": physics_tag()}
    saved = {"settings": settings, "rows": rows}
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
