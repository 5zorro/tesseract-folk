"""Relay item TL step TL3, the task gym (docs/plan-occupations.md "O5s step 4"): select warm brains on doing their
own sandbox tasks at the post (the countdown, the count-up, the filler), a skill gym (AGENT_CONVENTIONS rule 6's
exception: a skill an NPC needs for itself, as the potty gym's burying). R2's default after TL1-TL2: in 2D race
rounds raised countdowns only to 11% of the hand-built script's and left the count-up and the filler unlearned; in
4D the hall does no task at all.

**The AI-LLM's design, vetoable** (5zorro's "one hall per task kind"; the stages and scores are the AI-LLM's):

- **Shape:** `pg_gym.py`'s. Clonal worlds (`o2_race.clonal_world`: --founders NPCs all running one brain), the same
  --scenarios training seeds every generation, truncation selection (keep --keep, fill with mutated copies, keyed
  draws), the kept group re-scored on held-out seeds each generation.
- **What changes** (--parts): `sandbox` (the default) only the sandbox weights: the `sandbox` output's row and bias,
  and the sandbox senses' input columns (task, filler and count-up groups: `sim/sandbox.py` `input_groups`); `moves`
  those plus the move outputs' rows and biases (card TL-i option c, branch A of TL3b's slow thinking: the countdown
  needs a walk to a station, through move rows the default can't change). The sandbox senses read zero off shift and
  without a post, but the output biases act on every tick, so the press bias changes pressing off shift too and,
  with `moves`, the move biases change the off-shift walk (`pg_gym.vary_weights`).
- **World:** the three-task world (`tl_world.py`) at the race loop's hunger and wage for --dims (2D x0.3 wage 1, the
  TL loop's round 0; 4D x1.0 wage 4, TL1's choice). Every stage keeps all three kinds on, so the senses (the brain's
  shape) never change; a stage changes the settings and which pay it scores. Gym-only settings: every founder starts
  at `adult_age`, so all hold a post from tick 1 (the race founders take one at 300); breeding is out of reach
  (`reproduce_min_mass`; a child with another brain would take a post: gotchas.md, use it rather than `actions_off`).
- **Stages, easiest first** (STAGES): 1 the countdown, easy (20-tick countdowns, walked to the post, posts fixed, no
  far pain: the world where the script did 0.94); 2 the countdown in the TL world (4-tick countdowns and LW's loiter
  rules, `tl_world.TL_SET`); 3 the countdown and the count-up, TL world; 4 all three, TL world (the race world's own
  pay). A stage runs up to its --gens generations and ends early after --patience generations without a new best
  held-out median score, counted only once its held-out median countdown share is above 0 (a stage that hasn't
  started isn't cut: 4D's stage 1 in TL3b was). The kept group of the stage's best generation (held-out median
  score) starts the next stage, and the last stage's is the saved pool. A brain with no shift ticks (no score)
  ranks last.
- **Score** (per brain, over its training worlds): sandbox pay earned minus what the presses cost, per 1,000 on-shift
  post-holder ticks, in food. Pay is `sandbox_wage` per countdown or count-up done and `sandbox_filler_wage` per paid
  filler press, for the kinds the stage scores. Every press, paid or not, costs `sandbox_effort` ticks of
  `nutrient_decay` in every nutrient (`sandbox.act`); priced as the food that would replace it at the best rate the
  world feeds (`press_price`: no satiation, the mean food profile). That is the world's own price, and it is low (a
  task's pay buys ~220 presses in the TL world), so spam is cheap here as in the race; refused presses per 1,000
  shift ticks are printed beside the score (gotchas.md: score what the race world charges, show the rest).
- **Measured, beside the score:** countdowns done / opened, count-ups on target / opened and spoiled / opened, paid
  filler presses and refused presses per 1,000 shift ticks, founders' collapses per 1,000 NPC-ticks; the same on
  the held-out scenarios for the kept group (the stop rule reads these, so the winner's curse doesn't count).
  Spawns (top-ups after a death) are printed too: a newborn running another brain could take a post past tick 300.

    python scripts/task_gym.py --smoke
    python scripts/task_gym.py --dims 2 --out runs/relay-TL/gym-2d.json --save snapshots/tl-gym-2d
    python scripts/task_gym.py --dims 4 --out runs/relay-TL/gym-4d.json --save snapshots/tl-gym-4d
    python scripts/task_gym.py --report-only --out runs/relay-TL/gym-2d.json
    python scripts/task_gym.py --stages chime --pool snapshots/tl-gym-2d-s2x16b --scenarios 16 --out ... --save ...
    python scripts/task_gym.py --deaf snapshots/<a chime-trained pool> --scenarios 16 --out ...
    python scripts/task_gym.py --stages direction --parts moves --gens 8 0 0 0 --pool ... --scenarios 16 --out ...

Relay item G3 added (plan-memory-reaction MR3 "The chime on task-trained brains"; the AI-LLM's design, vetoable):
`--stages chime` (CHIME_STAGES: the chime and its buffer in the TL world, the cue faded 1 / 0.5 / 0.25 / 0; a pool
without the chime gets its columns by `fit_pool`), `--deaf` (tasks done as saved minus chime-and-buffer-zeroed, cue
0, held out) and `--stages direction` (DIRECTION_STAGES: scored on the far station's tasks only, counted by
`StationTally`, which `far` in the report reads).

The report adds, per stage, the median Spearman between a kept brain's training and held-out score: near 0, the
scenarios don't rank brains and selection picks luck (TL3b, check SB).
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

from sim import keyed, sandbox  # noqa: E402
from sim.brain import Brain  # noqa: E402
from sim.config import Config  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from sim.simulation import Batch, Simulation  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race import clonal_world, fit, insert_sandbox_groups, sandbox_offset  # noqa: E402
from o2_race_loop import scenario_seeds  # noqa: E402
from pg_gym import HOLDOUT_FROM, refuse_existing, save_pool, vary_weights  # noqa: E402
from bs_distinct import brain_key  # noqa: E402
import tl_world  # noqa: E402

POOLS = {2: "snapshots/tl-best-2d", 4: "snapshots/z5-best-4d"}     # TL2's 2D pool; Z5's 4D hall (TL1)
WORLD = {2: (0.3, 1.0), 4: (1.0, 4.0)}      # (hunger scale, wage): the TL loops' (plan "O5s step 4")
GYM_SEED = 9_200        # keyed draws of the gym's mutations: Keys(GYM_SEED).stream(generation, child, SCRIPT)
GYM_ONLY = {"reproduce_min_mass": 1e9}      # no births (the docstring); founders' ages are set in `world_at`
EASY = "sandbox_task_ticks=20,walk_to_shift=true,post_moves=false,post_far_pain=0,sandbox_margin=1"
# stage: (name, the rules added to the three-task world, the kinds whose pay it scores)
STAGES = {1: ("countdown, easy", EASY, ("countdown",)),
          2: ("countdown, TL world", tl_world.TL_SET, ("countdown",)),
          3: ("countdown and count-up, TL world", tl_world.TL_SET, ("countdown", "countup")),
          4: ("all three, TL world", tl_world.TL_SET, ("countdown", "countup", "filler"))}
# Relay item G3 (the rerun's next step, plan-memory-reaction MR3 "The chime on task-trained brains"; the AI-LLM's
# design under carry-on rule R2, vetoable): the chime as stages, from a pool that already walks to its tasks (TL's).
# The TL world with G3's chime (a random station named for one tick, workable 2 ticks later) and buffer (the name
# kept as a fading sense for 12 ticks); the task senses show at the cue's strength, faded stage by stage, so at the
# last stage only the chime and its buffer say which station. With the chime on, a "countdown" is the chime's task.
CHIME = "sandbox_chime=true,sandbox_chime_delay=2,sandbox_chime_memory=12"
CHIME_GROUPS = ("chime", "buffer")         # the groups a pool from a world without the chime lacks
CHIME_STAGES = {k: (f"chime, cue {cue}", f"{tl_world.TL_SET},{CHIME},sandbox_chime_cue={cue}", ("countdown",))
                for k, cue in ((1, 1), (2, 0.5), (3, 0.25), (4, 0))}
# The direction gym (plan-memory-reaction MR3 "The direction gym", DG-2; the AI-LLM's design under R2 and R3,
# vetoable): 82-84% of the tasks TL's pool does are at station 0, the post's own cell, where workers stand (DG-1b),
# so standing there is the escape route; scored on the far station's tasks only (station 1), it pays only a worker
# that walks where its task is shown (the chime at cue 1: random stations, nothing to remember).
DIRECTION_STAGES = {1: ("far station only, chime cue 1", f"{tl_world.TL_SET},{CHIME},sandbox_chime_cue=1", ("far",))}
STAGE_SETS = {"tasks": STAGES, "chime": CHIME_STAGES, "direction": DIRECTION_STAGES}
STATION_COUNTS = ("far_opened", "far_done", "station_miscount")
COUNTS = ("sandbox_opened", "sandbox_done", "sandbox_refused", "sandbox_filler_done", "sandbox_countup_opened",
          "sandbox_countup_done", "sandbox_countup_spoiled", "collapses", "spawns", "deaths")


def stage_rules(dims: int, scale: float, wage: float, stage: int, extra: dict, stages: str = "tasks") -> dict:
    return {**tl_world.world(scale, dims, wage, STAGE_SETS[stages][stage][1]), **GYM_ONLY, **extra}


def fit_pool(brain, sim):
    """A pool brain fitted to the gym's world: in a world with the chime (--stages chime or direction), a brain from
    a world without it gets zero-weight chime and buffer inputs where the layout puts them (before the filler and the
    count-up), first (`o2_race.fit` alone would append them: gotchas.md)."""
    if sim.cfg.sandbox_chime and brain.n_in < sim.n_inputs:
        brain = insert_sandbox_groups(brain, sim, CHIME_GROUPS)
    return fit(brain, sim)


def deafen(brain, sim):
    """`brain` (fitted to `sim`) with the chime and buffer inputs zeroed, in its memory and worker nets too: the
    deaf control of the chime check. `g1_gym.versions` zeroes the forager's only (its pools are one-net brains);
    the two differ on purpose-built pools only (openitems, leg-20261211-170407)."""
    cols = []
    base = sandbox_offset(sim)
    for name, start, size in sandbox.layout(sim.cfg):
        if name in CHIME_GROUPS:
            cols += range(base + start, base + start + size)

    def zero(b):
        if b is None:
            return None
        w1 = b.w1.copy()
        if b.n_hidden:
            w1[:, cols] = 0.0
            w2 = b.w2.copy()
        else:                                   # linear: w2 reads the inputs directly (Brain.insert_inputs)
            w2 = b.w2.copy()
            w2[:, cols] = 0.0
        return Brain(w1, b.b1.copy(), w2, b.b2.copy(), zero(b.memory), zero(b.worker))
    return zero(brain)


PARTS = ("sandbox", "moves")


def task_parts(sim, parts: str = "sandbox") -> tuple[list[int], list[int]]:
    """(the output rows, the input columns) the gym mutates in a brain fitted to `sim`: the sandbox action's row
    (with `moves`, then the move actions' rows), and the sandbox senses (the last `sandbox.inputs` columns of the
    work senses)."""
    work = sim.sense_layout()["work"]
    rows = [sim.actions.index("sandbox")]
    if parts == "moves":
        rows += [i for i, name in enumerate(sim.actions) if name.startswith("move")]
    return rows, list(range(sandbox_offset(sim), work.stop))


def food_per_tick(sim) -> float:
    """Food that replaces one tick of nutrient_decay at the best rate the world feeds: a tick takes nutrient_decay
    from every nutrient; a bite of food (bite_size) gives nutrition_per_bite x its profile (no satiation), averaged
    over the food types. hu4_gym's upkeep uses it too."""
    c = sim.cfg
    per_food = c.nutrition_per_bite / c.bite_size * float(np.asarray(sim.world.profiles).sum(axis=1).mean())
    return c.nutrient_decay * c.n_nutrients / per_food


def press_price(sim) -> float:
    """Food that replaces one press's effort: a press takes sandbox_effort ticks of nutrient_decay."""
    return sim.cfg.sandbox_effort * food_per_tick(sim)


def world_at(rules: dict, seed: int, founders: int, brain) -> Simulation:
    """A clonal world whose founders are adults, so each holds a post from tick 1."""
    sim = clonal_world(rules, seed, founders, brain, log_every=10**9)
    for npc in sim.npcs:
        npc.age = sim.cfg.adult_age
    return sim


class StationTally:
    """One world's per-NPC countdowns opened and done at the far station (station 1), read around each tick: the
    engine counts tasks done but not where. A task was done at station k when its owner's record was open at k
    before the tick and a press closed it (`sandbox._close` sets NEXT to tick + 1 + sandbox_gap; an expiry sets
    tick + gap, a shift's end 0). The owed-task tally can't tell: the meal-break pay clears it before the press
    (the fresh review, leg-20261211-170407). Each tick's count is checked against the engine's `sandbox_done`
    counter and any difference kept (`station_miscount`). Only in chime worlds (`measure`)."""

    def __init__(self, sim):
        self.sim = sim
        self.far_opened = self.far_done = self.station_miscount = 0

    def before(self) -> None:
        s = self.sim
        self.open = {k: (int(t[sandbox.STATION]), int(t[sandbox.OPENED])) for k, t in s.npc_tasks.items()
                     if t[sandbox.STATION] >= 0}
        self.engine_done = s.stats.window.get("sandbox_done", 0)

    def after(self) -> None:
        s, done = self.sim, 0
        pressed = s.tick + 1 + s.cfg.sandbox_gap        # s.tick: the tick just run (as `measure` reads it)
        for k, t in s.npc_tasks.items():
            was = self.open.get(k)
            if t[sandbox.STATION] >= 0 and was != (int(t[sandbox.STATION]), int(t[sandbox.OPENED])):
                self.far_opened += int(t[sandbox.STATION] == 1)
            if was and t[sandbox.STATION] < 0 and t[sandbox.NEXT] == pressed:
                done += 1
                self.far_done += int(was[0] == 1)
        self.station_miscount += abs(done - (s.stats.window.get("sandbox_done", 0) - self.engine_done))


def measure(task: tuple) -> list[dict]:
    """One brain on the scenarios, one batch: its counts per world, with on-shift post-holder ticks, and (with
    per-NPC tasks) the far station's countdowns (StationTally)."""
    key, brain, rules, seeds, ticks, founders = task
    sims = [world_at(rules, seed, founders, brain) for seed in seeds]
    batch = Batch(sims)
    P = batch.pop
    shift, npc_ticks = [0] * len(sims), [0] * len(sims)
    tallies = [StationTally(s) for s in sims]
    # chime worlds only: there a task's station is random and it opens 2 ticks before it can be done; without the
    # chime a task can open and be done in one tick, unseen by `before` (the fresh review's F2), and stations alternate
    per_npc = bool(sims[0].cfg.sandbox_per_npc and sims[0].cfg.sandbox_chime)
    for _ in range(ticks):
        if per_npc:
            for tl in tallies:
                tl.before()
        batch.step()
        for j, s in enumerate(sims):
            if per_npc:
                tallies[j].after()
            live = s.pop.live(s.index)
            npc_ticks[j] += int(live.size)
            posts = P.post[live]            # read after the step: s.tick is the tick just run (it advances first)
            held = posts >= 0
            if held.any():
                starts = np.array([start for _, start in s.posts])
                shift[j] += int(sandbox.shift_is_on(s.tick, starts[posts[held]], s.cfg).sum())
    return [{"key": key, "seed": seed, "shift_ticks": sh, "npc_ticks": n,
             **{c: int(s.stats.window.get(c, 0)) for c in COUNTS}, **{c: getattr(tl, c) for c in STATION_COUNTS}}
            for seed, s, sh, n, tl in zip(seeds, sims, shift, npc_ticks, tallies)]


def totals(rows: list[dict], kinds: tuple, cfg, price: float) -> dict:
    """Sums over a brain's worlds, its score (food per 1,000 shift ticks) and the measures beside it."""
    t = {c: sum(r[c] for r in rows) for c in COUNTS}
    t.update({c: sum(r.get(c, 0) for r in rows) for c in STATION_COUNTS})      # files before DG-2 lack them
    sh, n = sum(r["shift_ticks"] for r in rows), sum(r["npc_ticks"] for r in rows)
    pay = {"countdown": cfg.sandbox_wage * t["sandbox_done"], "countup": cfg.sandbox_wage * t["sandbox_countup_done"],
           "filler": cfg.sandbox_filler_wage * t["sandbox_filler_done"], "far": cfg.sandbox_wage * t["far_done"]}
    presses = (t["sandbox_done"] + t["sandbox_countup_done"] + t["sandbox_filler_done"] + t["sandbox_countup_spoiled"]
               + t["sandbox_refused"])

    def per(x, d, k=1.0):
        return k * x / d if d else float("nan")
    t.update(shift_ticks=sh, npc_ticks=n, presses=presses,
             score=per(sum(pay[k] for k in kinds) - price * presses, sh, 1000.0),
             countdown=per(t["sandbox_done"], t["sandbox_opened"]), far=per(t["far_done"], t["far_opened"]),
             countup=per(t["sandbox_countup_done"], t["sandbox_countup_opened"]),
             spoiled=per(t["sandbox_countup_spoiled"], t["sandbox_countup_opened"]),
             filler_k=per(t["sandbox_filler_done"], sh, 1000.0), refused_k=per(t["sandbox_refused"], sh, 1000.0),
             collapses_k=per(t["collapses"], n, 1000.0))
    return t


def distinct(brains: list) -> list:
    """The pool's distinct brains, in order (an exported pool can be mostly clones: gotchas.md)."""
    seen, out = set(), []
    for b in brains:
        k = brain_key(b)
        if k not in seen:
            seen.add(k)
            out.append(b)
    return out


def ranked(alls: list[dict]) -> list[int]:
    """Brain indices, best score first; a brain with no score (no shift ticks: nan) last."""
    return sorted(range(len(alls)), key=lambda i: -alls[i]["score"] if alls[i]["score"] == alls[i]["score"] else np.inf)


def run(a, measure=measure, executor=None) -> dict:
    """The gym; `measure` and `executor` (default: a process pool of --jobs) are swappable for tests."""
    table = STAGE_SETS[a.stages]
    stages = [s for s in table if a.gens[s - 1] > 0]
    rules = {s: stage_rules(a.dims, a.scale, a.wage, s, a.extra, a.stages) for s in stages}
    probes = {s: Simulation(Config(**{**rules[s], "initial_npcs": 1})) for s in stages}
    first = probes[stages[0]]
    assert len({p.n_inputs for p in probes.values()}) == 1, "every stage must keep the brain's shape"
    parts = task_parts(first, a.parts)
    hall = distinct([fit_pool(e["brain"], first) for e in load_brain_pool(ROOT / a.pool)])[: a.entries or None]
    hall = hall[: a.size]                                     # generation 0 is --size brains, at most
    if not hall:
        raise SystemExit(f"no brains in {a.pool}")
    train, held = scenario_seeds(0, a.scenarios), scenario_seeds(HOLDOUT_FROM, a.scenarios)
    mut = (a.rate, a.mut_scale)
    pop = list(hall)
    for c in range(a.size - len(pop)):                       # generation 0: the hall, then mutated copies
        pop.append(vary_weights(hall[c % len(hall)], *parts, keyed.Keys(GYM_SEED).stream(0, c, keyed.SCRIPT), *mut))
    gens, final, g = [], [], 0
    with executor or ProcessPoolExecutor(max_workers=a.jobs) as ex:
        for stage in stages:
            kinds, cfg, price = table[stage][2], probes[stage].cfg, press_price(probes[stage])
            best, since, started, best_group = -np.inf, 0, False, None
            for g_in in range(a.gens[stage - 1]):
                rows = [r for part in ex.map(measure, [(i, b, rules[stage], train, a.ticks, a.founders)
                                                       for i, b in enumerate(pop)]) for r in part]
                alls = [totals([r for r in rows if r["key"] == i], kinds, cfg, price) for i in range(len(pop))]
                kept = ranked(alls)[: a.keep]
                hrows = [r for part in ex.map(measure, [(i, pop[i], rules[stage], held, a.ticks, a.founders)
                                                        for i in kept]) for r in part]
                held_t = [totals([r for r in hrows if r["key"] == i], kinds, cfg, price) for i in kept]
                gen = {"generation": g, "stage": stage, "price": price, "all": alls, "kept": kept, "held": held_t,
                       **{f"held_median_{m}": float(np.median([t[m] for t in held_t]))
                          for m in ("score", "countdown", "far", "countup", "spoiled", "filler_k", "refused_k",
                                    "collapses_k")}}
                gens.append(gen)
                line(gen)
                g += 1
                started = started or gen["held_median_countdown"] > 0
                score = gen["held_median_score"]
                score = -np.inf if np.isnan(score) else score       # a kept brain without a score: never "best"
                if best_group is None or score > best:
                    best, since, best_group = score, 0, [pop[i] for i in kept]
                elif started:
                    since += 1
                last = g_in == a.gens[stage - 1] - 1 or since >= a.patience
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
            "parts": [list(p) for p in parts], "generations": gens}


def deaf_check(a, measure=measure, executor=None) -> dict:
    """G3's measure on a chime-trained pool (--deaf): each distinct brain as saved and deafened (`deafen`) in the last
    chime stage's world (cue 0: only the chime and its buffer name the station) on the held-out scenarios. Its lift
    (countdowns done / opened, as saved minus deaf) is what the chime is worth to the brain; the G1 gym's lift in
    tasks done instead of steps on the named station."""
    stage = max(CHIME_STAGES)
    rules = stage_rules(a.dims, a.scale, a.wage, stage, a.extra, "chime")
    probe = Simulation(Config(**{**rules, "initial_npcs": 1}))
    cfg, price = probe.cfg, press_price(probe)
    brains = distinct([fit_pool(e["brain"], probe) for e in load_brain_pool(ROOT / a.deaf)])
    brains = brains[: a.entries or None]
    held = scenario_seeds(HOLDOUT_FROM, a.scenarios)
    tasks = [(2 * i + v, deafen(b, probe) if v else b, rules, held, a.ticks, a.founders)
             for i, b in enumerate(brains) for v in (0, 1)]
    with executor or ProcessPoolExecutor(max_workers=a.jobs) as ex:
        rows = [r for part in ex.map(measure, tasks) for r in part]
    out = [{"entry": i, **{arm: totals([r for r in rows if r["key"] == 2 * i + v], ("countdown",), cfg, price)
                           for v, arm in ((0, "saved"), (1, "deaf"))}} for i in range(len(brains))]
    return {"settings": {k: v for k, v in vars(a).items() if k not in ("jobs", "report_only")}, "deaf_check": out}


def deaf_report(saved: dict) -> None:
    s, rows = saved["settings"], saved["deaf_check"]
    print(f"chime deaf check, {s['dims']}D, pool {s['deaf']}, {len(rows)} distinct brains, the last chime stage's world "
          f"(cue 0), {s['scenarios']} held-out scenarios x {s['ticks']} ticks x {s['founders']} founders")
    for m in ("countdown", "score"):
        lift = np.array([r["saved"][m] - r["deaf"][m] for r in rows], dtype=float)
        lift = lift[np.isfinite(lift)]
        se = lift.std(ddof=1) / np.sqrt(len(lift)) if len(lift) > 1 else float("nan")
        print(f"  {m:>9}: saved {np.nanmean([r['saved'][m] for r in rows]):.4f}, deaf "
              f"{np.nanmean([r['deaf'][m] for r in rows]):.4f}, lift {lift.mean():+.4f} (se {se:.4f}, "
              f"{int((lift > 0).sum())} of {len(lift)} brains above 0)")
    print("countdown = tasks done / opened (with the chime on, a countdown is the chime's task); score = the gym's "
          "(pay minus the presses' price, food per 1,000 shift ticks); lift = saved minus deaf, per brain, then the mean")


def line(gen: dict) -> None:
    alls = gen["all"]
    kept = [alls[i] for i in gen["kept"]]

    def med(ts, m):
        return float(np.median([t[m] for t in ts]))
    print(f"gen {gen['generation']:>3} stage {gen['stage']}: score mean {np.mean([t['score'] for t in alls]):.2f} "
          f"best {max(t['score'] for t in alls):.2f}; kept countdown {med(kept, 'countdown'):.3f} countup "
          f"{med(kept, 'countup'):.3f} spoiled {med(kept, 'spoiled'):.3f} filler/1k {med(kept, 'filler_k'):.1f} "
          f"refused/1k {med(kept, 'refused_k'):.0f}; held-out median score {gen['held_median_score']:.2f} countdown "
          f"{gen['held_median_countdown']:.3f} far {gen.get('held_median_far', float('nan')):.3f} countup "
          f"{gen['held_median_countup']:.3f} filler/1k "
          f"{gen['held_median_filler_k']:.1f} refused/1k {gen['held_median_refused_k']:.0f} collapses/1k "
          f"{gen['held_median_collapses_k']:.2f} spawns {sum(t['spawns'] for t in gen['held'])}", flush=True)


def report(saved: dict) -> None:
    s = saved["settings"]
    print(f"TL task gym, {s['dims']}D, start {s['pool']}, hunger x{s['scale']} wage {s['wage']}, {s['size']} brains a "
          f"generation, keep {s['keep']}, {s['scenarios']} scenarios x {s['ticks']} ticks x {s['founders']} founders")
    print("score = sandbox pay minus the presses' effort, food per 1,000 on-shift ticks (the stage's kinds); "
          "countdown and countup = done / opened; far = the far station's countdowns done / opened (chime worlds "
          "only, StationTally); medians of the kept group, then of it on held-out scenarios")
    table = STAGE_SETS[s.get("stages", "tasks")]      # files from before G3's chime stages are "tasks"
    for st in sorted({g["stage"] for g in saved["generations"]}):
        print(f"  stage {st}: {table[st][0]} (scores {', '.join(table[st][2])})")
    for gen in saved["generations"]:
        line(gen)
    for st, (rho, gap) in sorted(selection_check(saved).items()):
        print(f"stage {st}: kept brains' training vs held-out score, median Spearman {rho:.2f}, median train minus "
              f"held-out {gap:.2f} (near 0 Spearman: the scenarios don't rank brains)")


def selection_check(saved: dict) -> dict:
    """Per stage: the median over its generations of the Spearman between the kept brains' training and held-out
    scores, and the median gap (training minus held-out). TL3b's check SB."""
    def rank(x):
        return np.argsort(np.argsort(x)).astype(float)
    per: dict = {}
    for g in saved["generations"]:
        tr = np.array([g["all"][i]["score"] for i in g["kept"]])
        he = np.array([t["score"] for t in g["held"]])
        if len(tr) > 2 and np.isfinite(tr).all() and np.isfinite(he).all():
            per.setdefault(g["stage"], []).append((np.corrcoef(rank(tr), rank(he))[0, 1], float(np.median(tr - he))))
    return {st: (float(np.median([r for r, _ in v])), float(np.median([d for _, d in v]))) for st, v in per.items()}


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--pool", default=None, help="default: POOLS for --dims")
    ap.add_argument("--entries", type=int, default=0, help="use only the first N distinct brains (0: all)")
    ap.add_argument("--scale", type=float, default=None, help="hunger scale (default: WORLD for --dims)")
    ap.add_argument("--wage", type=float, default=None, help="the posts' wage (default: WORLD for --dims)")
    ap.add_argument("--size", type=int, default=40, help="brains a generation")
    ap.add_argument("--keep", type=int, default=10)
    ap.add_argument("--gens", type=int, nargs=4, default=[8, 8, 8, 8], metavar=("S1", "S2", "S3", "S4"),
                    help="most generations per stage (0 skips a stage)")
    ap.add_argument("--patience", type=int, default=4,
                    help="a stage ends after this many generations without a new best held-out median score")
    ap.add_argument("--parts", choices=PARTS, default="sandbox", help="which weights mutate (the docstring)")
    ap.add_argument("--rate", type=float, default=0.3, help="chance a sandbox weight mutates in a child")
    ap.add_argument("--mut-scale", type=float, default=0.5, dest="mut_scale")
    ap.add_argument("--scenarios", type=int, default=4)
    ap.add_argument("--ticks", type=int, default=600, help="two days: two shifts per founder, one post move")
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--set", default="", help="extra rules for every stage")
    ap.add_argument("--stages", choices=tuple(STAGE_SETS), default="tasks",
                    help="tasks: TL's four task stages; chime: G3's chime stages, the cue faded (CHIME_STAGES); "
                         "direction: one stage scored on the far station's tasks (DIRECTION_STAGES)")
    ap.add_argument("--deaf", default=None, metavar="POOL",
                    help="no training: POOL's distinct brains as saved and deafened (chime and buffer zeroed) on the "
                         "held-out scenarios of the last --stages chime stage (cue 0); writes --out")
    ap.add_argument("--smoke", action="store_true", help="2 brains, 4 a generation, 1 generation a stage, 2 "
                                                         "scenarios, 300 ticks")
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
        saved = json.loads((ROOT / a.out).read_text())
        deaf_report(saved) if "deaf_check" in saved else report(saved)
        return
    if a.dims not in WORLD and (a.scale is None or a.wage is None or (a.pool is None and not a.deaf)):
        ap.error(f"no default world or pool for --dims {a.dims}: give --scale, --wage and --pool")
    scale, wage = WORLD.get(a.dims, (a.scale, a.wage))
    a.scale = scale if a.scale is None else a.scale
    a.wage = wage if a.wage is None else a.wage
    a.extra = parse_overrides(a.set) if a.set else {}
    if a.deaf:
        if not a.out:
            ap.error("--deaf needs --out")
        saved = deaf_check(a)
        write_out(a.out, saved)
        deaf_report(saved)
        return
    if not any(a.gens):
        ap.error("--gens are all 0: nothing to run")
    if not (a.smoke or a.out):
        ap.error("--out is needed (except with --smoke)")
    refuse_existing(ap, a.save)
    a.pool = a.pool or POOLS[a.dims]
    if a.smoke:
        a.entries, a.size, a.keep, a.gens, a.scenarios, a.ticks = 2, 4, 2, [1, 1, 1, 1], 2, 300
    saved = run(a)
    if a.out:
        write_out(a.out, saved)
    report(saved)


def write_out(path: str, saved: dict) -> None:
    out = ROOT / path
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(saved, default=float))


if __name__ == "__main__":
    main()
