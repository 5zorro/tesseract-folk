"""O2 step 2 (docs/plan-occupations.md): before training, check the rung-A world.

Play worlds from each dimension's M2 nursery pools (Q = 3) with wild food at
--food x (5zorro: 0.02), three arms:
- **no work:** no posts;
- **naive:** rung A's rules (shared workplaces, the walk for the first half of
  each shift, the wage eaten as a meal graded by ticks at the post), the pools'
  brains as they are;
- **worker:** the same, with a hand-built controller on shift that stays
  within reach of the post (walking back if it strays); the brain everywhere
  else. If this arm doesn't eat and breed clearly better than naive, the world
  is wrong, not the brains.
4D workplaces sit on a ring (5zorro, 2026-11-19: will fed workers find mates?).

With --set (e.g. "wage_rule=pack,eat_pack_action=true,carry_capacity=2"),
extra rules on top; in a world with `eat_pack`, the worker arm also eats from
its pack off shift when its lowest nutrient is under PACK_HUNGER (5zorro's
backpack wage, 2026-11-20).

    python scripts/o2_check.py
    python scripts/o2_check.py --report-only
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

from sim import Config, work  # noqa: E402
from sim.config import parse_overrides  # noqa: E402
from sim.simulation import Batch  # noqa: E402
from ladder import physics_tag  # noqa: E402
from m3_ladder import NURSERIES, ROOT  # noqa: E402
from mr1_ladder import play_rules  # noqa: E402
from o2_step0 import Intake  # noqa: E402
from sweep import Run  # noqa: E402

LOG_EVERY = 250
QUEUE = 3
RUNG_A = dict(workers_per_post=0, forced_share=0.5, walk_to_shift=True, wage_rule="meal", frazzled_ticks=0)
LAYOUT = {2: "random", 3: "ring", 4: "ring"}
ARMS = ("no work", "naive", "worker")
PACK_HUNGER = 0.4             # the worker arm eats its pack off shift below this lowest nutrient
METRICS = (("wage share", "wage_share"), ("fed to mate", "fed"), ("births", "late_births"),
           ("top-ups", "late_spawns"), ("pop", "pop_mean"), ("at floor", "at_floor"),
           ("collapses", "collapse_rate"), ("from stink", "stink_share"), ("from hunger", "hunger_share"),
           ("outhouse", "outhouse_poops"), ("accidents", "accidents_late"))


class StayAtWork:
    """On shift: stay within reach of the post, or step back toward it. Off
    shift, or without a post: None (the NPC's own brain decides)."""

    def __init__(self, pack_hunger: float = PACK_HUNGER, on_shift: bool = False, leave: bool = False,
                 mate: bool = False):
        self.pack_hunger = pack_hunger    # eat the pack below this lowest nutrient
        self.on_shift = on_shift          # ... on shift too (eating doesn't move it)
        self.leave = leave                # off shift, step off the post first (post pain, 2026-11-21)
        self.mate = mate                  # on shift at the post, signal mate whenever able (a check
                                          # controller only: staying put mustn't block breeding)

    @staticmethod
    def able(sim, npc) -> bool:
        """The engines' mating test (reference._can_mate)."""
        c = sim.cfg
        return (npc.age >= c.adult_age and float(npc.body) >= c.reproduce_min_mass and float(npc.health) > 0.5
                and sim.tick >= npc.mate_cooldown_until)

    def wants_pack(self, sim, npc) -> bool:
        return ("eat_pack" in sim.actions and float(npc.inventory.sum()) > 1e-9
                and float(min(npc.nutrients)) < self.pack_hunger)

    def decide(self, sim, npc, obs):
        if npc.post < 0:
            return None
        cell, start = sim.posts[npc.post]
        if (sim.tick - start) % sim.cfg.day_length >= sim.cfg.shift_length:
            if self.leave and work.within_reach(npc.pos, cell, sim.cfg.size):
                return away(sim, npc.pos, cell)
            return sim.actions.index("eat_pack") if self.wants_pack(sim, npc) else None
        if work.within_reach(npc.pos, cell, sim.cfg.size):
            if self.mate and "mate" in sim.actions and self.able(sim, npc):
                return sim.actions.index("mate")
            if self.on_shift and self.wants_pack(sim, npc):
                return sim.actions.index("eat_pack")
            return sim.actions.index("stay")
        return work.walk_action({a: i for i, a in enumerate(sim.actions)}, npc.pos, cell, sim.cfg.size)


def away(sim, pos, cell) -> int:
    """One step away from the post: the fallback walk's step, reversed."""
    toward = sim.actions[work.walk_action({a: i for i, a in enumerate(sim.actions)}, pos, cell, sim.cfg.size)]
    return sim.actions.index(toward.replace("+", "#").replace("-", "+").replace("#", "-"))


def work_rules(dims: int, arm: str, food: float, posts: int, wage: float, outhouses: bool = False,
               breaks: int = 1) -> dict:
    """The rung-A settings on top of a world's rules (play or nursery)."""
    growth = round(Config().food_growth_rate * food, 10)
    extra = {"food_growth_rate": growth}
    if arm != "no work":
        extra.update(RUNG_A, n_posts=posts, wage=wage, post_layout=LAYOUT[dims], outhouses=outhouses,
                     meal_breaks=breaks)
    return extra


def rules(dims: int, arm: str, food: float, posts: int, wage: float, outhouses: bool = False,
          breaks: int = 1) -> dict:
    return play_rules(dims, QUEUE, work_rules(dims, arm, food, posts, wage, outhouses, breaks))


def check(task: tuple) -> list[dict]:
    """One pool in one arm: every seed in one batch."""
    dims, arm, source, seeds, ticks, food, posts, wage, outhouses, breaks, extra, pack = task
    overrides = {**rules(dims, arm, food, posts, wage, outhouses, breaks), "brains_from": str(ROOT / source)}
    if arm != "no work":
        overrides.update(extra)
    runs = [Run(dict(overrides), s, ticks, 0.5, LOG_EVERY) for s in seeds]
    intakes = [Intake(r.sim, ticks // 2) for r in runs]
    worker = StayAtWork(**pack)
    batch = Batch([r.sim for r in runs])
    for _ in range(ticks):
        for r in runs:
            r.before_tick()
            if arm == "worker":
                r.sim.overrides = {n.id: worker for n in r.sim.npcs}
        batch.step()
        for r, i in zip(runs, intakes):
            r.after_tick()
            i.after_tick()
    out = []
    for r, i in zip(runs, intakes):
        row = {"dims": dims, "arm": arm, "source": Path(source).name, **r.result()}
        late = [h for h in r.sim.stats.history if h["tick"] > ticks // 2]
        shift = sum(h.get("work_shift_ticks", 0) for h in late)
        row["wage_share"] = sum(h.get("work_post_ticks", 0) for h in late) / shift if shift else float("nan")
        row["meals"] = sum(h.get("work_paid", 0) for h in late)
        row["outhouse_poops"] = sum(h.get("work_outhouse_poops", 0) for h in late)
        row["accidents_late"] = sum(h.get("accidents", 0) for h in late)
        causes = {c: sum(h.get(f"collapse_{c}", 0) for h in late) for c in ("stink", "nutrient_starve", "pain")}
        n = sum(h.get("collapses", 0) for h in late)
        row["stink_share"] = causes["stink"] / n if n else float("nan")
        row["hunger_share"] = causes["nutrient_starve"] / n if n else float("nan")
        row["pain_share"] = causes["pain"] / n if n else float("nan")
        row["unpaid"] = sum(h.get("work_unpaid", 0) for h in late)
        row["pain_ticks"] = sum(h.get("work_pain_ticks", 0) for h in late)
        row["dole"] = sum(h.get("work_dole", 0) for h in late)          # mass fed by the unemployment wage
        row["intake"] = i.per_tick()
        row["fed"] = i.fed_share()
        row["eats_pack"] = sum(h.get("eats_pack", 0) for h in late)
        row["eats"] = sum(h.get("eats", 0) for h in late)
        out.append(row)
    return out


def report(saved: dict) -> None:
    rows = saved["rows"]
    print(f"settings: {saved['settings']}")
    for dims in sorted({r["dims"] for r in rows}):
        print(f"\n=== {dims}D: mean over pools and seeds (late half) ===")
        print(f"{'arm':9s} " + " ".join(f"{m[0]:>11s}" for m in METRICS))  # outhouse, accidents: late-half counts
        for arm in ARMS:
            here = [r for r in rows if r["dims"] == dims and r["arm"] == arm]
            if here:
                print(f"{arm:9s} " + " ".join(f"{np.nanmean([r.get(k, np.nan) for r in here]):11.4g}" for _, k in METRICS))
        packs = [r for r in rows if r["dims"] == dims and r.get("eats")]
        if any(r.get("eats_pack") for r in packs):
            print("eats from the pack: " + ", ".join(
                f"{arm} {sum(r['eats_pack'] for r in packs if r['arm'] == arm) / max(sum(r['eats'] for r in packs if r['arm'] == arm), 1):.1%}"
                for arm in ARMS))
        pools = sorted({r["source"] for r in rows if r["dims"] == dims})
        print("births by pool: " + "; ".join(
            f"{arm} " + "/".join(f"{np.mean([r['late_births'] for r in rows if r['dims'] == dims and r['arm'] == arm and r['source'] == p]):.0f}"
                                 for p in pools) for arm in ARMS))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, nargs="+", default=[2, 4])
    ap.add_argument("--food", type=float, default=0.02)
    ap.add_argument("--posts", type=int, default=2)
    ap.add_argument("--wage", type=float, default=2.5)
    ap.add_argument("--outhouses", action="store_true")
    ap.add_argument("--meal-breaks", type=int, default=1)
    ap.add_argument("--set", default="", help="extra rules for the work arms, e.g. wage_rule=pack")
    ap.add_argument("--pack-hunger", type=float, default=PACK_HUNGER,
                    help="the worker arm eats its pack below this lowest nutrient")
    ap.add_argument("--pack-on-shift", action="store_true", help="... on shift too, not only off shift")
    ap.add_argument("--arms", nargs="+", default=list(ARMS), choices=ARMS)
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--ticks", type=int, default=10_000)
    ap.add_argument("--csv", default="runs/o2-check.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    seeds = list(range(a.seeds))
    extra = parse_overrides(a.set)
    pack = {"pack_hunger": a.pack_hunger, "on_shift": a.pack_on_shift}
    tasks = [(d, arm, src, seeds, a.ticks, a.food, a.posts, a.wage, a.outhouses, a.meal_breaks, extra, pack)
             for d in a.dims for src in NURSERIES[d] for arm in a.arms]
    tasks.sort(key=lambda t: -t[0])
    print(f"O2 check: {len(tasks)} cells x {a.seeds} seeds x {a.ticks} ticks, physics{physics_tag() or ' (old)'}",
          flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        rows = [r for cell in pool.map(check, tasks) for r in cell]
    settings = {"dims": a.dims, "food": a.food, "posts": a.posts, "wage": a.wage, "outhouses": a.outhouses, "meal_breaks": a.meal_breaks, "set": extra, "pack_worker": pack,
                "seeds": a.seeds,
                "ticks": a.ticks, "queue": QUEUE, "rung_a": RUNG_A, "layout": LAYOUT, "physics": physics_tag()}
    saved = {"settings": settings, "rows": rows}
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
