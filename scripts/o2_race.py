"""O2 race (5zorro, 2026-11-20): is a nursery that jumped a consistent hall of
fame, or a lucky one? Race every hall-of-fame entry on shared scenarios.

The M2 arena's method (`scripts/arena.py`, plan-m2 slice R14) in rung A's
world: each brain plays the same --scenarios short test worlds (common random
numbers: map, posts and draws are the same for every brain), each as a clonal
world (all --founders NPCs carry that exact brain), for --ticks (under
old age, collapse aging off, so no founder dies). Per brain and scenario:
- optional and forced attendance (o2_rung_a.Attend), wage share;
- founders' collapses per 1,000 ticks; fed to mate (o2_step0.Intake).

A group is the nurseries trained at one setting (`--nurseries` paths, the
world taken from the first; every nursery must share it except its seed).
`--naive` adds each nursery's source M2 pool (its hall of fame, in the same
world) as the reference.

Report, per group:
- **how much is the brain:** the brains x scenarios split of attendance and
  of collapse rate (`arena.components`): r = the brain's share of one
  scenario's score, with shared luck cancelled (r shared) or not (r alone);
- **per nursery:** mean race attendance, collapse rate and fed to mate of its
  hall of fame, and the share of its entries above the group's median
  attendance (a consistent hall has most entries there);
- **does attendance pay with luck removed:** Spearman of brain-mean attendance
  with brain-mean collapse rate and fed to mate;
- **does the hall's own merit see it:** Spearman of each entry's
  hall-of-fame merit (track record) with its race attendance and collapses.

    python scripts/o2_race.py --nurseries "snapshots/o2a/persist-n10*-a-n*" --naive --csv runs/o2-race-4d.json
    python scripts/o2_race.py --report-only --csv runs/o2-race-4d.json
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import Config, Simulation  # noqa: E402
from sim import keyed  # noqa: E402
from sim.config import parse_overrides  # noqa: E402
from sim.simulation import Batch  # noqa: E402
from sim.nursery import add_new_outputs, grow_to_world  # noqa: E402
from sim.snapshot import load_snapshot  # noqa: E402
from sim.stats import CAUSES  # noqa: E402
from sim import sandbox  # noqa: E402
from sim.sandbox import SANDBOX_COUNTERS  # noqa: E402
from arena import components, spearman, tests_for  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from mr1_ladder import read_meta  # noqa: E402
from o2_rung_a import Attend  # noqa: E402
from o2_step0 import Intake  # noqa: E402

SEED_BASE = 70_000_000          # scenario seeds: shared by every brain in a run
VARIES = {"seed"}               # what may differ between a group's nurseries


def world_of(path: Path, extra: dict | None = None) -> dict:
    """A snapshot's rules, minus what may differ between nurseries, plus `extra`."""
    cfg = load_snapshot(path, log_every=10**9).cfg.to_dict()
    return {**{k: v for k, v in cfg.items() if k not in VARIES}, **(extra or {})}


def fit(brain, sim):
    """An old brain made to fit this world as seed_brains would: the eat_pack and
    dig outputs (if this world has them) with the low bias and their queue inputs,
    then work senses at zero weight. In that order: widening first shifted every
    input after the queue (fresh review 2026-11-27; the first potty run's round 0).
    Last, in a world with worker nets (O3), a one-net brain gets a worker that is an
    exact copy of its forager, as seed_brains splits a pool (else setting it raises). Before that split, the
    world's hidden width (`nursery.grow_to_world`, plan-brain-size BS1)."""
    brain = add_new_outputs(brain, sim)
    if brain.n_in < sim.n_inputs:
        brain = brain.widen(sim.n_inputs)
    # The hidden width before the worker split, as seed_brains. Keyed at entity 0: fit sees one brain, not
    # its pool index, so brains fitted into one world share the new units' incoming weights; they are
    # silent (zero outgoing), so what a race measures doesn't depend on them.
    brain = grow_to_world(brain, sim, sim.keys.stream(0, 0, keyed.GROW_HIDDEN))
    if sim.cfg.worker_net and brain.worker is None:
        brain = brain.split_worker()
    return brain


def sandbox_offset(sim) -> int:
    """The index of the first sandbox sense in `sim`'s input vector: the sandbox senses end the work senses."""
    return sim.sense_layout()["work"].stop - sandbox.inputs(sim.cfg)


def insert_sandbox_groups(brain, sim, names: tuple):
    """`brain` with zero-weight inputs for the sandbox sense groups `names` (e.g. ("chime", "buffer")), inserted
    where `sim`'s layout puts them. `fit`'s widen only appends, which is right for a trailing group but puts a middle
    one (the chime and its buffer come before the filler and the count-up, `sandbox.layout`) on the wrong senses.
    The caller names the groups the brain lacks: a brain doesn't record its senses. Raises unless the result has
    `sim`'s input count (call it before `fit`)."""
    base = sandbox_offset(sim)
    at, missing = [], 0
    for name, start, size in sandbox.layout(sim.cfg):
        if name in names:
            at += [base + start - missing] * size          # an index of the old brain: earlier missing groups aren't in it
            missing += size
    if brain.n_in + len(at) != sim.n_inputs:
        raise ValueError(f"a brain of {brain.n_in} inputs plus {names} ({len(at)}) isn't this world's {sim.n_inputs}")
    return brain.insert_inputs(at)


def hall(path: Path) -> list[dict]:
    """A snapshot's hall-of-fame entries: brain and merit."""
    sim = load_snapshot(path, log_every=10**9)
    out = []
    for e in sim.hall_of_fame:
        lives = e.get("lives", 0) or 0       # the engine's merit is -excess_sum / (lives + prior); this is
        merit = e["excess_sum"] / lives if lives and "excess_sum" in e else e.get("rate", float("nan"))  # its mean excess
        out.append({"brain": e["brain"], "merit": float(merit), "id": int(e.get("id", -1))})
    return out


def play(task: tuple) -> list[dict]:
    """One nursery's hall of fame on the shared scenarios: one batch per entry."""
    label, brains_from, world, seeds, ticks, founders = task
    return race_brains(label, hall(Path(brains_from)), world, seeds, ticks, founders)


def clonal_world(world: dict, seed: int, founders: int, brain, log_every: int = 100) -> Simulation:
    """One race world: `world`'s rules with no collapse age penalty, `founders` NPCs, and
    every founder running `brain` (fitted to the world). race_brains' worlds, and the
    viewer's (scripts/view.py), so what is watched is what was measured."""
    sim = Simulation(Config(**{**world, "collapse_age_penalty": 0, "initial_npcs": founders, "seed": seed}),
                     log_every=log_every)
    brain = fit(brain, sim)                    # naive M2 brains lack the work senses (and eat_pack)
    for npc in sim.npcs:                       # a clonal world: every founder is this brain
        npc.brain = brain
        npc.source = -1
    return sim


def race_brains(label: str, entries: list[dict], world: dict, seeds: list[int], ticks: int,
                founders: int, watch=None) -> list[dict]:
    """Race brains (dicts with "brain" and "merit") on the shared scenarios,
    each in clonal worlds: one batch per brain. `watch(sim)`, if given, makes a
    watcher per world with `after_tick()` (called after every tick) and `result()
    -> dict` (added to the world's row after the race): extra measures for one
    script (o5b_calibrate's groups, o3c_two_halls' attendance split)."""
    rows = []
    for k, entry in enumerate(entries):
        sims = [clonal_world(world, seed, founders, entry["brain"], log_every=max(ticks, 1)) for seed in seeds]
        attends = [Attend(s, 0) for s in sims]
        intakes = [Intake(s, 0) for s in sims]
        watchers = [watch(s) for s in sims] if watch else []
        batch = Batch(sims)
        for _ in range(ticks):
            batch.step()
            for a, i in zip(attends, intakes):
                a.after_tick()
                i.after_tick()
            for w in watchers:
                w.after_tick()
        for n, (seed, sim, a, i) in enumerate(zip(seeds, sims, attends, intakes)):
            first = [n for n in sim.npcs if n.origin == ""]
            shift = sum(h.get("work_shift_ticks", 0) for h in sim.stats.history) + \
                sim.stats.window.get("work_shift_ticks", 0)
            post = sum(h.get("work_post_ticks", 0) for h in sim.stats.history) + \
                sim.stats.window.get("work_post_ticks", 0)
            rows.append({"nursery": label, "entry": k, "merit": entry["merit"], "seed": seed,
                         "optional": a.share("optional"), "forced": a.share("forced"),
                         "wage_share": post / shift if shift else float("nan"),
                         "collapses": 1000.0 * sum(n.collapses for n in first) / max(sum(n.lifetime for n in first), 1),
                         "founders_left": len(first), "fed": i.fed_share(),
                         "eats": sum(h.get("eats", 0) for h in sim.stats.history) + sim.stats.window.get("eats", 0),
                         "eats_pack": sum(h.get("eats_pack", 0) for h in sim.stats.history)
                         + sim.stats.window.get("eats_pack", 0),
                         # compost holes and potty pain (measured, never scored: rule 6): poop actions,
                         # those buried, accidents; NPC-ticks in the worker net's hours (O3, every NPC); collapses by cause are world totals (every NPC in the
                         # world, newborns too), unlike "collapses" above (founders only); sandbox task
                         # counts (O5) are world totals too (0 with sandbox off)
                         **{k: sum(h.get(k, 0) for h in sim.stats.history) + sim.stats.window.get(k, 0)
                            for k in ("poops", "hole_poops", "holes_dug", "accidents", "worker_ticks", "work_paid", "work_unpaid")
                            + tuple(f"collapse_{c}" for c in CAUSES) + SANDBOX_COUNTERS},
                         **(watchers[n].result() if watchers else {})})
    return rows


def grid(rows: list[dict], key: str) -> tuple[np.ndarray, list]:
    """brains x scenarios of `key` (brains as (nursery, entry))."""
    brains = sorted({(r["nursery"], r["entry"]) for r in rows})
    seeds = sorted({r["seed"] for r in rows})
    at = {(r["nursery"], r["entry"], r["seed"]): r[key] for r in rows}
    return np.array([[at.get((n, e, s), np.nan) for s in seeds] for n, e in brains], float), brains


def report(saved: dict) -> None:
    rows = saved["rows"]
    print(f"settings: { {k: v for k, v in saved['settings'].items() if k != 'nurseries'} }")
    print(f"{len({(r['nursery'], r['entry']) for r in rows})} brains x {len({r['seed'] for r in rows})} scenarios")
    for key in ("optional", "collapses", "fed"):
        g, _ = grid(rows, key)
        g = g[np.isfinite(g).all(axis=1)]
        if g.shape[0] < 2 or g.shape[1] < 2:
            print(f"  {key:9s}: too few finite brains or scenarios to split")
            continue
        c = components(g)
        print(f"  {key:9s}: brain var {c['brain']:.4g}, shared luck {c['scenario']:.4g}, leftover {c['leftover']:.4g}; "
              f"r shared {c['r_shared']:.2f} (scenarios for 0.8: {tests_for(c['r_shared']):.1f}), "
              f"r alone {c['r_alone']:.2f}")
    opt, brains = grid(rows, "optional")
    col, _ = grid(rows, "collapses")
    fed, _ = grid(rows, "fed")
    mo, mc, mf = np.nanmean(opt, axis=1), np.nanmean(col, axis=1), np.nanmean(fed, axis=1)
    median = float(np.nanmedian(mo))
    merit = {(r["nursery"], r["entry"]): r["merit"] for r in rows}
    print(f"\nper nursery (hall-of-fame entries raced; group median attendance {median:.3f}):")
    print(f"{'nursery':52s} {'entries':>7s} {'optional':>9s} {'best':>6s} {'> median':>9s} {'collapses':>10s} "
          f"{'fed':>6s} {'merit~opt':>10s} {'merit~col':>10s}")
    for n in sorted({b[0] for b in brains}):
        idx = [i for i, b in enumerate(brains) if b[0] == n]
        m = [merit[brains[i]] for i in idx]
        print(f"{n[-52:]:52s} {len(idx):7d} {np.nanmean(mo[idx]):9.3f} {np.nanmax(mo[idx]):6.3f} "
              f"{np.mean(mo[idx] > median):9.0%} {np.nanmean(mc[idx]):10.3f} {np.nanmean(mf[idx]):6.3f} "
              f"{spearman(m, mo[idx]):+10.2f} {spearman(m, mc[idx]):+10.2f}")
    ok = np.isfinite(mo) & np.isfinite(mc)
    print(f"\nbrain means, luck removed: attendance vs collapses {spearman(mo[ok], mc[ok]):+.3f}, "
          f"vs fed to mate {spearman(mo[ok], mf[ok]):+.3f}")
    print("(merit: hall-of-fame track record, collapses above the population's, lower is better; "
          "merit~opt negative = the hall ranks good attenders higher)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nurseries", nargs="+", default=[], help="snapshot paths or globs (one setting)")
    ap.add_argument("--naive", action="store_true", help="also race each nursery's source M2 pool")
    ap.add_argument("--scenarios", type=int, default=6)
    ap.add_argument("--ticks", type=int, default=1200)
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--set", default="", help="rules on top of the nurseries' world, e.g. wage_rule=pack")
    ap.add_argument("--csv", default="runs/o2-race.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    paths = sorted({Path(p) for spec in a.nurseries for p in glob.glob(str(ROOT / spec))})
    if not paths:
        ap.error("no nurseries matched")
    extra = parse_overrides(a.set)
    world = world_of(paths[0], extra)
    for p in paths[1:]:
        other = world_of(p, extra)
        diff = sorted(k for k in world if world[k] != other.get(k))
        if diff:
            raise SystemExit(f"{p.name} is a different world from {paths[0].name}: {diff}")
    seeds = [SEED_BASE + k for k in range(a.scenarios)]
    items = [(p.name, str(p)) for p in paths]
    if a.naive:
        sources = sorted({read_meta(p)["source"] for p in paths})
        items += [(f"naive {Path(s).name}", str(ROOT / s)) for s in sources]
    tasks = [(label, src, world, seeds, a.ticks, a.founders) for label, src in items]
    print(f"O2 race: {len(items)} halls of fame x {a.scenarios} scenarios x {a.ticks} ticks", flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        rows = [r for part in pool.map(play, tasks) for r in part]
    lost = [r for r in rows if r["founders_left"] != a.founders]
    if lost:
        print(f"warning: {len(lost)} scenario worlds lost founders (old age?)")
    saved = {"settings": {**vars(a), "world": {k: world[k] for k in ("dims", "food_growth_rate", "wage")}},
             "rows": rows}
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
