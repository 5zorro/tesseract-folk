"""Relay item HU4, the hunter gym (docs/plan-hunting.md HU4; 5zorro's design, card HU2L-a, 2026-12-09): grow a hunter
net from random brains, never trained, on prey that starts stationary and everywhere and is thinned step by step, then
moves. A skill gym (AGENT_CONVENTIONS rule 6's exception: striking and eating prey is a skill an NPC needs for
itself); fleeing and banding stay unscored.

**The AI-LLM's design, vetoable** (the steps are 5zorro's; the numbers, the score and the gym-only settings are the
AI-LLM's):

- **Shape:** `task_gym.py`'s (itself `pg_gym.py`'s). Clonal worlds (`o2_race.clonal_world`: --founders NPCs all
  running one brain), the same --scenarios training seeds every generation, truncation selection (keep --keep, fill
  with mutated copies, keyed draws), the kept group re-scored on held-out seeds each generation. 16 scenarios by
  default: with 4, the task gym's selection picked luck once brains differed by less than the scenarios' noise
  (predictions.md "item TL step TL3 (continued)").
- **Generation 0:** --size random brains, the founders of a world built with seed GYM_SEED (`Brain` initialisation;
  `--pool` starts from a saved group instead). The whole net is the hunter net, so every weight may mutate: every
  output row and bias and every input column (`pg_gym.vary_weights`; the hidden biases stay as drawn), each with
  chance --rate (0.05: ~100 of a 2D brain's ~2,000 weights a child, since the task gym's wider mutation stalled it).
- **World:** the play world without work (`o2_check.rules(dims, "no work", ...)`), wild food off and none at the start
  (as HU2L), `hunting` and `eat_pack_action` on, hunger x--hunger, only creature kind A (kind B, which flees, is
  level 2's: plan "Choices"). Gym-only: no births (`reproduce_min_mass`) and no top-ups (`min_population` 0), so
  every NPC-tick is a founder running the scored brain.
- **Steps, easiest first** (STAGES: creatures per cell, ticks between a creature's moves, body mass): 1 one per cell,
  stationary (a move every 100,000 ticks), body 0.25 (a full map of default bodies would take all the soil: plan
  HU4 "What the code needs first"); 2 one per 4 cells, moving every 10 ticks, body 0.25; 3 one per 16 cells, every
  5 ticks, body 1.0 (the default); 4 one per 64 cells, every 3 ticks (kind A's default), body 1.0. A step ends after
  --gens generations, after --patience without a new best held-out median score (counted once that median is above
  0), or when it passes: the kept group's held-out median score reaches --pass x the upkeep, the food per 1,000
  NPC-ticks that replaces hunger at the best rate the world feeds (`task_gym.food_per_tick`), i.e. its hunters feed
  themselves on prey alone. The upkeep is hunger only: strikes cost `attack_effort` more, so a group that passes
  while spamming strikes may still lose weight (the refused strikes are printed beside it). (A kill count was the first pass mark; random brains already make ~20 kills per 1,000
  NPC-ticks on step 1's prey, smoke run, so it said nothing.) The best generation's kept group starts the next step
  and is the saved pool.
- **Score** (per brain, over its training worlds): food eaten per 1,000 NPC-ticks. No food grows and none starts on
  the map, so all of it came from kills (a kill packs the body: `sim/creatures.py` "Hunting"); a brain that strikes
  but doesn't eat, or eats nothing because it never kills, scores 0. Strikes cost effort (`attack_effort`), which the
  world charges as hunger, so strike spam is priced as the world prices it (the potty gym's lesson: score what the
  world charges).
- **Measured, beside the score:** kills, strikes and refused strikes per 1,000 NPC-ticks, collapses per 1,000
  NPC-ticks; the floor is generation 0's median (random brains) on the training scenarios.

    python scripts/hu4_gym.py --smoke
    python scripts/hu4_gym.py --dims 2 --out runs/relay-HU4/gym-2d.json --save snapshots/hu4-gym-2d
    python scripts/hu4_gym.py --report-only --out runs/relay-HU4/gym-2d.json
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

from sim import keyed  # noqa: E402
from sim.config import Config  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from sim.simulation import Batch, Simulation  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_check import rules as o2_rules  # noqa: E402
from o2_race import clonal_world, fit  # noqa: E402
from o2_race_loop import scenario_seeds  # noqa: E402
from o2_step0 import Intake  # noqa: E402
from pg_gym import HOLDOUT_FROM, refuse_existing, save_pool, vary_weights  # noqa: E402
from task_gym import distinct, food_per_tick, ranked, selection_check  # noqa: E402

GYM_SEED = 9_400        # generation 0's random brains, and the mutations: Keys(GYM_SEED).stream(generation, child, SCRIPT)
GYM_ONLY = {"reproduce_min_mass": 1e9, "min_population": 0}     # no births, no top-ups (the docstring)
# step: (name, creatures per cell, ticks between a creature's moves, body mass)
STAGES = {1: ("stationary, one a cell", 1.0, 100_000, 0.25),
          2: ("one per 4 cells, moving every 10 ticks", 0.25, 10, 0.25),
          3: ("one per 16 cells, moving every 5 ticks", 1 / 16, 5, 1.0),
          4: ("one per 64 cells, moving every 3 ticks", 1 / 64, 3, 1.0)}
COUNTS = ("strikes", "strikes_refused", "kills", "collapses", "spawns", "deaths")
MEASURES = ("score", "kills_k", "strikes_k", "refused_k", "collapses_k")


def stage_rules(dims: int, hunger: float, stage: int, extra: dict) -> dict:
    r = o2_rules(dims, "no work", 0.0, 0, 0.0)
    _, density, move, body = STAGES[stage]
    cells = r["size"] ** dims
    r.update(initial_food_fraction=0.0, hunting=True, eat_pack_action=True,
             creature_counts=f"{max(1, round(cells * density))}+0", creature_move_every=f"{move}+1",
             creature_body=body, nutrient_decay=r["nutrient_decay"] * hunger, **GYM_ONLY)
    return {**r, **extra}


def all_parts(sim) -> tuple[list[int], list[int]]:
    """Every output row and every input column of a brain fitted to `sim`."""
    b = sim.npcs[0].brain
    return list(range(b.w2.shape[0])), list(range(b.n_in))


def measure(task: tuple) -> list[dict]:
    """One brain on the scenarios, one batch: its counts per world, with food eaten and NPC-ticks."""
    key, brain, rules, seeds, ticks, founders = task
    sims = [clonal_world(rules, seed, founders, brain, log_every=10**9) for seed in seeds]
    intakes = [Intake(s, 0) for s in sims]
    batch = Batch(sims)
    for _ in range(ticks):
        batch.step()
        for i in intakes:
            i.after_tick()
    return [{"key": key, "seed": seed, "eaten": i.eaten, "npc_ticks": i.npc_ticks,
             **{c: int(s.stats.window.get(c, 0)) for c in COUNTS}}
            for seed, s, i in zip(seeds, sims, intakes)]


def totals(rows: list[dict]) -> dict:
    """Sums over a brain's worlds, its score (food eaten per 1,000 NPC-ticks) and the measures beside it."""
    t = {c: sum(r[c] for r in rows) for c in COUNTS + ("eaten", "npc_ticks")}
    n = t["npc_ticks"]

    def per(x, d, k=1000.0):
        return k * x / d if d else float("nan")
    t.update(score=per(t["eaten"], n), kills_k=per(t["kills"], n), strikes_k=per(t["strikes"], n),
             refused_k=per(t["strikes_refused"], n), collapses_k=per(t["collapses"], n))
    return t


def first_brains(rules: dict, size: int, pool: str | None, probe) -> list:
    """Generation 0: a saved group (--pool, its distinct brains), else --size random brains (a world's founders)."""
    if pool:
        return distinct([fit(e["brain"], probe) for e in load_brain_pool(ROOT / pool)])[:size]
    sim = Simulation(Config(**{**rules, "initial_npcs": size, "seed": GYM_SEED}), log_every=10**9)
    return [fit(n.brain, probe) for n in sim.npcs]


def run(a, measure=measure, executor=None) -> dict:
    """The gym; `measure` and `executor` (default: a process pool of --jobs) are swappable for tests."""
    stages = [s for s in STAGES if a.gens[s - 1] > 0]
    rules = {s: stage_rules(a.dims, a.hunger, s, a.extra) for s in stages}
    probes = {s: Simulation(Config(**{**rules[s], "initial_npcs": 1})) for s in stages}
    first = probes[stages[0]]
    upkeep = {s: 1000.0 * food_per_tick(p) for s, p in probes.items()}      # food per 1,000 NPC-ticks
    assert len({p.n_inputs for p in probes.values()}) == 1, "every step must keep the brain's shape"
    parts = all_parts(first)
    train, held = scenario_seeds(0, a.scenarios), scenario_seeds(HOLDOUT_FROM, a.scenarios)
    mut = (a.rate, a.mut_scale)
    hall = first_brains(rules[stages[0]], a.size, a.pool, first)
    if not hall:
        raise SystemExit(f"no brains in {a.pool}")
    pop = list(hall) + [vary_weights(hall[c % len(hall)], *parts, keyed.Keys(GYM_SEED).stream(0, c, keyed.SCRIPT), *mut)
                        for c in range(a.size - len(hall))]
    gens, final, floor, g = [], [], {}, 0
    with executor or ProcessPoolExecutor(max_workers=a.jobs) as ex:
        for stage in stages:
            best, since, started, best_group = -np.inf, 0, False, None
            for g_in in range(a.gens[stage - 1]):
                rows = [r for part in ex.map(measure, [(i, b, rules[stage], train, a.ticks, a.founders)
                                                       for i, b in enumerate(pop)]) for r in part]
                alls = [totals([r for r in rows if r["key"] == i]) for i in range(len(pop))]
                if not floor:                        # generation 0: random brains (or the --pool group)
                    floor = {m: float(np.nanmedian([t[m] for t in alls])) for m in MEASURES}
                kept = ranked(alls)[: a.keep]
                hrows = [r for part in ex.map(measure, [(i, pop[i], rules[stage], held, a.ticks, a.founders)
                                                        for i in kept]) for r in part]
                held_t = [totals([r for r in hrows if r["key"] == i]) for i in kept]
                gen = {"generation": g, "stage": stage, "all": alls, "kept": kept, "held": held_t,
                       **{f"held_median_{m}": float(np.median([t[m] for t in held_t])) for m in MEASURES}}
                gen["upkeep"] = upkeep[stage]
                gen["passed"] = gen["held_median_score"] >= a.pass_upkeep * upkeep[stage]
                gens.append(gen)
                line(gen)
                g += 1
                started = started or gen["held_median_score"] > 0
                score = gen["held_median_score"]
                score = -np.inf if np.isnan(score) else score       # a kept brain without a score: never "best"
                if best_group is None or score > best:
                    best, since, best_group = score, 0, [pop[i] for i in kept]
                elif started:
                    since += 1
                last = g_in == a.gens[stage - 1] - 1 or since >= a.patience or gen["passed"]
                parents = best_group if last else [pop[i] for i in kept]
                final = best_group
                if last and stage == stages[-1]:
                    break
                pop = parents + [vary_weights(parents[c % len(parents)], *parts,
                                              keyed.Keys(GYM_SEED).stream(g, c, keyed.SCRIPT), *mut)
                                 for c in range(a.size - len(parents))]
                if last:
                    break
    if a.save and final:
        save_pool(final, rules[stages[-1]], ROOT / a.save)
    return {"settings": {k: v for k, v in vars(a).items() if k not in ("jobs", "report_only")},
            "parts": [len(p) for p in parts], "floor": floor, "generations": gens}


def line(gen: dict) -> None:
    alls = gen["all"]
    kept = [alls[i] for i in gen["kept"]]

    def med(ts, m):
        return float(np.nanmedian([t[m] for t in ts]))
    print(f"gen {gen['generation']:>3} step {gen['stage']}: score mean {np.nanmean([t['score'] for t in alls]):.2f} "
          f"best {np.nanmax([t['score'] for t in alls]):.2f}; kept kills/1k {med(kept, 'kills_k'):.2f} strikes/1k "
          f"{med(kept, 'strikes_k'):.1f} refused/1k {med(kept, 'refused_k'):.1f}; held-out median score "
          f"{gen['held_median_score']:.2f} kills/1k {gen['held_median_kills_k']:.2f} strikes/1k "
          f"{gen['held_median_strikes_k']:.1f} refused/1k {gen['held_median_refused_k']:.1f} collapses/1k "
          f"{gen['held_median_collapses_k']:.2f} (upkeep {gen['upkeep']:.2f}){' PASS' if gen['passed'] else ''}",
          flush=True)


def report(saved: dict) -> None:
    s, f = saved["settings"], saved["floor"]
    print(f"HU4 hunter gym, {s['dims']}D, start {s['pool'] or 'random brains'}, hunger x{s['hunger']}, {s['size']} brains "
          f"a generation, keep {s['keep']}, {s['scenarios']} scenarios x {s['ticks']} ticks x {s['founders']} founders, "
          f"mutation {s['rate']} x {s['mut_scale']}, pass mark {s['pass_upkeep']} x the upkeep")
    print("score = food eaten per 1,000 NPC-ticks (all of it from kills); medians of the kept group, then of it on "
          "held-out scenarios")
    print(f"floor (generation 0, every brain, training scenarios): score {f['score']:.2f} kills/1k {f['kills_k']:.2f} "
          f"strikes/1k {f['strikes_k']:.1f} refused/1k {f['refused_k']:.1f} collapses/1k {f['collapses_k']:.2f}")
    for st in sorted({g["stage"] for g in saved["generations"]}):
        print(f"  step {st}: {STAGES[st][0]}, body {STAGES[st][3]}")
    if s.get("set"):
        print(f"  --set {s['set']} overrides these steps' rules")
    for gen in saved["generations"]:
        line(gen)
    for st, (rho, gap) in sorted(selection_check(saved).items()):
        print(f"step {st}: kept brains' training vs held-out score, median Spearman {rho:.2f}, median train minus "
              f"held-out {gap:.2f} (near 0 Spearman: the scenarios don't rank brains)")


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--pool", default=None, help="start from a saved group (default: random brains)")
    ap.add_argument("--hunger", type=float, default=1.0, help="nutrient_decay x this")
    ap.add_argument("--size", type=int, default=40, help="brains a generation")
    ap.add_argument("--keep", type=int, default=10)
    ap.add_argument("--gens", type=int, nargs=4, default=[10, 10, 10, 10], metavar=("S1", "S2", "S3", "S4"),
                    help="most generations per step (0 skips a step)")
    ap.add_argument("--patience", type=int, default=4,
                    help="a step ends after this many generations without a new best held-out median score")
    ap.add_argument("--pass", type=float, default=1.0, dest="pass_upkeep",
                    help="a step ends when the kept group's held-out median score reaches this x the upkeep")
    ap.add_argument("--rate", type=float, default=0.05, help="chance a weight mutates in a child")
    ap.add_argument("--mut-scale", type=float, default=0.5, dest="mut_scale")
    ap.add_argument("--scenarios", type=int, default=16)
    ap.add_argument("--ticks", type=int, default=300)
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--set", default="", help="extra rules for every step")
    ap.add_argument("--smoke", action="store_true", help="4 brains, keep 2, 1 generation a step, 2 scenarios, "
                                                         "100 ticks, 10 founders")
    ap.add_argument("--out", default=None)
    ap.add_argument("--save", default=None, help="snapshot folder for the last kept group")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--report-only", action="store_true")
    return ap


def main() -> None:
    from sim.config import parse_overrides
    ap = parser()
    a = ap.parse_args()
    if a.report_only:
        if not a.out:
            ap.error("--report-only needs --out")
        report(json.loads((ROOT / a.out).read_text()))
        return
    if not any(a.gens):
        ap.error("--gens are all 0: nothing to run")
    if not (a.smoke or a.out):
        ap.error("--out is needed (except with --smoke)")
    refuse_existing(ap, a.save)
    a.extra = parse_overrides(a.set) if a.set else {}
    if a.smoke:
        a.size, a.keep, a.gens, a.scenarios, a.ticks, a.founders = 4, 2, [1, 1, 1, 1], 2, 100, 10
    saved = run(a)
    if a.out:
        out = ROOT / a.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
