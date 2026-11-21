"""O2 calibration (docs/plan-occupations.md, "Calibration on the naive M2 pools"):
how short of food is the reference population at each wild-food level?

The reference population is each dimension's M2 pools as they are (5zorro,
2026-11-19: "start the naive m2 pool"), played in rung A's world (o2_check's
naive arm) at the dimension's current hunger. Per level, over the late half:
- **starving share:** the share of NPC-ticks with the lowest nutrient under
  `starving_threshold` (where starvation damage starts), and the same per
  life (lives seen for at least --min-ticks ticks), averaged;
- **thin share:** the same for body under `min_body_mass`;
- collapses per 1,000 NPC-ticks and the nutrient-starvation share of them,
  births' share of new NPCs, fed to mate, wage share.
The levels' starving shares give a curve from wild food to shortfall, so a
target can be set in reference units and read back as a food level.

Wage ladder (5zorro, 2026-11-19: hunger stays fixed, rewards are calibrated):
--wages runs one level per wage at the first --foods level and hunger x 1;
with --grid, every --foods level by every --wages level.

--nursery plays under nursery rules (`collapse_age_penalty` 600), the world
training uses; without it, play rules. Per life, starving is also split by
how the life began (born, a hall-of-fame copy, a copy of a living NPC, or a
starting brain), and turnover counts lives ended per 1,000 NPC-ticks: both
test whether the starving ceiling comes from starving lives being replaced.

    python scripts/o2_calibrate.py
    python scripts/o2_calibrate.py --foods 0.01 --wages 2.5 1.5 1 0.7 0.5 0.35 0.25 --csv runs/o2-calibrate-wage.json
    python scripts/o2_calibrate.py --nursery --grid --foods 0.02 0.01 0.005 0.002 --wages 2.5 1.5 1 0.5 0 --csv runs/o2-calibrate-grid.json
    python scripts/o2_calibrate.py --nursery --dims 2 --foods 0.005 --wages 0 --set collapse_nutrient_floor=0.25 --csv runs/o2-floor-2d-0.25.json
    python scripts/o2_calibrate.py --report-only

Rows carry the never-eater ceiling: an NPC that never eats (and keeps
walking) wakes from a collapse with nutrients at `collapse_nutrient_floor`
and health at `collapse_health`, spends (floor - starving_threshold) /
nutrient_decay ticks fed (healing while its lowest nutrient is above 0.4)
and its health / starvation_damage ticks starving, so it starves at most
that share of the time; `starving_norm` is starving per life over it.
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim.config import parse_overrides  # noqa: E402
from sim.simulation import Batch  # noqa: E402
from sim.population import ORIGINS  # noqa: E402
from ladder import NURSERY_RULES, physics_tag  # noqa: E402
from m3_ladder import NURSERIES, ROOT  # noqa: E402
from o2_check import rules  # noqa: E402
from o2_step0 import Intake  # noqa: E402
from sweep import Run  # noqa: E402

LOG_EVERY = 250
METRICS = (("starv/life", "starving_life"), ("fed to mate", "fed"), ("starving", "starving"),
           ("thin", "thin"), ("collapses", "collapses"), ("from hunger", "hunger_share"),
           ("births", "births_share"), ("turnover", "turnover"), ("st born", "starving_born"),
           ("st hall", "starving_hall"), ("st living", "starving_living"), ("st start", "starving_start"),
           ("ceiling", "ceiling"), ("normalized", "starving_norm"), ("wage share", "wage_share"),
           ("pop", "pop_mean"))
BEGINNINGS = ("born", "hall", "living", "start")
BIRTH, COPY, CROSS = ORIGINS.index("birth"), ORIGINS.index("copy"), ORIGINS.index("cross")


HEALS_ABOVE = 0.4      # the engines heal only while the lowest nutrient is above this (hard-coded there)


def ceiling(cfg) -> float:
    """The share of ticks a walking never-eater starves: fed from the
    collapse floor down to the starving line (healing while the lowest
    nutrient is above HEALS_ABOVE), then starving until health runs out and
    it collapses again."""
    floor, n = cfg.collapse_nutrient_floor, cfg.nutrient_decay
    healing = max(floor - HEALS_ABOVE, 0.0) / n
    health = min(1.0, cfg.collapse_health + cfg.heal_rate * healing)
    starving = health / cfg.starvation_damage
    fed = max(floor - cfg.starving_threshold, 0.0) / n
    return starving / (starving + fed)


def beginning(origin: int, source: int) -> str:
    """How a life began: born, a hall-of-fame copy, a copy of a living NPC
    (top-ups record no source for those), or a starting brain."""
    if origin == BIRTH:
        return "born"
    if origin in (COPY, CROSS):
        return "hall" if source >= 0 else "living"
    return "start"


class Shortfall:
    """Starving and thin ticks after `since`, per NPC-tick and per life
    (split by how the life began), and lives ended."""

    def __init__(self, sim, since: int, min_ticks: int):
        self.sim, self.since, self.min_ticks = sim, since, min_ticks
        self.ticks = self.starving = self.thin = self.ended = 0
        self.per = {}                       # id -> [ticks, starving, thin, beginning]
        self.lives: list[tuple[float, float, str]] = []

    def after_tick(self) -> None:
        sim = self.sim
        if sim.tick <= self.since:
            return
        P, cfg = sim.pop, sim.cfg
        live = sim._by_id(P.live(sim.index))
        starving = P.nutrients[live].min(axis=1) < cfg.starving_threshold
        thin = P.body[live] < cfg.min_body_mass
        self.ticks += int(live.size)
        self.starving += int(starving.sum())
        self.thin += int(thin.sum())
        ids = P.id[live].tolist()
        for slot, i, s, t in zip(live.tolist(), ids, starving.tolist(), thin.tolist()):
            rec = self.per.get(i)
            if rec is None:
                rec = self.per[i] = [0, 0, 0, beginning(int(P.origin[slot]), int(P.source[slot]))]
            rec[0] += 1
            rec[1] += s
            rec[2] += t
        now = set(ids)
        for i in [i for i in self.per if i not in now]:          # died (or left) this tick
            n, s, t, b = self.per.pop(i)
            self.ended += 1
            if n >= self.min_ticks:
                self.lives.append((s / n, t / n, b))

    def result(self) -> dict:
        per = lambda x: x / self.ticks if self.ticks else float("nan")  # noqa: E731
        mean = lambda xs: float(np.mean(xs)) if xs else float("nan")  # noqa: E731
        out = {"starving": per(self.starving), "thin": per(self.thin),
               "starving_life": mean([s for s, _, _ in self.lives]),
               "thin_life": mean([t for _, t, _ in self.lives]),
               "lives": len(self.lives), "npc_ticks": self.ticks,
               "turnover": 1000 * per(self.ended)}
        for b in BEGINNINGS:
            out[f"starving_{b}"] = mean([s for s, _, x in self.lives if x == b])
            out[f"lives_{b}"] = sum(x == b for _, _, x in self.lives)
        return out


def calibrate(task: tuple) -> list[dict]:
    """One pool at one level: every seed in one batch."""
    dims, source, food, hunger, wage, seeds, ticks, s = task
    overrides = {**rules(dims, "naive", food, s["posts"], wage, True, s["meal_breaks"]),
                 "brains_from": str(ROOT / source)}
    if s.get("nursery"):
        overrides.update(NURSERY_RULES)                                      # the training world
    overrides.update(s.get("set", {}))
    overrides["nutrient_decay"] = overrides["nutrient_decay"] * hunger     # the dimension's M2 hunger x hunger
    runs = [Run(dict(overrides), seed, ticks, 0.5, LOG_EVERY) for seed in seeds]
    shorts = [Shortfall(r.sim, ticks // 2, s["min_ticks"]) for r in runs]
    intakes = [Intake(r.sim, ticks // 2) for r in runs]
    batch = Batch([r.sim for r in runs])
    for _ in range(ticks):
        for r in runs:
            r.before_tick()
        batch.step()
        for r, sh, i in zip(runs, shorts, intakes):
            r.after_tick()
            sh.after_tick()
            i.after_tick()
    out = []
    for r, sh, i in zip(runs, shorts, intakes):
        late = [h for h in r.sim.stats.history if h["tick"] > ticks // 2]
        total = lambda k: sum(h.get(k, 0) for h in late)  # noqa: E731
        res = r.result()
        new = total("births") + total("spawns")
        row = {"dims": dims, "source": Path(source).name, "food": food, "hunger": hunger, "wage": wage,
               "rules": "nursery" if s.get("nursery") else "play",
               "nutrient_decay": r.sim.cfg.nutrient_decay, **sh.result(),
               "collapses": 1000 * total("collapses") / sh.ticks if sh.ticks else float("nan"),
               "hunger_share": total("collapse_nutrient_starve") / total("collapses") if total("collapses") else float("nan"),
               "births_share": total("births") / new if new else float("nan"),
               "fed": i.fed_share(), "pop_mean": res["pop_mean"],
               "ceiling": ceiling(r.sim.cfg), "set": s.get("set", {}),
               "wage_share": total("work_post_ticks") / total("work_shift_ticks") if total("work_shift_ticks") else float("nan")}
        row["starving_norm"] = row["starving_life"] / row["ceiling"] if row["ceiling"] else float("nan")
        out.append(row)
    return out


def report(saved: dict) -> None:
    warnings.simplefilter("ignore", RuntimeWarning)       # a mean of no lives is nan
    rows = saved["rows"]
    print(f"settings: {saved['settings']}")
    for dims in sorted({r["dims"] for r in rows}):
        mine = [r for r in rows if r["dims"] == dims]
        print(f"\n=== {dims}D naive M2 pools in rung A's world ({mine[0].get('rules', 'play')} rules): "
              "mean over pools and seeds (late half) ===")
        print(f"{'food':>6s} {'hunger':>6s} {'wage':>5s} " + " ".join(f"{m[0]:>11s}" for m in METRICS))
        level = lambda r: (r["food"], r["hunger"], r.get("wage", saved["settings"]["wage"]))  # noqa: E731
        for food, hunger, wage in sorted({level(r) for r in mine}, key=lambda x: (x[1], -x[0], -x[2])):
            here = [r for r in mine if level(r) == (food, hunger, wage)]
            print(f"{food:6.3f} {hunger:6.2f} {wage:5.2f} " + " ".join(
                f"{np.nanmean([r[k] for r in here]):11.4g}" for _, k in METRICS))
        if saved["settings"].get("wages"):
            continue                      # a wage ladder or grid: no per-pool food table
        print("starving by pool at hunger x1: " + "; ".join(
            f"x{food:g} " + "/".join(f"{np.mean([r['starving'] for r in mine if r['food'] == food and r['hunger'] == 1.0 and r['source'] == p]):.3f}"
                                    for p in sorted({r['source'] for r in mine}))
            for food in sorted({r["food"] for r in mine if r["hunger"] == 1.0}, reverse=True)))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, nargs="+", default=[2, 4])
    ap.add_argument("--foods", type=float, nargs="+", default=[0.02, 0.015, 0.01, 0.007, 0.005])
    ap.add_argument("--anchor", type=float, nargs=2, default=[0.01, 1.25], metavar=("FOOD", "HUNGER"),
                    help="one extra level at this food and hunger multiplier")
    ap.add_argument("--posts", type=int, default=2)
    ap.add_argument("--wage", type=float, default=2.5)
    ap.add_argument("--wages", type=float, nargs="*", default=[],
                    help="a wage ladder instead: one level per wage at the first --foods level, hunger x 1")
    ap.add_argument("--grid", action="store_true", help="with --wages: every --foods level by every wage")
    ap.add_argument("--nursery", action="store_true", help="nursery rules (the training world), not play rules")
    ap.add_argument("--set", default="", help="extra rules, e.g. collapse_nutrient_floor=0.25")
    ap.add_argument("--meal-breaks", type=int, default=5)
    ap.add_argument("--min-ticks", type=int, default=100)
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--ticks", type=int, default=10_000)
    ap.add_argument("--csv", default="runs/o2-calibrate.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--sources", nargs="+", default=[], metavar="DIMS=PATH",
                    help="brain pools instead of the M2 pools, e.g. 2=snapshots/o2-rungB-start-2d")
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    s = {"posts": a.posts, "wage": a.wage, "meal_breaks": a.meal_breaks, "min_ticks": a.min_ticks,
         "nursery": a.nursery, "set": parse_overrides(a.set)}
    if a.grid and not a.wages:
        ap.error("--grid needs --wages")
    if a.wages:
        levels = [(f, 1.0, w) for f in (a.foods if a.grid else a.foods[:1]) for w in a.wages]
    else:
        levels = [(f, 1.0, a.wage) for f in a.foods] + [(a.anchor[0], a.anchor[1], a.wage)]
    seeds = list(range(a.seeds))
    sources = {d: list(NURSERIES[d]) for d in a.dims}
    given: dict = {}
    for spec in a.sources:
        d, path = spec.split("=", 1)
        given.setdefault(int(d), []).append(path)
    sources.update(given)
    tasks = [(d, src, f, h, w, seeds, a.ticks, s) for d in a.dims for src in sources[d] for f, h, w in levels]
    tasks.sort(key=lambda t: -t[0])
    print(f"O2 calibration: {len(tasks)} cells x {a.seeds} seeds x {a.ticks} ticks, physics{physics_tag() or ' (old)'}",
          flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        rows = [r for cell in pool.map(calibrate, tasks) for r in cell]
    saved = {"settings": {**vars(a), "physics": physics_tag()}, "rows": rows}
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
