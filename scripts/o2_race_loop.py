"""O2 race-based selection loop (docs/plan-occupations.md, "O2: race-based
selection loop"; 5zorro, 2026-11-21: "we could simply measure and/train based
on only races"). Nurseries do the discovery, races do the keeping.

Each round, per arm:
1. **Nurseries:** --nurseries nurseries (seeds 300 + 10 x round + k, the same
   in every arm, so arms pair up), seeded from the arm's pool, run
   --train-ticks under the nursery rules and rung A's work rules (plus --set,
   e.g. the backpack world). Round 0 is shared by every arm and starts from
   the dimension's M2 pools (m3_ladder.NURSERIES, spread over the nurseries).
2. **Race:** every nursery's hall of fame on the round's --scenarios shared
   scenarios (clonal worlds, `o2_race.race_brains`; new scenarios each round,
   the same for every brain and arm within it).
3. **Select** the next pool (--pool brains), by arm:
   - **brains:** the best racers across all nurseries;
   - **halls:** the whole hall of the nursery whose entries race best on
     average (5zorro: whole halls keep a lineage that can breed together);
   - **control:** the nurseries' own judgment, no race: the best hall-of-fame
     merit (track record) across nurseries.
   The race score is **fed to mate** (5zorro's pick): an outcome, never
   attendance (AGENT_CONVENTIONS rule 6). Attendance, collapses and the
   `eat_pack` share are measured, never scored.
4. **Crossover check** (5zorro's similarity factor): --pairs children of two
   entries of one hall ("within") and of two halls ("across"), drawn from the
   round's 3 best-racing halls, raced like their parents. Reported: child
   minus parents' mean fed to mate, and the parents' weight distance.

Schedules (relay item Z, 5zorro's Shelf C1 answer, 2026-11-29: "a lot of mutation at the
beginning and less over time", "ladder up hunger from a level where basically everyone survives
to eventually only those who do their occupations survive"): --hunger scales the world's hunger
(`nutrient_decay` and `metabolism_rate` together, as `anneal.HUNGER`) and --mutations sets
`mutations_per_birth`, one value per round, the last holding for later rounds; nurseries and
races both use the round's values.

Relay item G2 (5zorro 2026-12-01): `--start random` starts round 0 from the world's own random
founders instead of a pool (a folder literally named "random" can't be a --start); --cue fades
`sandbox_chime_cue` round by round, like the schedules above; the report's jobs table gives the
sandbox tasks done per round and arm (measured, never scored; `JOBS_DONE` is G2a's bar).

Relay item WL (5zorro 2026-12-06: "start the rooms pattern gentle and make it more harsh as the brains
adapt"): --door W1 W2 ... is an adaptive ladder on the rooms doorway's width (`wall_door_width`,
structural, so set per round, never mid-run; --set must hold walls=rooms). Round 0 uses W1. After
each round the brains arm's kept pool takes the door check: raced on --scenarios fresh scenarios (`door_seeds`, not
the ones it was selected on, so the winner's curse doesn't flatter it) in the round's world and in
the comparison world (--door-base, rule overrides; default: no walls, the item's proposal); the
width narrows one step when its founders' collapses per 1,000 founder-ticks are at most DOOR_RATIO
times the comparison's (`door_passes`), and stays put otherwise. The loop stops when the last width
passes or after DOOR_STUCK rounds stuck at one width (`door_next`); the reason is saved and reported.
Every arm (brains, halls, control) trains at the width the brains arm's check sets. Against the
default comparison (no walls) no width can pass in Z's zero-food world, because the border alone costs
~95x there: such a run stops "stuck" after DOOR_STUCK rounds (docs/plan-sidescroller.md rung 1,
"Calibration before step 2"). The check adds two races of the kept pool per round (not timed).

Results go to --csv after every round; a rerun with the same settings picks up
after the last round saved. Nurseries are saved under --out and reused only
if trained exactly as asked (`mr1_ladder.reusable`).

    python scripts/o2_race_loop.py --dims 2 --food 0.0123 --wage 1.72 \\
        --set "wage_rule=pack,eat_pack_action=true,carry_capacity=2" \\
        --out snapshots/o2-loop-2d --csv runs/o2-loop-2d.json
    python scripts/o2_race_loop.py --report-only --csv runs/o2-loop-2d.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import Config, Simulation  # noqa: E402
from sim.brain import Brain  # noqa: E402
from sim.config import parse_overrides  # noqa: E402
from sim.nursery import load_brain_pool, seed_brains  # noqa: E402
from sim.snapshot import load_snapshot, save_snapshot  # noqa: E402
from m3_ladder import NURSERIES, ROOT  # noqa: E402
from mr1_ladder import META, nursery_rules, reusable  # noqa: E402
from o2_check import QUEUE, work_rules  # noqa: E402
from o2_race import SEED_BASE, race_brains, world_of  # noqa: E402
from sim.stats import CAUSES  # noqa: E402
from anneal import HUNGER  # noqa: E402

ARMS = ("brains", "halls", "control")
CROSS_FROM = 3                  # crossover parents come from the round's best-racing halls
SCORES = ("fed", "fed+collapses")   # what the race selects on: fed to mate (5zorro, the race loop),
                                    # or the mean rank of fed to mate and of fewest collapses (rung B)
JOBS = ("sandbox_opened", "sandbox_done", "sandbox_refused")   # O5's task counts kept per brain (G2a)
JOBS_DONE = 0.05    # G2a's "jobs done" in a round: the kept pool's race worlds do >= 5% of the tasks
                    # opened (the AI-LLM's bar, as G1a rounds' prediction; relay item G2a stops after
                    # 2 such rounds running)
RANDOM = "random"   # --start random: round 0's nurseries keep the world's own random founders (relay
                    # item G2a, 5zorro 2026-12-01: are warm brains stuck in old habits?); the nursery
                    # tops up from its hall of fame below min_population, as the first nurseries did
DOOR_RATIO = 1.25   # WL: narrow the door when the kept pool's founders' collapses on the current width are
                    # at most this times its own in the comparison world (the item's proposal, 2026-12-06)
DOOR_STUCK = 3      # WL: stop after this many rounds at one width without passing (then a Shelf card)
DOOR_SEED_OFFSET = 500   # the door check's scenarios: the round's block of seeds, past its race scenarios


# ================================================================ pure parts (tested)
def door_passes(walls: float, base: float, ratio: float = DOOR_RATIO) -> bool:
    """WL's step rule: the kept pool copes with the current width when its founders' collapses
    there are at most `ratio` times its own in the comparison world (0 vs 0 passes)."""
    return bool(np.isfinite(walls) and np.isfinite(base) and walls <= ratio * base)


def door_next(widths: list[int], checks: list[dict]) -> tuple[int, str | None]:
    """The door width for the next round, and why the ladder stops (None: go on), from the
    door checks so far (one per round, oldest first, each with "width" and "passed")."""
    if not checks:
        return widths[0], None
    last = checks[-1]
    w = last["width"]
    i = widths.index(w)
    if last["passed"]:
        if i == len(widths) - 1:
            return w, f"the last width ({w}) passed"
        return widths[i + 1], None
    stuck = 0
    for c in reversed(checks):
        if c["width"] != w or c["passed"]:
            break
        stuck += 1
    if stuck >= DOOR_STUCK:
        return w, f"stuck at width {w} for {stuck} rounds"
    return w, None


def door_widths(values: list[float] | None) -> list[int] | None:
    """--door's widths: whole numbers, 1 or more, narrowing (strictly decreasing)."""
    if not values:
        return None
    widths = [int(v) for v in values]
    if any(w != v or w < 1 for w, v in zip(widths, values)) or any(b >= a for a, b in zip(widths, widths[1:])):
        raise SystemExit(f"--door: widths must be whole numbers >= 1, narrowing, got {values}")
    return widths


def door_seeds(rnd: int, n: int) -> list[int]:
    """The door check's scenarios: new each round, never the round's race scenarios."""
    if n > DOOR_SEED_OFFSET:
        raise ValueError(f"door_seeds: {n} scenarios would overlap the race's (at most {DOOR_SEED_OFFSET})")
    return [s + DOOR_SEED_OFFSET for s in scenario_seeds(rnd, n)]



def nursery_seed(rnd: int, k: int) -> int:
    return 300 + 10 * rnd + k


def at_round(values: list | None, rnd: int):
    """A schedule's value for round `rnd` (the last value holds), or None without one."""
    return values[min(rnd, len(values) - 1)] if values else None


def round_overrides(rules: dict, rnd: int, s: dict) -> dict:
    """The round's schedule as rule overrides on top of `rules` (the nursery's): hunger
    scales both hunger keys of the world's own values; mutations sets mutations_per_birth."""
    out = {}
    h = at_round(s.get("hunger"), rnd)
    if h is not None:
        out.update({k: rules[k] * h for k in HUNGER})
    m = at_round(s.get("mutations"), rnd)
    if m is not None:
        out["mutations_per_birth"] = float(m)
    c = at_round(s.get("cue"), rnd)
    if c is not None:                        # G2b: the visible cue beside the chime, faded over rounds
        out["sandbox_chime_cue"] = float(c)
    if s.get("door") is not None:            # WL: the round's door width (set by door_next, not by round)
        out["wall_door_width"] = int(s["door"])
    return out


def scenario_seeds(rnd: int, n: int) -> list[int]:
    """The round's shared scenarios: the same for every brain and arm, new each round."""
    return [SEED_BASE + 1000 * (rnd + 1) + i for i in range(n)]


def brain_means(rows: list[dict]) -> list[dict]:
    """Race rows (one per brain and scenario) -> one dict per brain: means over scenarios."""
    cells: dict = {}
    for r in rows:
        cells.setdefault((r["nursery"], r["entry"]), []).append(r)
    out = []
    for (nursery, entry), rs in sorted(cells.items()):
        mean = {k: float(np.nanmean([x[k] for x in rs])) for k in ("optional", "fed", "collapses")}
        eats = sum(x.get("eats", 0) for x in rs)
        poops = sum(x.get("poops", 0) for x in rs)
        # world collapses by cause (o2_race rows; absent in files from before 2026-11-28 -> nan)
        by_cause = {c: sum(x.get(f"collapse_{c}", 0) for x in rs) for c in CAUSES}
        world_coll = sum(by_cause.values()) if any(f"collapse_{c}" in rs[0] for c in CAUSES) else 0
        out.append({"nursery": nursery, "entry": entry, "merit": float(rs[0]["merit"]), **mean,
                    "eat_pack": sum(x.get("eats_pack", 0) for x in rs) / eats if eats else float("nan"),
                    # share of poop actions that went into a compost hole (measured, never scored)
                    "buried": sum(x.get("hole_poops", 0) for x in rs) / poops if poops else float("nan"),
                    # NPC-ticks in the worker net's hours per race world (O3; nan in files from before it)
                    "worker_ticks": float(np.mean([x["worker_ticks"] for x in rs])) if "worker_ticks" in rs[0]
                    else float("nan"),
                    # sandbox tasks per race world (O5, relay item G2a; measured, never scored; nan in
                    # files from before G2a, 0 with sandbox off)
                    **{k: float(np.mean([x[k] for x in rs])) if k in rs[0] else float("nan") for k in JOBS},
                    # share of the world's collapses caused by potty pain / by stink (measured, never scored)
                    **{f"{c}_share": by_cause[c] / world_coll if world_coll else float("nan")
                       for c in ("potty", "stink")}})
    return out


def ranks(values: np.ndarray, higher_better: bool) -> np.ndarray:
    """0 (worst) to 1 (best); missing values rank worst; ties take the mean rank."""
    v = np.where(np.isfinite(values), values if higher_better else -values, -np.inf)
    order = np.argsort(v, kind="stable")
    r = np.empty(len(v))
    r[order] = np.arange(len(v), dtype=float)
    for x in np.unique(v):                                   # ties: the mean of their ranks
        same = v == x
        r[same] = r[same].mean()
    return r / (len(v) - 1) if len(v) > 1 else np.ones(len(v))


def race_scores(brains: list[dict], how: str = "fed") -> list[float]:
    """Each brain's race score among `brains` (one arm's round): fed to mate,
    or the mean of its fed-to-mate rank and its fewest-collapses rank. Never
    attendance (rule 6)."""
    fed = np.array([b["fed"] for b in brains], float)
    if how == "fed":
        return [v if np.isfinite(v) else -np.inf for v in fed]
    if how == "fed+collapses":
        coll = np.array([b["collapses"] for b in brains], float)
        return list((ranks(fed, True) + ranks(coll, False)) / 2)
    raise ValueError(f"unknown score {how!r}")


def hall_scores(brains: list[dict], how: str = "fed") -> dict:
    """Mean race score of each nursery's hall."""
    halls: dict = {}
    for b, v in zip(brains, race_scores(brains, how)):
        halls.setdefault(b["nursery"], []).append(v)
    return {n: float(np.mean(v)) for n, v in halls.items()}


def select(arm: str, brains: list[dict], size: int, how: str = "fed") -> list[tuple[str, int, float]]:
    """The next pool as (nursery, entry, fitness), best first. Reads only the
    race score (brains, halls) or the hall's own merit (control)."""
    scores = {(b["nursery"], b["entry"]): v for b, v in zip(brains, race_scores(brains, how))}

    def score(b):
        return scores[(b["nursery"], b["entry"])]
    if arm == "brains":
        ranked = sorted(brains, key=lambda b: (-score(b), b["nursery"], b["entry"]))
        return [(b["nursery"], b["entry"], score(b)) for b in ranked[:size]]
    if arm == "halls":
        halls = hall_scores(brains, how)
        best = sorted(halls, key=lambda n: (-(halls[n] if np.isfinite(halls[n]) else -np.inf), n))[0]
        mine = sorted((b for b in brains if b["nursery"] == best), key=lambda b: (-score(b), b["entry"]))
        return [(b["nursery"], b["entry"], score(b)) for b in mine[:size]]
    if arm == "control":
        def merit(b):                     # lower is better (collapses above the population's)
            return b["merit"] if np.isfinite(b["merit"]) else np.inf
        ranked = sorted(brains, key=lambda b: (merit(b), b["nursery"], b["entry"]))
        return [(b["nursery"], b["entry"], -merit(b)) for b in ranked[:size]]
    raise ValueError(f"unknown arm {arm!r}")


def cross_pairs(brains: list[dict], n: int, rng: np.random.Generator,
                how: str = "fed") -> list[tuple[str, tuple, tuple]]:
    """n "within" pairs (two entries of one hall) and n "across" pairs (two
    halls), drawn from the CROSS_FROM best-racing halls."""
    halls = hall_scores(brains, how)
    tops = sorted(halls, key=lambda h: (-(halls[h] if np.isfinite(halls[h]) else -np.inf), h))[:CROSS_FROM]
    entries = {h: sorted(b["entry"] for b in brains if b["nursery"] == h) for h in tops}
    out = []
    for i in range(n):
        h = tops[i % len(tops)]
        if len(entries[h]) >= 2:
            a, b = rng.choice(entries[h], 2, replace=False)
            out.append(("within", (h, int(a)), (h, int(b))))
    if len(tops) >= 2:
        for _ in range(n):
            ha, hb = rng.choice(len(tops), 2, replace=False)
            ha, hb = tops[int(ha)], tops[int(hb)]
            out.append(("across", (ha, int(rng.choice(entries[ha]))), (hb, int(rng.choice(entries[hb])))))
    return out


def distance(a: Brain, b: Brain) -> float:
    """Weight distance relative to the parents' size: |a - b| / mean(|a|, |b|)."""
    x = np.concatenate([v.ravel() for v in a._arrays()])
    y = np.concatenate([v.ravel() for v in b._arrays()])
    scale = (np.linalg.norm(x) + np.linalg.norm(y)) / 2
    return float(np.linalg.norm(x - y) / scale) if scale else 0.0


def pool_tag(selected: list) -> str:
    """A short fingerprint of a pool, so a nursery is reused only from the same pool."""
    return hashlib.sha256(json.dumps([[n, e] for n, e, _ in selected]).encode()).hexdigest()[:10]


# ================================================================ workers
def train(task: tuple) -> str:
    dims, path, label, nseed, pool, s = task
    path = Path(path)
    extra = {**work_rules(dims, "naive", s["food"], s["posts"], s["wage"], True, s["meal_breaks"]), **s["extra"]}
    rules = nursery_rules(dims, QUEUE, nseed, extra)
    rules.update(round_overrides(rules, s.get("round", 0), s))
    if reusable(path, rules, label, s["train_ticks"]):
        return f"kept {path.name}"
    sim = Simulation(Config(**rules), log_every=1000)
    if pool != RANDOM:
        seed_brains(sim, load_brain_pool(ROOT / pool) if isinstance(pool, str) else pool)
    sim.run(s["train_ticks"])
    save_snapshot(sim, path)
    (path / META).write_text(json.dumps({"source": label, "nseed": nseed, "ticks": s["train_ticks"]}))
    return f"trained {path.name}"


def race(task: tuple) -> list[dict]:
    label, path, world, seeds, ticks, founders = task
    entries = [{"brain": e["brain"], "merit": merit_of(e)} for e in load_snapshot(Path(path), log_every=10**9).hall_of_fame]
    return race_brains(label, entries, world, seeds, ticks, founders)


def race_children(task: tuple) -> list[dict]:
    label, children, world, seeds, ticks, founders = task
    return race_brains(label, [{"brain": c, "merit": float("nan")} for c in children], world, seeds, ticks, founders)


def merit_of(e: dict) -> float:
    """As o2_race.hall: the entry's mean excess collapses (lower is better)."""
    lives = e.get("lives", 0) or 0
    return float(e["excess_sum"] / lives) if lives and "excess_sum" in e else float(e.get("rate", float("nan")))


# ================================================================ driver
def nursery_path(out: Path, arm: str, rnd: int, k: int) -> Path:
    return out / ("shared" if rnd == 0 else arm) / f"r{rnd}-n{k}"


def build_pool(selected: list, paths: dict) -> list[dict]:
    """The selected hall entries as a seed_brains pool, best first."""
    halls: dict = {}
    pool = []
    for nursery, entry, fitness in selected:
        if nursery not in halls:
            halls[nursery] = load_snapshot(Path(paths[nursery]), log_every=10**9).hall_of_fame
        pool.append({**halls[nursery][entry], "fitness": float(fitness)})
    return pool


def run_round(rnd: int, a, s: dict, pools: dict, ex: ProcessPoolExecutor) -> dict:
    dims, out = a.dims, ROOT / a.out
    arms = ["shared"] if rnd == 0 else list(ARMS)
    sources = [a.start] if a.start else NURSERIES[dims]
    trains, paths = [], {}
    for arm in arms:
        for k in range(a.nurseries):
            path = nursery_path(out, arm, rnd, k)
            if rnd == 0:
                pool, label = sources[k % len(sources)], sources[k % len(sources)]
            else:
                pool, label = pools[arm]["pool"], f"{arm} r{rnd} pool {pools[arm]['tag']}"
            trains.append((dims, str(path), label, nursery_seed(rnd, k), pool, {**s, "round": rnd}))
            paths[(arm, k)] = path
    t0 = time.time()
    for msg in ex.map(train, trains):
        print("  ", msg, flush=True)
    world = world_of(paths[(arms[0], 0)])
    seeds = scenario_seeds(rnd, a.scenarios)
    labels = {f"{arm} r{rnd} n{k}": str(p) for (arm, k), p in paths.items()}
    tasks = [(label, path, world, seeds, a.race_ticks, a.founders) for label, path in labels.items()]
    rows = [r for part in ex.map(race, tasks) for r in part]
    brains = brain_means(rows)
    record = {"round": rnd, "paths": labels, "brains": brains, "arms": {},
              "schedule": {**{k: at_round(s.get(k), rnd) for k in ("hunger", "mutations", "cue")},
                           **({"door": s["door"]} if s.get("door") is not None else {})}}
    for arm in arms:
        mine = [b for b in brains if b["nursery"].startswith(f"{arm} ")]
        rng = np.random.default_rng([dims, rnd, (ARMS + ("shared",)).index(arm)])
        pairs = cross_pairs(mine, a.pairs, rng, a.score)
        cache: dict = {}

        def entry(key):
            if key[0] not in cache:
                cache[key[0]] = load_snapshot(Path(labels[key[0]]), log_every=10**9).hall_of_fame
            return cache[key[0]][key[1]]["brain"]
        frozen = bool(world.get("freeze_forager"))   # cross as this world's births do (O3: workers only)
        children = [Brain.crossover(entry(p), entry(q), rng, frozen=frozen) for _, p, q in pairs]
        crows = []
        score = {(b["nursery"], b["entry"]): b for b in mine}
        if children:
            chunks = [list(range(i, min(i + 4, len(children)))) for i in range(0, len(children), 4)]
            parts = ex.map(race_children, [(f"cross {arm} r{rnd} {i}", [children[j] for j in c], world, seeds,
                                            a.race_ticks, a.founders) for i, c in enumerate(chunks)])
            for c, part in zip(chunks, parts):
                for kid in brain_means(part):
                    j = c[kid["entry"]]
                    kind, p, q = pairs[j]
                    crows.append({"kind": kind, "distance": distance(entry(p), entry(q)),
                                  "child": {k: kid[k] for k in ("fed", "optional", "collapses")},
                                  "parents": {k: (score[p][k] + score[q][k]) / 2 for k in ("fed", "optional", "collapses")}})
        record["arms"][arm] = {"cross": crows}
    record["minutes"] = (time.time() - t0) / 60
    return record


def door_check(record: dict, a, pool: list[dict], ex: ProcessPoolExecutor) -> dict:
    """WL: the brains arm's kept pool raced on fresh scenarios in the round's world (its door
    width) and in the comparison world (--door-base); founders' collapses per 1,000 founder-ticks,
    the mean over the pool's brains."""
    world = world_of(Path(next(iter(record["paths"].values()))))
    base = {**world, **parse_overrides(a.door_base)}
    seeds = door_seeds(record["round"], a.scenarios)
    out = {"width": int(world["wall_door_width"])}
    worlds = (("walls", world), ("base", base))
    tasks = [(f"door {name} r{record['round']} {i}", [e["brain"]], w, seeds, a.race_ticks, a.founders)
             for name, w in worlds for i, e in enumerate(pool)]
    parts = list(ex.map(race_children, tasks))              # both worlds in one map: no idle tail between
    for j, (name, _) in enumerate(worlds):
        mine = parts[j * len(pool):(j + 1) * len(pool)]
        out[name] = float(np.mean([b["collapses"] for part in mine for b in brain_means(part)]))
    out["passed"] = door_passes(out["walls"], out["base"])
    return out


def next_pools(record: dict, a) -> dict:
    """Each arm's pool for the next round, from this round's race."""
    pools = {}
    for arm in ARMS:
        source = "shared" if record["round"] == 0 else arm
        mine = [b for b in record["brains"] if b["nursery"].startswith(f"{source} ")]
        selected = select(arm, mine, a.pool, getattr(a, "score", "fed"))
        pools[arm] = {"selected": selected, "tag": pool_tag(selected),
                      "pool": build_pool(selected, record["paths"])}
    return pools


# ================================================================ report
def summary(brains: list[dict]) -> dict:
    keys = ("optional", "fed", "collapses", "eat_pack", "buried", "potty_share", "stink_share", "worker_ticks") + JOBS
    out = {}
    for k in keys:
        v = np.array([b.get(k, float("nan")) for b in brains], float)
        out[k] = float(np.nanmean(v)) if np.isfinite(v).any() else float("nan")   # no warning on old files
    return out


def report(saved: dict) -> None:
    print(f"settings: {saved['settings']}")
    ticks = saved["settings"].get("race_ticks", 1200)
    print(f"{'round':>5} {'arm':8s} {'halls: opt':>10s} {'fed':>6s} {'coll':>6s} {'eat_pack':>8s} {'buried':>7s} "
          f"{'potty%':>6s} {'stink%':>6s} {'wrk/tick':>8s} "
          f"{'best hall opt':>13s} | {'kept: opt':>9s} {'fed':>6s} | cross (child - parents fed, distance, n)")
    for rec in saved["rounds"]:
        arms = ["shared"] if rec["round"] == 0 else list(ARMS)
        sched = rec.get("schedule") or {}
        if any(v is not None for v in sched.values()):
            cue = f", cue {sched['cue']}" if sched.get("cue") is not None else ""
            door = f", door {sched['door']}" if sched.get("door") is not None else ""
            print(f"{rec['round']:>5} schedule: hunger x{sched.get('hunger')}, mutations_per_birth {sched.get('mutations')}"
                  f"{cue}{door}")
        for arm in arms:
            mine = [b for b in rec["brains"] if b["nursery"].startswith(f"{arm} ")]
            s = summary(mine)
            halls: dict = {}
            for b in mine:
                halls.setdefault(b["nursery"], []).append(b["optional"])
            best = max(float(np.nanmean(v)) for v in halls.values()) if halls else float("nan")
            kept = rec.get("kept", {}).get(arm)
            if kept is None and arm == "shared":
                kept_txt = "      (per arm below)"
            else:
                keys = {(n, e) for n, e, _ in kept or []}
                k = summary([b for b in mine if (b["nursery"], b["entry"]) in keys])
                kept_txt = f"{k['optional']:9.3f} {k['fed']:6.3f}"
            cross = []
            for kind in ("within", "across"):
                rows = [c for c in rec["arms"][arm]["cross"] if c["kind"] == kind]
                if rows:
                    d = np.mean([c["child"]["fed"] - c["parents"]["fed"] for c in rows])
                    cross.append(f"{kind} {d:+.3f} {np.mean([c['distance'] for c in rows]):.2f} {len(rows)}")
            print(f"{rec['round']:>5} {arm:8s} {s['optional']:10.3f} {s['fed']:6.3f} {s['collapses']:6.3f} "
                  f"{s['eat_pack']:8.4f} {s['buried']:7.5f} {100 * s['potty_share']:6.1f} {100 * s['stink_share']:6.1f} "
                  f"{s['worker_ticks'] / ticks:8.2f} "
                  f"{best:13.3f} | {kept_txt} | {'; '.join(cross)}")
        if rec["round"] == 0:
            for arm in ARMS:
                keys = {(n, e) for n, e, _ in rec["kept"][arm]}
                k = summary([b for b in rec["brains"] if (b["nursery"], b["entry"]) in keys])
                print(f"{'':>5} {'  -> ' + arm:8s} kept from round 0: opt {k['optional']:.3f} fed {k['fed']:.3f}")
    print("(halls: every nursery's hall-of-fame entries raced; kept: the ones selected for the next round;"
          " the score is fed to mate, attendance is only measured; potty% / stink%: share of the race worlds'"
          " collapses by cause, every NPC, nan in files from before 2026-11-28; wrk/tick: NPCs in the worker"
          " net's hours per race-world tick, O3, nan before it)")
    jobs(saved)
    doors(saved)
    attending_pays(saved)
    cross_by_distance([c for rec in saved["rounds"] for arm in rec["arms"].values() for c in arm["cross"]])


def jobs_share(brains: list[dict]) -> float:
    """Tasks done / tasks opened over `brains`' race worlds (nan without tasks or counts)."""
    s = summary(brains)
    return s["sandbox_done"] / s["sandbox_opened"] if s["sandbox_opened"] > 0 else float("nan")


def jobs(saved: dict) -> None:
    """Sandbox tasks per race world, per round and arm (G2a; measured, never scored), for every
    raced brain and for the pool the arm kept. Printed only for runs with sandbox counts."""
    rounds = saved["rounds"]
    if not any(np.isfinite(summary(r["brains"])["sandbox_opened"]) for r in rounds):
        return
    print(f"\nsandbox tasks per race world (measured, never scored): opened, done, refused presses; "
          f"done/opened for every raced brain and for the kept pool; '*' = kept pool >= {JOBS_DONE:.0%}; "
          f"round 0: one shared race, so its rows repeat it, and 'shared' keeps no pool (nan)")
    for rec in rounds:
        for arm in (["shared"] if rec["round"] == 0 else []) + list(ARMS):
            source = "shared" if rec["round"] == 0 else arm
            mine = [b for b in rec["brains"] if b["nursery"].startswith(f"{source} ")]
            keys = {(n, e) for n, e, _ in rec.get("kept", {}).get(arm, [])} if arm != "shared" else set()
            kept = [b for b in mine if (b["nursery"], b["entry"]) in keys]
            s = summary(mine)
            k = jobs_share(kept) if kept else float("nan")
            mark = "*" if k >= JOBS_DONE else " "
            print(f"  round {rec['round']} {arm:8s} opened {s['sandbox_opened']:6.1f} done {s['sandbox_done']:6.2f} "
                  f"refused {s['sandbox_refused']:7.2f} done/opened {jobs_share(mine):6.3f} | kept {k:6.3f} {mark}")


def doors(saved: dict) -> None:
    """WL's door checks, per round (printed only for runs with --door)."""
    checks = [(rec["round"], rec["door"]) for rec in saved["rounds"] if "door" in rec]
    if not checks:
        return
    print(f"\ndoor checks (the brains arm's kept pool on fresh scenarios; founders' collapses per 1,000 founder-ticks; "
          f"passes when walls <= {DOOR_RATIO} x base; comparison world: {saved['settings'].get('door_base')!r})")
    for rnd, c in checks:
        ratio = f"{c['walls'] / c['base']:6.2f}" if c["base"] > 0 else "   n/a"     # 0 vs 0 passes (door_passes)
        print(f"  round {rnd}: width {c['width']:2d}  walls {c['walls']:.3f}  base {c['base']:.3f}  ratio {ratio}  "
              f"{'passed' if c['passed'] else 'stays'}")
    if saved.get("door_stop"):
        print(f"  stopped: {saved['door_stop']}")


def attending_pays(saved: dict) -> None:
    """Does attending go with what the race scores? Spearman over each round's
    raced brains (means over shared scenarios, so luck is removed) of
    attendance with fed to mate and with collapses, per arm."""
    from o2_floor import spearman
    print("\ndoes attending pay? Spearman over raced brains (luck removed): attendance vs fed / vs collapses")
    for rec in saved["rounds"]:
        arms = ["shared"] if rec["round"] == 0 else list(ARMS)
        cells = []
        for arm in arms:
            mine = [b for b in rec["brains"] if b["nursery"].startswith(f"{arm} ")]
            opt = np.array([b["optional"] for b in mine], float)
            cells.append(f"{arm} {spearman(opt, np.array([b['fed'] for b in mine], float)):+.2f} / "
                         f"{spearman(opt, np.array([b['collapses'] for b in mine], float)):+.2f}")
        print(f"  round {rec['round']}: " + "; ".join(cells))


DISTANCE_BINS = (0.0, 0.4, 0.6, 0.8, 1.0, np.inf)


def cross_by_distance(rows: list[dict]) -> None:
    """5zorro's similarity factor: a crossover child's fed to mate and collapses
    minus its parents' mean, by the parents' weight distance (every arm and round)."""
    if not rows:
        return
    from o2_floor import spearman
    dist = np.array([c["distance"] for c in rows])
    fed = np.array([c["child"]["fed"] - c["parents"]["fed"] for c in rows])
    coll = np.array([c["child"]["collapses"] - c["parents"]["collapses"] for c in rows])
    print(f"\ncrossover children vs parents, by the parents' weight distance ({len(rows)} pairs; "
          f"Spearman with distance: fed {spearman(dist, fed):+.2f}, collapses {spearman(dist, coll):+.2f})")
    for lo, hi in zip(DISTANCE_BINS, DISTANCE_BINS[1:]):
        m = (dist >= lo) & (dist < hi)
        if m.any():
            print(f"  distance {lo:.1f}-{hi:.1f}: {int(m.sum()):3d} pairs, fed {fed[m].mean():+.3f} "
                  f"(worst {fed[m].min():+.3f}, {np.mean(fed[m] < -0.1):.0%} lose > 0.1), collapses {coll[m].mean():+.3f}")
    for kind in ("within", "across"):
        m = np.array([c["kind"] == kind for c in rows])
        print(f"  {kind:6s}: distance {dist[m].mean():.2f}, fed {fed[m].mean():+.3f}, collapses {coll[m].mean():+.3f}")


def export(saved: dict, arm: str, folder: Path, csv: Path) -> None:
    """The last round's pool kept by `arm`, as a folder `load_brain_pool`
    reads (hall of fame only, best first), for the next rung's start."""
    from sim.nursery import entry_to_dict
    if arm not in ARMS:
        raise SystemExit(f"--export: arm must be one of {ARMS}")
    last = saved["rounds"][-1]
    pool = build_pool(last["kept"][arm], last["paths"])
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "state.json").write_text(json.dumps({"hall_of_fame": [entry_to_dict(e) for e in pool], "npcs": []}))
    (folder / META).write_text(json.dumps({"source": str(csv.relative_to(ROOT)), "arm": arm,
                                           "round": last["round"], "kept": last["kept"][arm]}, default=float))
    print(f"wrote {len(pool)} brains ({arm}, round {last['round']}) to {folder}")


# ================================================================ main
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, required=False, default=2)
    ap.add_argument("--food", type=float, default=0.0123)
    ap.add_argument("--wage", type=float, default=1.72)
    ap.add_argument("--posts", type=int, default=2)
    ap.add_argument("--meal-breaks", type=int, default=5)
    ap.add_argument("--set", default="", help="extra rules, e.g. the backpack world")
    ap.add_argument("--nurseries", type=int, default=6)
    ap.add_argument("--train-ticks", type=int, default=20_000)
    ap.add_argument("--scenarios", type=int, default=8)
    ap.add_argument("--race-ticks", type=int, default=1200)
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--pool", type=int, default=20)
    ap.add_argument("--pairs", type=int, default=8)
    ap.add_argument("--rounds", type=int, default=4, help="nursery rounds (round 0 from the M2 pools)")
    ap.add_argument("--score", choices=SCORES, default="fed")
    ap.add_argument("--start", default="", help="round 0's pool (a folder load_brain_pool reads), "
                    f"instead of the M2 pools, e.g. a pool written by --export; '{RANDOM}': the world's "
                    "own random founders")
    ap.add_argument("--export", nargs=2, metavar=("ARM", "DIR"),
                    help="with --report-only: write the last round's pool kept by ARM to DIR")
    ap.add_argument("--hunger", type=float, nargs="+", default=None,
                    help="per-round scale on the world's hunger (nutrient_decay and metabolism_rate); last holds")
    ap.add_argument("--mutations", type=float, nargs="+", default=None,
                    help="per-round mutations_per_birth; last holds")
    ap.add_argument("--cue", type=float, nargs="+", default=None,
                    help="per-round sandbox_chime_cue (relay item G2b: the task senses' strength beside the chime); "
                         "last holds")
    ap.add_argument("--door", type=float, nargs="+", default=None,
                    help="relay item WL: the rooms doorway's widths, narrowing, one step each time the kept pool "
                         "passes the door check (needs walls=rooms in --set)")
    ap.add_argument("--door-base", default="walls=", metavar="K=V,...",
                    help="with --door: the door check's comparison world, as rule overrides on the round's world "
                         "(default: no walls, which no width passes in Z's zero-food world: plan-sidescroller rung 1)")
    ap.add_argument("--out", default="snapshots/o2-loop")
    ap.add_argument("--csv", default="runs/o2-loop.json")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        saved = json.loads(csv.read_text())
        if a.export:
            export(saved, a.export[0], ROOT / a.export[1], csv)
        else:
            report(saved)
        return
    settings = {k: v for k, v in vars(a).items() if k not in ("jobs", "report_only", "rounds", "csv", "export")}
    if a.score == "fed":                  # runs from before --score/--start keep matching their files
        settings.pop("score")
    if not a.start:
        settings.pop("start")
    for k in ("hunger", "mutations", "cue", "door"):   # runs from before the schedules keep matching their files
        if getattr(a, k) is None:
            settings.pop(k)
    widths = door_widths(a.door)
    if widths is None:
        settings.pop("door_base")
    elif parse_overrides(a.set).get("walls") != "rooms":
        raise SystemExit("--door needs walls=rooms in --set")
    else:
        parse_overrides(a.door_base)               # fail now, not after round 0, on a bad --door-base
    s = {"food": a.food, "posts": a.posts, "wage": a.wage, "meal_breaks": a.meal_breaks,
         "extra": parse_overrides(a.set), "train_ticks": a.train_ticks, "hunger": a.hunger, "mutations": a.mutations, "cue": a.cue}
    saved = {"settings": settings, "rounds": []}
    if csv.exists():
        old = json.loads(csv.read_text())
        if old["settings"] != settings:
            raise SystemExit(f"{csv} was made with other settings; use another --csv")
        saved = old
    pools: dict = {}
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        for rnd in range(a.rounds):
            if widths:                                 # WL: this round's width from the checks so far
                s["door"], stop = door_next(widths, [r["door"] for r in saved["rounds"][:rnd]])
                if stop:
                    saved["door_stop"] = stop
                    csv.write_text(json.dumps(saved, default=float))
                    print(f"door ladder stopped before round {rnd}: {stop}", flush=True)
                    break
            if rnd < len(saved["rounds"]):
                record = saved["rounds"][rnd]
                print(f"round {rnd}: saved", flush=True)
            else:
                print(f"round {rnd}: training and racing" + (f" (door {s['door']})" if widths else ""), flush=True)
                record = run_round(rnd, a, s, pools, ex)
            pools = next_pools(record, a)
            record["kept"] = {arm: pools[arm]["selected"] for arm in ARMS}
            if widths and "door" not in record:
                record["door"] = door_check(record, a, pools["brains"]["pool"], ex)
                print(f"round {rnd} door check: {record['door']}", flush=True)
                if rnd == a.rounds - 1:                # the last round: record a finished ladder too
                    stop = door_next(widths, [r["door"] for r in saved["rounds"]] + [record["door"]])[1]
                    if stop:
                        saved["door_stop"] = stop
            if rnd >= len(saved["rounds"]):
                saved["rounds"].append(record)
                csv.parent.mkdir(parents=True, exist_ok=True)
                csv.write_text(json.dumps(saved, default=float))
                print(f"round {rnd} done in {record['minutes']:.1f} min", flush=True)
    report(saved)


if __name__ == "__main__":
    main()
