"""Relay item G1a, the memory gym (5zorro 2026-11-30, "chime first"; docs/plan-memory-reaction.md
"MR3: memory gym"): does short-term memory get used when a sense requires it?

The world is O5b's (`o5b_calibrate.world`: the zero-food race loop's rules, sandbox duties, the
plain wage cut to --wage-fraction, --sandbox-wage a task) with the chime on (`sandbox_chime`,
sim/sandbox.py): when a task is due, a one-tick chime tells the post's workers which of its two
stations it is at (drawn at random), and the task can be worked only --delays ticks later, for
`sandbox_task_ticks` (--window) ticks. Nothing marks the task after the chime (at the default `sandbox_chime_cue` 0; a chime buffer set through --set, G2b, does).

Brains: every entry of --pool (Z3's 2D hall by default: single-net workers that never heard a
chime), fitted to the world (`o2_race.fit`: the sandbox output at the low new-output bias, the new
senses at zero weight), in --variants versions: version 0 is deaf (the chime inputs keep zero
weight: the floor), versions 1.. get small random weights on the chime inputs (two, four with the buffer) (normal, sd
1 / sqrt(inputs), Brain.random's own scale; keyed on (entry, version), purpose SCRIPT). Each
version is raced as the races do (`o2_race.race_brains`: clonal worlds, shared scenarios) at each
delay, twice: with memory working, then with its memory inputs held at the version's own mean
on-shift memory from the first race (`o3c_two_halls.clamp_memory`, the O3c clamp): "memory held".

Measured per chime event (a post's chime, and each of its workers in the post's area or within
reach at the chime): whether the worker stood on the named station (hit) and on the other one
(wrong) at the end of any tick from the one before the task can be worked to the one before it
closes (where it must stand to work it). With `sandbox_per_npc` (through --set; relay item G3's rerun) each
worker's own task chimes to it alone, and an event is one worker's chime, counted when it is near its post. The skill is hits minus wrongs, per worker-event: 0 for a
worker that ignores the chime (the station is a coin toss), 1 for one that always goes to the
named station and never the other. Measured, not scored or selected on (rule 6): this script ranks
nothing; it reports whether any version beats the deaf floor and whether memory carries it (memory
working minus memory held). The reaction queue (3 ticks in this world) also carries a chime-tick
choice forward, and is not held: a "memory held" skill above 0 is the queue's or a reflex's.

Halves: the scenarios are split in two; a version picked as best on half A is re-read on half B
(the winner's curse: with 80 random versions the best of one half is high by luck alone).

    python scripts/g1_gym.py --smoke
    python scripts/g1_gym.py --delays 1 2 4 8 --csv runs/relay-G1/gym-2d.json
    python scripts/g1_gym.py --report-only --csv runs/relay-G1/gym-2d.json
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
from sim.simulation import Simulation  # noqa: E402
from sim.work import within_reach  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race import fit, race_brains  # noqa: E402
from o2_race_loop import scenario_seeds  # noqa: E402
from o3c_two_halls import MemWatch, clamp_memory  # noqa: E402
import o5b_calibrate  # noqa: E402

GYM_SEED = 7_000   # keyed draws of the chime weights: Keys(GYM_SEED).stream(entry, version, SCRIPT)


class ChimeWatch(MemWatch):
    """Per world: the chime events' hits and wrongs (see the docstring), and the workers' mean
    on-shift memory (MemWatch, for the clamp)."""

    def __init__(self, sim):
        super().__init__(sim)
        self.events: list[dict] = []
        self.worker_events = self.hits = self.wrongs = self.both = self.events_seen = 0

    def after_tick(self) -> None:
        super().after_tick()                     # MemWatch: on-shift memory sums in total / n
        sim, cfg, P = self.sim, self.sim.cfg, self.sim.pop
        live = sim._by_id(P.live(sim.index))
        ids = P.id[live]

        def near(s, cell) -> bool:
            return bool(within_reach(P.pos[s], cell, cfg.size) or sandbox.in_area(cfg, P.pos[s], cell))

        if cfg.sandbox_per_npc:
            # G3 rerun (G3r-3, the AI-LLM's design under carry-on rule R3, docs/plan-memory-reaction.md MR3):
            # each worker's own task chimes to it alone, so an event is one worker's chime, counted for it
            # when it is near its post at the chime (as a post's workers are below). `sandbox._chiming` is
            # the engine's own chime test on one record; the public `sandbox.chiming` reads per-post tasks only.
            for s in live[P.post[live] >= 0]:
                t = sim.npc_tasks.get(int(P.id[s]))
                if t is None or not sandbox._chiming(sim, t):
                    continue
                cell = sim.posts[int(P.post[s])][0]
                self._open(t, cell, {int(P.id[s])} if near(s, cell) else set())
        else:
            for p, (cell, _) in enumerate(sim.posts):
                if sandbox.chiming(sim, p):
                    w = live[P.post[live] == p]
                    self._open(sim.tasks[p], cell, {int(P.id[s]) for s in w if near(s, cell)})
        if not self.events:
            return
        where = {int(i): tuple(int(v) for v in P.pos[s]) for i, s in zip(ids, live)}
        keep = []
        for e in self.events:
            if e["from"] <= sim.tick <= e["to"]:
                for i in e["ids"]:
                    pos = where.get(i)
                    if pos == e["named"]:
                        e["hit"].add(i)
                    elif pos == e["other"]:
                        e["wrong"].add(i)
            if sim.tick >= e["to"]:
                self.worker_events += len(e["ids"])
                self.hits += len(e["hit"])
                self.wrongs += len(e["wrong"])
                self.both += len(e["hit"] & e["wrong"])
            else:
                keep.append(e)
        self.events = keep

    def _open(self, t: list, cell, ids: set) -> None:
        """One chime event on task record t (at the post at `cell`), for the worker ids that heard it near."""
        cfg, st = self.sim.cfg, int(t[sandbox.STATION])
        self.events_seen += 1
        self.events.append({"ids": ids, "named": sandbox.station_cell(cfg, cell, st),
                            "other": sandbox.station_cell(cfg, cell, 1 - st),
                            "from": int(t[sandbox.OPENED]) - 1,
                            "to": int(t[sandbox.OPENED]) + cfg.sandbox_task_ticks - 2,
                            "hit": set(), "wrong": set()})

    def result(self) -> dict:
        return {"mem_sum": np.atleast_1d(self.total).tolist(), "mem_n": self.n, "chimes": self.events_seen,
                "worker_events": self.worker_events, "hits": self.hits, "wrongs": self.wrongs, "both": self.both}


def world(a, delay: int) -> dict:
    if "worker_net" in a.set:      # fit would copy the forager into a worker net before the chime weights are set
        raise SystemExit("g1_gym wires the chime into the forager only: worker_net isn't supported (G1b's job)")
    ns = argparse.Namespace(**{**vars(a), "set": f"{a.set},sandbox_chime=true,sandbox_chime_delay={delay},"
                                                 f"sandbox_task_ticks={a.window}"})
    return o5b_calibrate.world(a.dims, ns, a.scale, a.wage_fraction, a.sandbox_wage)


def versions(pool: str, rules: dict, n_variants: int, trained: bool = False) -> list[tuple[int, int, Brain]]:
    """(entry, version, brain) for every entry of the pool: version 0 deaf, the rest with small
    random chime weights. The chime inputs are the work senses' last groups: the chime's two, plus the
    chime buffer's two when `sandbox_chime_memory` is on (G2b); `sandbox.input_groups` lists the
    task group first, so everything after it is what the chime fills.
    `trained` (a pool trained with the chime): version 0 deaf (its chime weights zeroed), version 1
    as trained."""
    probe = Simulation(Config(**{**rules, "initial_npcs": 1}))
    sl = probe.sense_layout()["work"]
    heard = sum(sandbox.input_groups(probe.cfg)[1:])   # the chime, plus the chime buffer if on (G2b): both
    chime = slice(sl.stop - heard, sl.stop)            # go dark in the deaf version
    assert chime.stop == probe.n_inputs
    out = []
    for k, entry in enumerate(load_brain_pool(ROOT / pool)):
        base = fit(entry["brain"], probe)
        if trained:
            if not base.w1[:, chime].any():
                print(f"warning: entry {k} has no chime weights (deaf and as trained are the same)", flush=True)
            deaf = base.w1.copy()
            deaf[:, chime] = 0.0
            out += [(k, 0, Brain(deaf, base.b1.copy(), base.w2.copy(), base.b2.copy(), base.memory, base.worker)),
                    (k, 1, base)]
            continue
        assert not base.w1[:, chime].any()
        for v in range(n_variants):
            w1 = base.w1.copy()
            if v:
                draw = keyed.Keys(GYM_SEED).stream(k, v, keyed.SCRIPT)
                w1[:, chime] = draw.normal(0.0, 1.0 / np.sqrt(base.n_in), (base.n_hidden, heard))
            out.append((k, v, Brain(w1, base.b1.copy(), base.w2.copy(), base.b2.copy(), base.memory, base.worker)))
    return out


def play(task: tuple) -> list[dict]:
    k, v, brain, rules, seeds, ticks, founders, cell = task
    rows = race_brains("g1", [{"brain": brain, "merit": float("nan")}], rules, seeds, ticks, founders,
                       watch=ChimeWatch)
    for r in rows:
        r.update(entry=k, version=v, **cell)
    return rows


def skill(rows: list[dict]) -> float:
    n = sum(r["worker_events"] for r in rows)
    return (sum(r["hits"] for r in rows) - sum(r["wrongs"] for r in rows)) / n if n else float("nan")


def report(saved: dict) -> None:
    rows, s = saved["rows"], saved["settings"]
    seeds = sorted({r["seed"] for r in rows})
    half_a, half_b = set(seeds[: len(seeds) // 2]), set(seeds[len(seeds) // 2:])
    print(f"G1a memory gym, pool {s['pool']}, {s['variants']} versions an entry (0 deaf), window {s['window']}, "
          f"scale x{s['scale']}, {len(seeds)} scenarios x {s['ticks']} ticks")
    print("skill = hits - wrongs per worker-event (0: ignores the chime; 1: always the named station)")
    print(f"{'delay':>5} {'arm':>6} {'events':>7} {'hit':>6} {'wrong':>6} {'deaf':>7} {'random':>7} "
          f"{'sd':>6} {'lift':>7} {'>2se':>5} {'bestA':>7} {'itsB':>7} {'heldB':>7}")
    for delay in sorted({r["delay"] for r in rows}):
        for arm in ("memory", "held"):
            sub = [r for r in rows if r["delay"] == delay and r["arm"] == arm]
            if not sub:
                continue
            by = {}
            for r in sub:
                by.setdefault((r["entry"], r["version"]), []).append(r)
            n = sum(r["worker_events"] for r in sub)
            deaf = [skill(rs) for (k, v), rs in by.items() if v == 0]
            rand = [skill(rs) for (k, v), rs in by.items() if v > 0]
            lift = [skill(rs) - skill(by[(k, 0)]) for (k, v), rs in by.items() if v > 0 and (k, 0) in by]
            ne = np.mean([sum(r["worker_events"] for r in rs) for rs in by.values()])
            se = 1.0 / np.sqrt(max(ne, 1))          # a crude bound: skill's sd per event is <= 1
            best = max((kv for kv in by if kv[1] > 0),
                       key=lambda kv: skill([r for r in by[kv] if r["seed"] in half_a]), default=None)
            bA = skill([r for r in by[best] if r["seed"] in half_a]) if best else float("nan")
            bB = skill([r for r in by[best] if r["seed"] in half_b]) if best else float("nan")
            held = [r for r in rows if r["delay"] == delay and r["arm"] == "held"
                    and (r["entry"], r["version"]) == best and r["seed"] in half_b]
            print(f"{delay:>5} {arm:>6} {n:>7} {sum(r['hits'] for r in sub) / max(n, 1):>6.3f} "
                  f"{sum(r['wrongs'] for r in sub) / max(n, 1):>6.3f} {np.nanmean(deaf):>+7.3f} "
                  f"{np.nanmean(rand):>+7.3f} {np.nanstd(rand):>6.3f} {np.nanmean(lift):>+7.3f} "
                  f"{sum(x > 2 * np.sqrt(2) * se for x in lift):>5} {bA:>+7.3f} {bB:>+7.3f} "
                  f"{(skill(held) if held and arm == 'memory' else float('nan')):>+7.3f}")
    print("deaf/random: mean skill of the deaf and the random-chime versions; sd: spread of the random ones; "
          "lift: a random version minus its own entry's deaf one (mean); >2se: random versions whose lift is "
          "above 2 sqrt(2) / sqrt(the mean events of a version) (a crude bound that ignores events sharing a world); bestA: the best random version on half A of "
          "the scenarios, itsB: the same version on half B, heldB: on half B with its memory held")


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--pool", default="snapshots/z3-best-2d")
    ap.add_argument("--variants", type=int, default=5, help="versions per entry, the first deaf")
    ap.add_argument("--delays", type=int, nargs="+", default=[1, 2, 4, 8])
    ap.add_argument("--trained", action="store_true",
                    help="a pool trained with the chime: version 0 deaf, version 1 as trained (--variants ignored)")
    ap.add_argument("--window", type=int, default=4, help="sandbox_task_ticks: ticks a task stays workable")
    ap.add_argument("--scale", type=float, default=0.3, help="hunger scale (O5b's easy end at wage x0.25)")
    ap.add_argument("--base-wage", type=float, default=4.0)
    ap.add_argument("--wage-fraction", type=float, default=0.25)
    ap.add_argument("--sandbox-wage", type=float, default=0.4)
    ap.add_argument("--food", type=float, default=0.0)
    ap.add_argument("--posts", type=int, default=2)
    ap.add_argument("--meal-breaks", type=int, default=5)
    ap.add_argument("--set", default=o5b_calibrate.z_calibrate.ZERO_FOOD_SET)
    ap.add_argument("--scenarios", type=int, default=8)
    ap.add_argument("--ticks", type=int, default=900, help="founders work from age 300 (adult_age): 2 days of shifts")
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--smoke", action="store_true", help="2 entries, 2 versions, delay 2, 2 scenarios, 450 ticks")
    ap.add_argument("--csv", default=None)
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--report-only", action="store_true")
    return ap


def main() -> None:
    ap = parser()
    a = ap.parse_args()
    if a.report_only:
        report(json.loads((ROOT / a.csv).read_text()))
        return
    if not (a.smoke or a.csv):
        ap.error("--csv is needed (except with --smoke)")
    if a.trained:
        a.variants = 2                            # deaf and as trained (versions); the report's header reads it
    if a.smoke:
        a.variants, a.delays, a.scenarios, a.ticks = 2, [2], 2, 450
    seeds = scenario_seeds(0, a.scenarios)
    rows = []
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        for delay in a.delays:
            rules = world(a, delay)
            vs = versions(a.pool, rules, a.variants, a.trained)
            if a.smoke:
                vs = [x for x in vs if x[0] < 2]
            cell = {"delay": delay, "arm": "memory"}
            mem = [r for part in ex.map(play, [(k, v, b, rules, seeds, a.ticks, a.founders, cell)
                                               for k, v, b in vs]) for r in part]
            rows += mem
            mem_slice = Simulation(Config(**{**rules, "initial_npcs": 1})).sense_layout()["memory"]
            held = []
            for k, v, b in vs:
                # clamp_memory reads rows by their entry's index in its brain list: one brain here, so entry 0
                own = [dict(r, entry=0) for r in mem if (r["entry"], r["version"]) == (k, v)]
                if not sum(r["mem_n"] for r in own):
                    raise SystemExit(f"entry {k} version {v}: no on-shift worker ticks to clamp memory at")
                held.append((k, v, clamp_memory([b], own, mem_slice)[0]))
            cell = {"delay": delay, "arm": "held"}
            rows += [r for part in ex.map(play, [(k, v, b, rules, seeds, a.ticks, a.founders, cell)
                                                 for k, v, b in held]) for r in part]
            print(f"delay {delay} done", flush=True)
    saved = {"settings": {k: v for k, v in vars(a).items() if k not in ("jobs", "report_only")}, "rows": rows}
    if a.csv:
        csv = ROOT / a.csv
        csv.parent.mkdir(parents=True, exist_ok=True)
        csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
