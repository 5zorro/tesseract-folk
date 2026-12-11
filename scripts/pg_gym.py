"""Relay item PG, the potty gym (5zorro 2026-12-09; docs/plan-occupations.md "The potty gym"): select
warm brains on burying their own poop, a skill gym (AGENT_CONVENTIONS rule 6's exception).

**The AI-LLM's design, vetoable** (5zorro's two stages; the details are the AI-LLM's):

- **World:** the hall's own world (`z_calibrate.world` at hunger --scale, as `t1_walls.py` and the viewer
  build it) with compost holes and the "hole here" sense on (`Config.hole_sense`), in clonal worlds
  (`o2_race.clonal_world`: --founders NPCs all running one brain). Gym-only settings: digs allowed up to a
  post's own cell (`compost_city_radius` 0: 5zorro's "the gym has no posts", without changing the brains'
  work senses), no potty pain (the gym selects on burying itself; pain is the race loop's consequence).
  --ticks stays under `adult_age` (300), so nobody works or walks to a post: founders poop about every
  40 ticks (bowel 0.4 filling at 1% of a 1.0 body a tick), ~6 times in 240 ticks.
- **Events:** every poop, buried or not, and every accident (a full bowel overflows; it can't be buried,
  so it counts as a failure). Per world: `poops + accidents`, of which `hole_poops` were buried.
- **Scores:** stage 1, "dig before pooping": holes dug per event, capped at 1 (known flaw, measured 2026-12-09:
  it rewards dig spam, which crowded out pooping, kept accidents 0.39 of events; stage 2 undid that). Stage 2, "dig, then poop
  in it": buried share, hole_poops / events. Both are per brain, summed over the shared scenarios (every
  brain meets the same seeds: 5zorro's "race them in pairs", as a round robin).
- **What changes:** only the potty weights: the dig and poop outputs' rows and biases, and the hole
  sense's input column. Every other weight stays the hall's, so foraging and work are kept as bred and
  the brains can go back to the race loop as they are. The dig output starts at the warm-start bias
  (`new_output_bias`); generation 0 holds every hall entry as fitted plus mutated copies.
- **Selection:** truncation, on the same --scenarios training seeds every generation (so a kept brain's score is
  comparable across generations; the held-out seeds guard the pass mark against overfitting them). Each generation keeps the --keep best by the stage's score on the
  training scenarios and fills the rest with mutated copies of them (keyed draws). Stage 1 runs
  --stage1 generations; stage 2 runs until the kept group's middle brain buries at least --pass of its
  events on the held-out scenarios (the AI-LLM's pass mark 0.8; the hand-built digger buried ~0.97
  without posts, item I), or --stage2 generations.
- **Stage 3, "clean burying" (added by leg-20261209-230354, the AI-LLM's design, vetoable):** stage 2's
  buried share left two escape routes the race world punishes (`runs/relay-PG/race-*-b.json`, private log
  "item PG", CC1-CC2): pressing dig on one's own open hole (refused, so the tick idles; 43% of 2D race ticks)
  and pooping small and often (4D: +90% poop events, so as many unburied poops a tick as the hall). Stage 3
  scores what costs the NPC: (UNBURIED_WEIGHT x unburied events + refused digs) per 1,000 NPC-ticks, lower is
  better (negated as the score). The weight 10 (the AI-LLM's): an unburied poop is 3-10 ticks of potty pain in
  the race world, a refused dig one idle tick; with weight 1, never digging (~36 unburied a 1,000 NPC-ticks in
  2D) would beat the spammers and selection could slide back to it. It passes when the kept group's held-out
  medians bury at least --pass-mark with at most --clean-mark refused digs per 1,000 NPC-ticks (20: about the
  hand-built digger's in the race world, 14 in 2D). `--start` begins from a gym group (`--stage1 0 --stage2 0 --stage3 N`).
- **Measured, beside the score:** digs per event, refused digs, accidents per event, and on the
  held-out scenarios the kept group's buried share (the pass mark reads these, so the winner's curse
  of the training scenarios doesn't count).

    python scripts/pg_gym.py --smoke
    python scripts/pg_gym.py --dims 2 --out runs/relay-PG/gym-2d.json --save snapshots/pg-best-2d
    python scripts/pg_gym.py --dims 2 --start snapshots/pg-best-2d --stage1 0 --stage2 0 --stage3 20 \
        --out runs/relay-PG/clean-2d.json --save snapshots/pg-clean-2d
    python scripts/pg_gym.py --report-only --out runs/relay-PG/gym-2d.json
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
from sim.brain import Brain  # noqa: E402
from sim.config import Config  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from sim.simulation import Batch, Simulation  # noqa: E402
from sim.snapshot import save_snapshot  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race import clonal_world, fit  # noqa: E402
from o2_race_loop import scenario_seeds  # noqa: E402

POOLS = {2: "snapshots/z3-best-2d", 4: "snapshots/z5-best-4d"}   # the zero-food ladder's halls (item Z, Z5)
GYM_SEED = 9_100        # keyed draws of the gym's mutations: Keys(GYM_SEED).stream(generation, child, SCRIPT)
HOLDOUT_FROM = 1_000    # held-out scenarios start this many seeds after the training ones
COUNTS = ("poops", "accidents", "hole_poops", "holes_dug", "holes_refused")
UNBURIED_WEIGHT = 10.0  # stage 3: an unburied event counts as this many refused digs (see the docstring)


def gym_rules(dims: int, scale: float, extra: dict) -> dict:
    import o5b_calibrate
    import z_calibrate
    d = o5b_calibrate.parser().parse_args([])   # the measured world's defaults, as the viewer builds it
    d.wage = d.base_wage
    return {**z_calibrate.world(dims, d, scale), "compost_holes": True, "hole_sense": True,
            "compost_city_radius": 0.0, "potty_pain": 0.0, **extra}


def potty_parts(sim) -> tuple[int, int, int]:
    """(dig row, poop row, hole-sense column) of a brain fitted to `sim`."""
    return sim.actions.index("dig"), sim.actions.index("poop"), sim.sense_layout()["hole_here"].start


def vary(brain: Brain, parts: tuple, rng, rate: float, scale: float) -> Brain:
    """A copy with only the potty weights mutated: each with chance `rate`, by normal(0, scale)."""
    dig, poop, col = parts
    return vary_weights(brain, [dig, poop], [col], rng, rate, scale)


def vary_weights(brain: Brain, rows: list[int], cols: list[int], rng, rate: float, scale: float) -> Brain:
    """A copy with only these weights mutated, each with chance `rate`, by normal(0, scale): the output
    rows `rows` (their weights from the hidden layer, then their biases) and the input columns `cols` (their
    weights into the hidden layer). The gyms' one mutation (pg_gym, task_gym, hu4_gym); draws in that order."""
    w1, b1, w2, b2 = (a.copy() for a in (brain.w1, brain.b1, brain.w2, brain.b2))
    for arr, idx in ([(w2, (r, slice(None))) for r in rows] + [(b2, (list(rows),)), (w1, (slice(None), list(cols)))]):
        cur = arr[idx]
        mask = rng.random(cur.shape) < rate
        arr[idx] = cur + mask * rng.normal(0.0, scale, cur.shape)
    return Brain(w1, b1, w2, b2, brain.memory, brain.worker)


def measure(task: tuple) -> list[dict]:
    """One brain on the scenarios, one batch: its counts per world."""
    key, brain, rules, seeds, ticks, founders = task
    sims = [clonal_world(rules, seed, founders, brain, log_every=ticks + 1) for seed in seeds]
    batch = Batch(sims)
    npc_ticks = [0] * len(sims)
    for _ in range(ticks):
        batch.step()
        for j, s in enumerate(sims):
            npc_ticks[j] += int(s.pop.live(s.index).size)
    return [{"key": key, "seed": seed, "npc_ticks": n, **{c: int(s.stats.window.get(c, 0)) for c in COUNTS}}
            for seed, s, n in zip(seeds, sims, npc_ticks)]


def totals(rows: list[dict]) -> dict:
    t = {c: sum(r[c] for r in rows) for c in COUNTS}
    events = t["poops"] + t["accidents"]
    n = sum(r.get("npc_ticks", 0) for r in rows)
    t.update(events=events, dig=min(t["holes_dug"] / events, 1.0) if events else 0.0,
             buried=t["hole_poops"] / events if events else 0.0,
             accident=t["accidents"] / events if events else 0.0,
             # stage 3's cost per 1,000 NPC-ticks (nan before npc_ticks was kept), and refused digs alone
             cost=1000.0 * (UNBURIED_WEIGHT * (events - t["hole_poops"]) + t["holes_refused"]) / n if n else float("nan"),
             refused_k=1000.0 * t["holes_refused"] / n if n else float("nan"))
    return t


def score(rows: list[dict], stage: int) -> float:
    t = totals(rows)
    return {1: t["dig"], 2: t["buried"], 3: -t["cost"]}[stage]


def run(a) -> dict:
    rules = gym_rules(a.dims, a.scale, a.extra)
    probe = Simulation(Config(**{**rules, "initial_npcs": 1}))
    parts = potty_parts(probe)
    hall = [fit(e["brain"], probe) for e in load_brain_pool(ROOT / (a.start or a.pool))][: a.entries or None]
    train = scenario_seeds(0, a.scenarios)
    held = scenario_seeds(HOLDOUT_FROM, a.scenarios)
    mut = (a.rate, a.mut_scale)
    pop = list(hall)
    for c in range(a.size - len(pop)):                       # generation 0: the hall, then mutated copies
        pop.append(vary(hall[c % len(hall)], parts, keyed.Keys(GYM_SEED).stream(0, c, keyed.SCRIPT), *mut))
    gens, g_in_stage, final = [], 0, []
    stage = 1 if a.stage1 else 2 if a.stage2 else 3
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        for g in range(a.stage1 + a.stage2 + a.stage3):
            if stage == 1 and g_in_stage >= a.stage1:
                stage, g_in_stage = 2, 0
            if stage == 2 and g_in_stage >= a.stage2:      # stage 2 ran out without passing
                stage, g_in_stage = 3, 0
            rows = [r for part in ex.map(measure, [(i, b, rules, train, a.ticks, a.founders)
                                                   for i, b in enumerate(pop)]) for r in part]
            by = [[r for r in rows if r["key"] == i] for i in range(len(pop))]
            order = sorted(range(len(pop)), key=lambda i: -score(by[i], stage))
            kept = order[: a.keep]
            final = [pop[i] for i in kept]   # kept now: pop is replaced by the next generation below (review F1)
            hrows = [r for part in ex.map(measure, [(i, pop[i], rules, held, a.ticks, a.founders)
                                                    for i in kept]) for r in part]
            held_t = [totals([r for r in hrows if r["key"] == i]) for i in kept]
            gen = {"generation": g, "stage": stage, "all": [totals(b) for b in by], "kept": kept, "held": held_t,
                   "held_median_buried": float(np.median([t["buried"] for t in held_t])),
                   "held_median_cost": float(np.median([t["cost"] for t in held_t])),
                   "held_median_refused_k": float(np.median([t["refused_k"] for t in held_t]))}
            gens.append(gen)
            line(gen)
            g_in_stage += 1
            passed = gen["held_median_buried"] >= a.pass_mark
            if stage == 2 and passed:
                if not a.stage3:
                    break
                stage, g_in_stage = 3, 0                  # the kept group goes on to stage 3
            elif stage == 3 and (passed and gen["held_median_refused_k"] <= a.clean_mark or g_in_stage >= a.stage3):
                break                                     # stage 3 passed, or used its --stage3 generations
            parents = [pop[i] for i in kept]
            pop = parents + [vary(parents[c % len(parents)], parts,
                                  keyed.Keys(GYM_SEED).stream(g + 1, c, keyed.SCRIPT), *mut)
                             for c in range(a.size - len(parents))]
    if a.save and final:
        save_pool(final, rules, ROOT / a.save)
    return {"settings": {k: v for k, v in vars(a).items() if k not in ("jobs", "report_only")},
            "parts": list(parts), "generations": gens}


def refuse_existing(ap, save: str | None) -> None:
    """The gyms' --save check: never overwrite a snapshot folder (a saved pool may be cited in a plan)."""
    if save and (ROOT / save).exists():
        ap.error(f"--save {save} exists: pick a new folder (a saved pool may be cited)")


def save_pool(brains: list[Brain], rules: dict, path: Path) -> None:
    """The kept brains as a snapshot whose NPCs carry them (load_brain_pool reads NPCs too), in the
    gym's own world, so `--brains-from` / o2_race_loop pools can start from it."""
    sim = Simulation(Config(**{**rules, "initial_npcs": len(brains)}), log_every=10**9)
    for npc, b in zip(sim.npcs, brains):
        npc.brain = b
    save_snapshot(sim, path)


def line(gen: dict) -> None:
    alls = gen["all"]
    kept = [alls[i] for i in gen["kept"]]
    pick = {1: "dig", 2: "buried", 3: "cost"}[gen["stage"]]
    print(f"gen {gen['generation']:>3} stage {gen['stage']}: all {pick} mean {np.mean([t[pick] for t in alls]):.3f} "
          f"best {(min if pick == 'cost' else max)(t[pick] for t in alls):.3f}; kept dig {np.median([t['dig'] for t in kept]):.3f} "
          f"buried {np.median([t['buried'] for t in kept]):.3f} accident {np.median([t['accident'] for t in kept]):.3f} "
          f"refused/dug {sum(t['holes_refused'] for t in kept)}/{sum(t['holes_dug'] for t in kept)}; "
          f"held-out median buried {gen['held_median_buried']:.3f}"
          + (f" cost {gen['held_median_cost']:.1f} refused/1k {gen['held_median_refused_k']:.1f}"
             if "held_median_cost" in gen else ""), flush=True)


def report(saved: dict) -> None:
    s = saved["settings"]
    print(f"PG potty gym, {s['dims']}D, start {s.get('start') or s['pool']}, {s['size']} brains a generation, keep {s['keep']}, "
          f"{s['scenarios']} scenarios x {s['ticks']} ticks x {s['founders']} founders, hunger x{s['scale']}")
    print("medians of the kept group; dig = holes dug per event (capped at 1), buried = hole poops per event, "
          "events = poops + accidents; held-out = the kept brains on scenarios they weren't picked on")
    for gen in saved["generations"]:
        line(gen)


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--pool", default=None, help="default: the zero-food hall for --dims (POOLS)")
    ap.add_argument("--entries", type=int, default=0, help="use only the first N hall entries (0: all)")
    ap.add_argument("--scale", type=float, default=0.6, help="hunger scale (t1_walls' default)")
    ap.add_argument("--size", type=int, default=40, help="brains a generation")
    ap.add_argument("--keep", type=int, default=10)
    ap.add_argument("--stage1", type=int, default=6, help="generations selected on digging before pooping")
    ap.add_argument("--stage2", type=int, default=30, help="most generations selected on burying")
    ap.add_argument("--stage3", type=int, default=0, help="most generations of clean burying (0: none)")
    ap.add_argument("--pass-mark", type=float, default=0.8, dest="pass_mark")
    ap.add_argument("--clean-mark", type=float, default=20.0, dest="clean_mark",
                    help="stage 3 passes at most this many refused digs per 1,000 NPC-ticks (and --pass-mark buried)")
    ap.add_argument("--start", default=None, help="begin from this pool instead of the hall (e.g. a gym group)")
    ap.add_argument("--rate", type=float, default=0.3, help="chance a potty weight mutates in a child")
    ap.add_argument("--mut-scale", type=float, default=0.5, dest="mut_scale")
    ap.add_argument("--scenarios", type=int, default=4)
    ap.add_argument("--ticks", type=int, default=240, help="under adult_age (300): nobody works")
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--set", default="", help="extra rules, e.g. compost_hole_ticks=100")
    ap.add_argument("--smoke", action="store_true", help="4 entries, 8 brains, 2+2 generations, 2 scenarios, 120 ticks")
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
    if not (a.stage1 or a.stage2 or a.stage3):
        ap.error("--stage1, --stage2 and --stage3 are all 0: nothing to run")
    if not (a.smoke or a.out):
        ap.error("--out is needed (except with --smoke)")
    refuse_existing(ap, a.save)
    a.pool = a.pool or POOLS[a.dims]
    a.extra = parse_overrides(a.set) if a.set else {}
    if a.smoke:
        a.entries, a.size, a.keep, a.stage1, a.stage2, a.scenarios, a.ticks = 4, 8, 2, 2, 2, 2, 120
    saved = run(a)
    if a.out:
        out = ROOT / a.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
