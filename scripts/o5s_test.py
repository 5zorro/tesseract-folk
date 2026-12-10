"""Relay item O5s step 3 (docs/plan-occupations.md slice O5 "O5s"): the test before training. Can a
worker do the three task kinds at all, and how far below that do untrained brains start?

The world is G2a's effort-0.5 world (`runs/relay-G2/best-effort05-2d.json` "settings": zero food, two posts,
wage 1.0, five meal breaks, `sandbox_wage` 0.4, `sandbox_effort` 0.5) at hunger x0.3, with all three kinds on:
per-NPC tasks (`sandbox_per_npc`, the countdown), the filler (`sandbox_filler`) and the count-up
(`sandbox_countup`), at their starting settings. Clonal 2D worlds (`o2_race.race_brains`), two arms:
- `script`, the best case: a hand-built controller (a probe in this script, not a rule: AGENT_CONVENTIONS
  rule 6, like `o5b_calibrate.py`'s sandboxer) steers every post holder on shift. It reads the same task
  records the senses read (`sandbox.task_of`, `sim.countup`, `sim.filler`) and, each tick: does the countdown
  if it can reach it in time and still reach an open count-up by its target; else waits on the count-up's
  station and presses on the target tick; else walks to the filler and presses when it is ready. The brain's
  poop choice is kept; the script eats for itself (eat_need, which eats the pack, when its lowest nutrient is
  under EAT_BELOW and the pack holds food); the script fills the reaction
  queue with its choice, or a kept one, so it runs now (zero delay: an edge over the brains, fine for a best
  case), then refills it with `stay` when it lets go (as o5b_calibrate).
- `brains`, the floor: the effort-0.5 pool (`snapshots/g2a-effort05-best-2d`) as it is; their filler and
  count-up senses seed at zero weight (`seed_brains`).

Measured per world (the plan's step 3 list), summed over workers:
- countdown: tasks done / opened (`sandbox_done` / `sandbox_opened`);
- count-up: done / opened (on target), and spoiled / opened;
- urgent first (card O5r's "pick the most urgent of two"): of the presses that did a task while both the
  countdown and the count-up were open (with different times left), the share that did the one with fewer
  ticks left. It scores the script's own best plan (the countdown first while the count-up can still be made)
  as wrong, so beside it: pairs both done, of the countdown / count-up pairs open at once, the share where
  both were done (the AI-LLM's addition; which one is the stick is 5zorro's call, Shelf);
- filler (card O5r's "fall back to the filler when nothing else is open"): of the idle shift ticks (a worker
  on shift with no countdown workable and no count-up open; they include ticks the engine walks the worker
  and ticks the script eats, so even a perfect worker stays below 1), the share spent on the filler station; and the
  paid filler presses (paid presses x `sandbox_filler_ticks` / idle ticks was tried first and dropped: tasks
  split idle stretches, so it went above 1 and was no share).
- on each count-up's target tick, what its owner did (`target_*`: walked by the engine, away, pressed, other).
A measure the script can't pass is a broken stick, fixed before any training (the plan).

Other worlds (relay item TL, docs/plan-occupations.md "O5s step 4"): --extra-set adds rules after WORLD_SET (a
later key wins), --dims and --wage change the world as the race loop's flags do, --arms runs one arm alone. The TL
world is WORLD_SET plus item LW's loiter rules (the --extra-set below); there the script's best case is lower (0.60 of
countdowns: 4-tick countdowns clash with the count-up). The header line still says "O5s step 3": it names the test.

    python scripts/o5s_test.py --smoke
    python scripts/o5s_test.py --jobs 14 --csv runs/relay-O5s/test-2d.json
    python scripts/o5s_test.py --report-only --csv runs/relay-O5s/test-2d.json
    python scripts/o5s_test.py --pool snapshots/lw-c6-best-2d --jobs 14 --csv runs/relay-TL/floor-2d.json \\
        --extra-set "sandbox_task_ticks=4,walk_to_shift=false,sandbox_margin=1,post_moves=true,post_far_pain=0.02,post_far_distance=8"
    python scripts/o5s_test.py --dims 4 --wage 4 --scale 1.0 --pool snapshots/z5-best-4d --extra-set "<as above>"
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import sandbox, work  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from sim.population import NPCView  # noqa: E402
from sim.simulation import Batch  # noqa: E402
from sim.world import wrapped_delta  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race import race_brains  # noqa: E402
from o2_race_loop import scenario_seeds  # noqa: E402
import z_calibrate  # noqa: E402

# G2a's effort-0.5 world (the pool's training world), plus the three kinds
WORLD_SET = ("wage_rule=pack,eat_pack_action=true,forced_share=0,initial_food_fraction=0,carry_body_ratio=1,"
             "post_pain=0.01,unemployment_dole=true,sandbox=true,sandbox_wage=0.4,sandbox_effort=0.5,"
             "sandbox_per_npc=true,sandbox_filler=true,sandbox_countup=true")
ARMS = ("script", "brains")
# The script eats for itself: `eat_need` when its lowest nutrient is under EAT_BELOW and its pack holds food.
# Every eat action but eat_pack eats from the ground, else from the pack (sim/reference.py `_eat`), so in a
# zero-food world eat_need and eat_most are how workers eat their pay: overriding them starved the script's
# workers, and keeping the brain's every eat choice left the script idle (these brains pick one most ticks)
# (2026-12-06, predictions.md "item O5s step 3"; gotchas.md). EAT_BELOW is the AI-LLM's choice.
EAT_BELOW = 0.7
STARVING = 0.3            # below this it eats even when a task is due (the AI-LLM's choice)
KEEP = ("poop",)          # the brain's own choice the script keeps
COUNTERS = ("sandbox_opened", "sandbox_done", "sandbox_countup_opened", "sandbox_countup_done",
            "sandbox_countup_spoiled", "sandbox_countup_expired", "sandbox_countup_unfinished", "sandbox_filler_done",
            "sandbox_refused")

_decide = Batch.decide_all
_act = sandbox.act
ARM = "brains"        # set per task in each worker process (a task runs start to end in one process)
HELD: set = set()     # slots the script steered last tick
MEASURE: dict = {}    # id(sim) -> counts this script adds (idle ticks, urgent-first presses)
PAIRS: dict = {}      # id(sim) -> {"open": {(id, countdown no., count-up no.)}, "cd_done", "cu_done": {(id, no.)}}


def steps(a, b, size: int) -> int:
    return int(np.abs(wrapped_delta(np.asarray(a), np.asarray(b), size)).sum())


def situation(sim, npc):
    """What a post holder faces this tick: on shift, the countdown (cell, last workable tick) if workable,
    the count-up (cell, target) if open."""
    cfg = sim.cfg
    if not sandbox.on_shift(sim, npc):
        return False, None, None
    post_cell = sim.posts[int(npc.post)][0]
    t = sandbox.task_of(sim, npc)
    cd = None
    if t is not None and sandbox.record_workable(sim, t):
        # its last workable tick: sandbox._advance expires it once tick >= OPENED + sandbox_task_ticks
        cd = (sandbox.station_cell(cfg, post_cell, t[sandbox.STATION]), t[sandbox.OPENED] + cfg.sandbox_task_ticks - 1)
    c = sim.countup.get(int(npc.id))
    cu = None
    if c is not None and c[sandbox.STATION] >= 0:
        cu = (sandbox.station_cell(cfg, post_cell, c[sandbox.STATION]), c[sandbox.TARGET])
    return True, cd, cu


def plan(sim, npc, cd, cu, idx: dict) -> int:
    """The script's choice (see the module docstring)."""
    size, tick = sim.cfg.size, sim.tick
    pos = tuple(int(v) for v in npc.pos)

    low = float(np.min(npc.nutrients))
    if low < EAT_BELOW and float(np.sum(npc.inventory)) > 1e-9:
        # a bite costs a tick: not when a task is due within its walking time, unless starving
        due = any(task is not None and task[1] - tick <= steps(pos, task[0], size) for task in (cd, cu))
        if low < STARVING or not due:
            return idx["eat_need"]

    def go(cell, press: bool) -> int:
        if pos != cell:
            return work.walk_action(idx, np.array(pos), np.array(cell), size)
        return idx["sandbox"] if press else idx["stay"]

    if cd is not None:
        d = steps(pos, cd[0], size)
        reach = tick + d <= cd[1]                         # walk d ticks, press on tick + d
        if reach and (cu is None or tick + d + 1 + steps(cd[0], cu[0], size) <= cu[1]):
            return go(cd[0], True)
    if cu is not None:
        return go(cu[0], tick == cu[1])
    return go(sandbox.station_cell(sim.cfg, sim.posts[int(npc.post)][0], sandbox.FILLER_STATION),
              sandbox.filler_ready(sim, npc))


def why(P, slot: int, npc, cu, choice, actions) -> str:
    """On a count-up's target tick, what its owner does (a diagnostic): walked by the engine (to its post or
    the outhouse: the engine overrides any choice), away from the station, pressing, or another choice there."""
    if P.walking[slot] or P.to_outhouse[slot]:
        return "walked"
    if tuple(int(v) for v in npc.pos) != cu[0]:
        return "away"
    return "pressed" if actions[int(choice)] == "sandbox" else "other_" + actions[int(choice)]


def decide(self, order: np.ndarray) -> np.ndarray:
    acts = _decide(self, order)
    idx = {a: i for i, a in enumerate(self.sims[0].actions)}
    keep = {idx[k] for k in KEEP if k in idx}
    P = self.pop
    held = set()
    for i, slot in enumerate(order.tolist()):
        if not P.alive[slot] or P.post[slot] < 0:
            continue
        sim = self.sims[int(P.world[slot])]
        npc = NPCView(P, slot)
        on, cd, cu = situation(sim, npc)
        m = MEASURE.get(id(sim))
        if on and m is not None and cd is None and cu is None:
            m["idle_ticks"] += 1
            filler = sandbox.station_cell(sim.cfg, sim.posts[int(npc.post)][0], sandbox.FILLER_STATION)
            m["idle_on_filler"] += int(tuple(int(v) for v in npc.pos) == filler)
        target_tick = on and m is not None and cu is not None and sim.tick == cu[1]
        if on and m is not None and cd is not None and cu is not None:      # a pair open at once
            PAIRS[id(sim)]["open"].add((int(npc.id), sandbox.task_of(sim, npc)[sandbox.COUNT],
                                        sim.countup[int(npc.id)][sandbox.COUNT]))
        if ARM != "script" or not on:
            if target_tick:
                m["target_" + why(P, slot, npc, cu, acts[i], self.sims[0].actions)] += 1
            if slot in HELD and P.queue.shape[1]:
                P.queue[slot] = self._stay                # let go, as o5b_calibrate.release
            continue
        if int(acts[i]) in keep:
            # A kept choice runs at once too: else the queue's stale script choice runs and the next
            # override wipes the eat_pack, and scripted workers starve on shift (measured 2026-12-06:
            # 7.8 collapses per 1,000 vs the brains' 1.0). Zero delay is an edge over the brains: a best case.
            held.add(slot)
            if P.queue.shape[1]:
                P.queue[slot] = acts[i]
            continue
        held.add(slot)
        acts[i] = plan(sim, npc, cd, cu, idx)
        if target_tick:
            m["target_" + why(P, slot, npc, cu, acts[i], self.sims[0].actions)] += 1
        if P.queue.shape[1]:
            P.queue[slot] = acts[i]                       # runs now, not 3 ticks late (o5b_calibrate)
    HELD.clear()
    HELD.update(held)
    return acts


def act(sim, npc) -> bool:
    """sandbox.act, counting which kind a press did while both the countdown and the count-up were open."""
    m = MEASURE.get(id(sim))
    on, cd, cu = situation(sim, npc) if m is not None and npc.post >= 0 else (False, None, None)
    counts = None
    if cd is not None or cu is not None:
        counts = (sandbox.task_of(sim, npc)[sandbox.COUNT], sim.countup[int(npc.id)][sandbox.COUNT]
                  if int(npc.id) in sim.countup else -1)
    did = _act(sim, npc)
    if did and counts is not None:                    # which record this press closed, for the pairs
        i = int(npc.id)
        if cu is not None and sim.countup[i][sandbox.STATION] < 0:
            PAIRS[id(sim)]["cu_done"].add((i, counts[1]))
        elif cd is not None and sandbox.task_of(sim, npc)[sandbox.STATION] < 0:
            PAIRS[id(sim)]["cd_done"].add((i, counts[0]))
    if did and cd is not None and cu is not None:
        cd_left, cu_left = cd[1] - sim.tick, cu[1] - sim.tick
        c = sim.countup.get(int(npc.id))
        t = sandbox.task_of(sim, npc)
        did_cu = c[sandbox.STATION] < 0
        did_cd = not did_cu and t[sandbox.STATION] < 0
        if (did_cu or did_cd) and cd_left != cu_left:
            m["both_open_done"] += 1
            m["urgent_first"] += int(did_cu == (cu_left < cd_left))
    return did


Batch.decide_all = decide
sandbox.act = act        # both engines call sandbox.act through the module


class Measure:
    """race_brains watcher: this script's counts for one world, read after the race."""

    def __init__(self, sim):
        self.sim = sim
        MEASURE[id(sim)] = defaultdict(int)
        PAIRS[id(sim)] = {"open": set(), "cd_done": set(), "cu_done": set()}

    def after_tick(self) -> None:
        pass

    def result(self) -> dict:
        s = self.sim.stats
        out = {k: sum(h.get(k, 0) for h in s.history) + s.window.get(k, 0) for k in COUNTERS}
        out.update(MEASURE.pop(id(self.sim)))
        p = PAIRS.pop(id(self.sim))
        out["pairs"] = len(p["open"])
        out["pairs_both_done"] = sum(1 for i, a, b in p["open"] if (i, a) in p["cd_done"] and (i, b) in p["cu_done"])
        return out


def world_set(extra: str) -> str:
    """WORLD_SET with --extra-set's rules after it (a later key wins: `parse_overrides` reads left to right)."""
    return f"{WORLD_SET},{extra}" if extra else WORLD_SET


def world(scale: float, dims: int = 2, wage: float = 1.0, extra: str = "") -> dict:
    ns = argparse.Namespace(food=0.0, posts=2, wage=wage, meal_breaks=5, set=world_set(extra))
    return z_calibrate.world(dims, ns, scale)


def play(task: tuple) -> list[dict]:
    global ARM
    pool, k, rules, seeds, ticks, founders, arm = task
    ARM = arm
    HELD.clear()
    entry = load_brain_pool(ROOT / pool)[k]
    rows = race_brains(Path(pool).name, [{"brain": entry["brain"], "merit": float("nan")}], rules, seeds,
                       ticks, founders, watch=Measure)
    for r in rows:
        r.update(entry=k, arm=arm)
    return rows


def summary(rows: list[dict]) -> dict:
    """Per arm: the measures over all its worlds (sums, then ratios), and the founders' collapses (mean)."""
    out = {}
    for arm in ARMS:
        rs = [r for r in rows if r["arm"] == arm]
        if not rs:
            continue
        tot = {k: sum(r.get(k, 0) for r in rs) for k in (*COUNTERS, "idle_ticks", "both_open_done", "urgent_first",
                                                           "pairs", "pairs_both_done", "idle_on_filler")}
        for r in rs:
            for k, v in r.items():
                if k.startswith("target_"):
                    tot[k] = tot.get(k, 0) + v

        def ratio(a, b):
            return a / b if b else float("nan")
        out[arm] = {
            "worlds": len(rs),
            "countdown_done_share": ratio(tot["sandbox_done"], tot["sandbox_opened"]),
            "countup_on_target_share": ratio(tot["sandbox_countup_done"], tot["sandbox_countup_opened"]),
            "countup_spoiled_share": ratio(tot["sandbox_countup_spoiled"], tot["sandbox_countup_opened"]),
            "urgent_first_share": ratio(tot["urgent_first"], tot["both_open_done"]),
            "both_open_done": tot["both_open_done"],
            "pairs_both_done_share": ratio(tot["pairs_both_done"], tot["pairs"]),
            "idle_on_filler_share": ratio(tot["idle_on_filler"], tot["idle_ticks"]),
            "filler_paid_per_world": tot["sandbox_filler_done"] / len(rs),
            "refused_per_world": tot["sandbox_refused"] / len(rs),
            "collapses_per_1000": float(np.mean([r["collapses"] for r in rs])),
            "totals": tot,
        }
    return out


def report(saved: dict) -> None:
    s = saved["summary"]
    st = saved["settings"]
    print(f"O5s step 3, {st.get('dims', 2)}D, hunger x{st['scale']}, wage {st.get('wage', 1.0)}, {st['pool']}"
          + (f", extra: {st['extra_set']}" if st.get("extra_set") else ""))
    names = ("countdown_done_share", "countup_on_target_share", "countup_spoiled_share", "urgent_first_share",
             "both_open_done", "pairs_both_done_share", "idle_on_filler_share",
             "filler_paid_per_world", "refused_per_world", "collapses_per_1000", "worlds")
    print(f"{'measure':28s}" + "".join(f"{a:>12s}" for a in s))
    for n in names:
        print(f"{n:28s}" + "".join(f"{s[a][n]:12.3f}" if isinstance(s[a][n], float) else f"{s[a][n]:12d}"
                                   for a in s))


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--pool", default="snapshots/g2a-effort05-best-2d")
    p.add_argument("--scale", type=float, default=0.3, help="hunger scale (x0.3: plan step 3)")
    p.add_argument("--scenarios", type=int, default=8)
    p.add_argument("--ticks", type=int, default=1200)
    p.add_argument("--founders", type=int, default=30)
    p.add_argument("--brains", type=int, default=0, help="first N brains of the pool (0: all)")
    p.add_argument("--dims", type=int, default=2)
    p.add_argument("--wage", type=float, default=1.0, help="the posts' wage (the loop's --wage)")
    p.add_argument("--extra-set", default="",
                   help="rules added after WORLD_SET, e.g. item LW's loiter rules (relay item TL)")
    p.add_argument("--arms", nargs="+", choices=ARMS, default=list(ARMS))
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--csv", default="", help="JSON file for the rows and the summary")
    p.add_argument("--smoke", action="store_true", help="2 brains, 2 scenarios, 300 ticks")
    p.add_argument("--report-only", action="store_true")
    return p


def main() -> None:
    a = parser().parse_args()
    if a.report_only:
        report(json.loads(Path(a.csv).read_text()))
        return
    if a.smoke:
        a.brains, a.scenarios, a.ticks = 2, 2, 300
    rules = world(a.scale, a.dims, a.wage, a.extra_set)
    n = len(load_brain_pool(ROOT / a.pool))
    ks = range(min(a.brains, n) if a.brains else n)
    seeds = scenario_seeds(0, a.scenarios)
    tasks = [(a.pool, k, rules, seeds, a.ticks, a.founders, arm) for arm in a.arms for k in ks]
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        rows = [r for rs in ex.map(play, tasks) for r in rs]
    saved = {"settings": {**vars(a), "world_set": world_set(a.extra_set)},
             "summary": summary(rows), "rows": rows}
    if a.csv:
        Path(a.csv).parent.mkdir(parents=True, exist_ok=True)
        Path(a.csv).write_text(json.dumps(saved, indent=1))
    report(saved)


if __name__ == "__main__":
    main()
