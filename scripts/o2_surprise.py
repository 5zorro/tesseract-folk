"""O2 race surprises (plan-occupations O2 "Race surprises", 2026-11-20): why
do good attenders collapse more in 2D, and why are they less often fed to mate
in the rich 4D world?

Raced the o2_race way (clonal worlds on shared scenarios, rung A's world from
each group's first snapshot), for chosen halls of fame (--halls, label=path),
under variants of the rules (--variants, name=overrides, "base" = none):
- 5zorro's 2D reading: a birth at the start of the off-shift stretch (the
  "weekend") drains parent and child before the next shift. Recorded: every
  founder birth's place in the day (on shift, or ticks into the off-shift
  stretch), whether that parent collapses before its next shift, against the
  collapse rate of off-shift stretches with no birth; children's collapses in
  their first 300 ticks; the variant `reproduce_min_mass=99` (no births).
- 5zorro's 4D reading: soil diffusion keeps foraging near the posts good.
  Recorded: wage food vs wild food eaten, wild food standing near the posts
  (within --near steps) vs elsewhere; the variant `soil_diffusion=0`.
Per brain and scenario also: optional attendance, fed to mate, founders'
collapses and births per 1,000 founder-ticks, collapse causes (all NPCs).

    python scripts/o2_surprise.py --halls "jumper=snapshots/o2a-harder-2d/d2-...-n101-q3-a-n200-..." \\
        "sibling=snapshots/o2a-harder-2d/..." --variants base "nobirth=reproduce_min_mass=99" --csv runs/o2-surprise-2d.json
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
from sim.config import parse_overrides  # noqa: E402
from sim.simulation import Batch  # noqa: E402
from sim.world import wrapped_delta  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race import SEED_BASE, hall, world_of  # noqa: E402
from o2_rung_a import Attend  # noqa: E402
from o2_step0 import Intake  # noqa: E402

CHILD_WINDOW = 300
FED_MASS = Config().reproduce_min_mass      # "fed to mate" at the usual bar, also when a variant raises it
_wage_eaten: dict[int, float] = {}          # id(sim) -> wage food eaten (this process)
_meal = work.meal


def _counted_meal(sim, npc, amount):
    before = float(npc.body)
    _meal(sim, npc, amount)
    _wage_eaten[id(sim)] = _wage_eaten.get(id(sim), 0.0) + float(npc.body) - before


work.meal = _counted_meal                   # work.tend looks `meal` up at call time


class Events:
    """Founders' births and collapses, placed in the day of their post's shift;
    children's collapses in their first CHILD_WINDOW ticks; food near posts."""

    def __init__(self, sim, near: int):
        self.sim = sim
        self.founders = set(int(n.id) for n in sim.npcs)
        self.prev: dict[int, tuple[int, int]] = {}
        self.stretch: dict[tuple, dict] = {}     # (id, stretch no.) -> {"births": [], "collapses": []}
        self.on_shift_births = self.on_shift_collapses = 0
        self.born: dict[int, int] = {}           # child id -> birth tick
        self.child_collapses = 0
        self.children = 0
        self.near_food = self.far_food = 0.0
        self.samples = 0
        self.adult_ticks = self.fed_ticks = 0
        cfg = sim.cfg
        cells = np.array(np.unravel_index(np.arange(int(np.prod(sim.world.soil.shape))),
                                          sim.world.soil.shape)).T
        dist = None
        for c, _ in sim.posts:
            d = np.abs(wrapped_delta(cells, np.array(c), cfg.size)).sum(axis=1)
            dist = d if dist is None else np.minimum(dist, d)
        self.near_mask = (dist <= near) if dist is not None else None

    def after_tick(self) -> None:
        sim, P, cfg = self.sim, self.sim.pop, self.sim.cfg
        live = sim._by_id(P.live(sim.index))
        adult = P.age[live] >= cfg.adult_age
        self.adult_ticks += int(adult.sum())
        self.fed_ticks += int((adult & (P.body[live] >= FED_MASS)).sum())
        ids = P.id[live].tolist()
        for slot, i in zip(live.tolist(), ids):
            off, col = int(P.offspring[slot]), int(P.collapses[slot])
            if i not in self.founders:
                if i not in self.born and P.origin[slot] == 1:          # a child, first seen
                    self.born[i] = sim.tick
                    self.children += 1
                    self.prev[i] = (off, col)
                elif i in self.born:
                    if col > self.prev[i][1] and sim.tick - self.born[i] <= CHILD_WINDOW:
                        self.child_collapses += col - self.prev[i][1]
                    self.prev[i] = (off, col)
                continue
            before = self.prev.get(i, (off, col))
            self.prev[i] = (off, col)
            post = int(P.post[slot])
            if post < 0 or (off == before[0] and col == before[1]):
                continue
            cell, start = sim.posts[post]
            offset = (sim.tick - start) % cfg.day_length
            if offset < cfg.shift_length:
                self.on_shift_births += off - before[0]
                self.on_shift_collapses += col - before[1]
                continue
            key = (i, (sim.tick - start - cfg.shift_length) // cfg.day_length)
            rec = self.stretch.setdefault(key, {"births": [], "collapses": []})
            into = offset - cfg.shift_length
            rec["births"] += [into] * (off - before[0])
            rec["collapses"] += [into] * (col - before[1])
        if self.near_mask is not None and sim.tick % 50 == 0:
            food = sim.world.food.sum(axis=0).reshape(-1)
            self.near_food += float(food[self.near_mask].mean())
            self.far_food += float(food[~self.near_mask].mean())
            self.samples += 1

    def stretches_without_events(self) -> int:
        """Founder off-shift stretches with no birth or collapse aren't stored; count them."""
        sim, cfg = self.sim, self.sim.cfg
        days = sim.tick // cfg.day_length
        return max(len(self.founders) * days - len(self.stretch), 0)

    def result(self) -> dict:
        off_len = self.sim.cfg.day_length - self.sim.cfg.shift_length
        early, late, after_early, after_late = 0, 0, 0, 0
        with_birth_ticks = 0
        for rec in self.stretch.values():
            if rec["births"]:
                b = min(rec["births"])
                after = any(c > b for c in rec["collapses"])
                if b < off_len / 2:
                    early += 1
                    after_early += after
                else:
                    late += 1
                    after_late += after
                with_birth_ticks += 1
        no_birth = [r for r in self.stretch.values() if not r["births"]]
        quiet = self.stretches_without_events()
        collapsed = sum(1 for r in no_birth if r["collapses"])
        return {"fed": self.fed_ticks / self.adult_ticks if self.adult_ticks else float("nan"),
                "births_early": early, "births_late": late, "collapse_after_early": after_early,
                "collapse_after_late": after_late, "stretches_no_birth": len(no_birth) + quiet,
                "stretches_no_birth_collapsed": collapsed, "on_shift_births": self.on_shift_births,
                "on_shift_collapses": self.on_shift_collapses, "children": self.children,
                "child_collapses": self.child_collapses,
                "near_food": self.near_food / self.samples if self.samples else float("nan"),
                "far_food": self.far_food / self.samples if self.samples else float("nan")}


def play(task: tuple) -> list[dict]:
    label, brains_from, world, variant, overrides, seeds, ticks, founders, entries, near = task
    base = {**world, **overrides, "collapse_age_penalty": 0, "initial_npcs": founders}
    rows = []
    for k, entry in enumerate(hall(Path(brains_from))[:entries]):
        sims = []
        for seed in seeds:
            sim = Simulation(Config(**{**base, "seed": seed}), log_every=max(ticks, 1))
            brain = entry["brain"]
            if brain.n_in < sim.n_inputs:
                brain = brain.widen(sim.n_inputs)
            for npc in sim.npcs:
                npc.brain = brain
                npc.source = -1
            sims.append(sim)
        probes = [(Attend(s, 0), Intake(s, 0), Events(s, near)) for s in sims]
        batch = Batch(sims)
        for _ in range(ticks):
            batch.step()
            for a, i, e in probes:
                a.after_tick()
                i.after_tick()
                e.after_tick()
        for seed, sim, (a, i, e) in zip(seeds, sims, probes):
            hist = sim.stats.history + [sim.stats.window]
            total = lambda key: sum(h.get(key, 0) for h in hist)  # noqa: E731
            first = [n for n in sim.npcs if int(n.id) in e.founders]
            ticks_lived = max(sum(n.lifetime for n in first), 1)
            causes = {k[9:]: total(k) for k in {k for h in hist for k in h} if k.startswith("collapse_")}
            rows.append({"hall": label, "variant": variant, "entry": k, "seed": seed,
                         "optional": a.share("optional"),
                         "eaten": i.eaten, "wage_eaten": _wage_eaten.pop(id(sim), 0.0),
                         "collapses": 1000.0 * sum(n.collapses for n in first) / ticks_lived,
                         "births": 1000.0 * sum(n.offspring for n in first) / ticks_lived / 2,
                         "causes": causes, **e.result()})
    return rows


def report(saved: dict) -> None:
    rows = saved["rows"]
    print(f"settings: { {k: v for k, v in saved['settings'].items() if k != 'halls'} }")
    print(f"{'hall':10s} {'variant':10s} {'optional':>8s} {'fed':>6s} {'collapse':>8s} {'births':>7s} "
          f"{'wage %':>7s} {'near/far food':>14s} {'P(col|early)':>13s} {'P(col|late)':>12s} "
          f"{'P(col|none)':>12s} {'child col':>10s} {'on-shift b':>10s}  causes")
    for label in dict.fromkeys(r["hall"] for r in rows):
        for variant in dict.fromkeys(r["variant"] for r in rows):
            here = [r for r in rows if r["hall"] == label and r["variant"] == variant]
            if not here:
                continue
            m = lambda k: float(np.nanmean([r[k] for r in here]))  # noqa: E731
            s = lambda k: sum(r[k] for r in here)  # noqa: E731
            ratio = lambda a, b: s(a) / s(b) if s(b) else float("nan")  # noqa: E731
            causes: dict = {}
            for r in here:
                for k, v in r["causes"].items():
                    causes[k] = causes.get(k, 0) + v
            n = sum(causes.values()) or 1
            births = s("births_early") + s("births_late") + s("on_shift_births")
            print(f"{label:10s} {variant:10s} {m('optional'):8.3f} {m('fed'):6.3f} {m('collapses'):8.3f} "
                  f"{m('births'):7.3f} {s('wage_eaten') / max(s('eaten'), 1e-12):7.1%} "
                  f"{m('near_food'):6.3f}/{m('far_food'):.3f} "
                  f"{ratio('collapse_after_early', 'births_early'):13.3f} {ratio('collapse_after_late', 'births_late'):12.3f} "
                  f"{ratio('stretches_no_birth_collapsed', 'stretches_no_birth'):12.3f} "
                  f"{ratio('child_collapses', 'children'):10.3f} {s('on_shift_births') / births if births else float('nan'):10.1%}  "
                  + ", ".join(f"{k} {v / n:.0%}" for k, v in sorted(causes.items(), key=lambda kv: -kv[1]) if v))
    print("(P(col|early/late): a founder collapses later in the same off-shift stretch after a birth in its first/second"
          " half; P(col|none): any collapse in a stretch with no birth; child col: collapses per child in its first"
          f" {CHILD_WINDOW} ticks; on-shift b: share of births on shift)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--halls", nargs="+", required=False, default=[], help="label=snapshot path")
    ap.add_argument("--variants", nargs="+", default=["base"], help="name=overrides, or base")
    ap.add_argument("--entries", type=int, default=10)
    ap.add_argument("--scenarios", type=int, default=6)
    ap.add_argument("--ticks", type=int, default=1200)
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--near", type=int, default=3)
    ap.add_argument("--csv", default="runs/o2-surprise.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    halls = [(h.split("=", 1)[0], str(ROOT / h.split("=", 1)[1])) for h in a.halls]
    world = world_of(Path(halls[0][1]))
    variants = [(v, {}) if v == "base" else (v.split("=", 1)[0], parse_overrides(v.split("=", 1)[1]))
                for v in a.variants]
    seeds = [SEED_BASE + k for k in range(a.scenarios)]
    tasks = [(label, path, world, name, ov, seeds, a.ticks, a.founders, a.entries, a.near)
             for label, path in halls for name, ov in variants]
    print(f"O2 surprise: {len(halls)} halls x {len(variants)} variants x {a.entries} entries x {a.scenarios} scenarios",
          flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        rows = [r for part in pool.map(play, tasks) for r in part]
    saved = {"settings": vars(a), "rows": rows}
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
