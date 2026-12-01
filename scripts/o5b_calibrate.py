"""Relay item O5, step O5b (docs/plan-occupations.md slice O5): calibrate the sandbox wage gap
and the hunger ladder's ends in the zero-food world, before the rounds (O5c).

5zorro's pressure (2026-11-29): "sandboxing on post pays a better wage than only standing at the
post. Then hunger rises round by round until only those who sandbox survive" (item Z's pattern).
So the plain wage is cut to a fraction f of the zero-food loop's (`--base-wage`, 4.0), and each task
done pays `sandbox_wage` on top (paired with f: --wage-fractions and --sandbox-wages, one each).

The world is `z_calibrate.py`'s (the zero-food race loop's rules, `o2_race_loop.round_overrides`
for hunger) with `sandbox=true`. Each brain of --pools is raced (`o2_race.race_brains`, shared
scenarios) in two kinds of world:
- `brain`: clonal, as it is. Brains from a world without sandbox gain the `sandbox` output at the
  low new-output bias and its senses at zero weight (`seed_brains`), so they almost never sandbox:
  the "attends but doesn't sandbox" reference;
- `mixed`: the same brain, but every SHARE-th founder (by id) also runs a hand-built sandboxer (a
  probe, not a rule: a controller in a script, AGENT_CONVENTIONS rule 6, like `probe_digger.py`):
  while its post has an open task it walks to the task's station (`work.walk_action`) and works it
  (`sandbox`) there, at once (it fills the reaction queue with its choice); the brain's own
  eat_pack and poop choices are kept, and off-task every choice stays the brain's. Founders are split into the scripted and the plain group.
  Why mixed, not clonal (measured, `--smoke`, 2026-11-29): one task at a time per post, so in a
  clonal world ~15 sandboxers per post share it and each does only ~0.3 tasks a shift; in a
  nursery a sandboxer starts rare and gets most of its post's tasks, which a mixed world copies.

Reading (the AI-LLM's thresholds, not 5zorro's, from Z2 and Z5, plan-occupations "Item Z"): per
(f, sandbox wage, hunger scale), collapses per 1,000 founder ticks, mean over brains:
- easy end: the lowest scale where the clonal `brain` worlds collapse at least EASY_MIN (a few
  lives for the nurseries' hall of fame to rank by: Z5's lesson) and at most EASY_MAX (ages
  <= 2.5x with the 600-tick collapse penalty: "basically everyone survives");
- hard end: the lowest scale where the clonal `brain` worlds collapse at least HARD_LOW_MIN while
  the mixed worlds' scripted founders collapse at most HARD_HIGH_MAX (Z2's hard-end thresholds).
- the gap: in mixed worlds, plain founders' collapses minus scripted founders' (what selection
  in a nursery would see).

    python scripts/o5b_calibrate.py --smoke --wage-fractions 1.0 0.5 --sandbox-wages 0 0.4
    python scripts/o5b_calibrate.py --dims 2 --pools snapshots/z3-best-2d --wage-fractions 0.25 0.5 \\
        --sandbox-wages 0.4 0.4 --scales 0.2 0.25 0.3 0.35 0.45 0.6 --csv runs/relay-O5/calib-2d-stay.json
    python scripts/o5b_calibrate.py --report-only --csv runs/relay-O5/calib-2d-stay.json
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

from sim import sandbox, work  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from sim.simulation import Batch  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race import race_brains  # noqa: E402
from o2_race_loop import brain_means, scenario_seeds  # noqa: E402
import z_calibrate  # noqa: E402

EASY_MIN = 0.5        # clonal brain worlds' collapses per 1,000 ticks at the easy end: at least this ...
EASY_MAX = 2.5        # ... and at most this
HARD_LOW_MIN = 5.0    # clonal brain worlds' collapses at the hard end: at least this
HARD_HIGH_MAX = 1.7   # while the mixed worlds' scripted founders collapse at most this
SHARE = 5             # in a mixed world, founders whose id is a multiple of this are scripted (6 of 30)
# The brain's own choices the script never overrides. Not eat_most / eat_need: in the zero-food world
# there is nothing to eat on the ground, and these brains pick them most ticks as a way to stand still
# (measured, a traced world, 2026-11-29), so keeping them left the script idle on its station.
KEEP = ("eat_pack", "poop")
MODES = ("brain", "mixed")

_decide = Batch.decide_all
SCRIPTED = False      # set per task in each worker process (a task runs start to end in one process)
FOUNDERS = 0          # founders per world (set per task): only founders run the script, as `groups` counts
HELD: set = set()     # slots the script steered last tick (reset per task)


def scripted(npc_id: int) -> bool:
    # A founder's id is below FOUNDERS (each world numbers from 0); children and top-ups come after.
    return SCRIPTED and npc_id < FOUNDERS and npc_id % SHARE == 0


def decide(self, order: np.ndarray) -> np.ndarray:
    acts = _decide(self, order)
    if not SCRIPTED:
        return acts
    idx = {a: i for i, a in enumerate(self.sims[0].actions)}
    keep = {idx[k] for k in KEEP if k in idx}
    P = self.pop
    held = set()
    for i, slot in enumerate(order.tolist()):
        if not P.alive[slot] or P.post[slot] < 0 or int(acts[i]) in keep or not scripted(int(P.id[slot])):
            release(P, slot, self._stay)
            continue
        sim = self.sims[int(P.world[slot])]
        post = int(P.post[slot])
        t = sim.tasks[post]
        if t[sandbox.STATION] < 0:
            release(P, slot, self._stay)
            continue
        held.add(slot)
        station = sandbox.station_cell(sim.cfg, sim.posts[post][0], t[sandbox.STATION])
        pos = tuple(int(v) for v in P.pos[slot])
        acts[i] = idx["sandbox"] if pos == station else work.walk_action(idx, np.array(pos), np.array(station),
                                                                           sim.cfg.size)
        if P.queue.shape[1]:
            # the reaction queue would run this 3 ticks late, from a stale position: the script fills
            # the queue with its choice so it runs now (a controller may rewrite its queue, MR1 seams)
            P.queue[slot] = acts[i]
    HELD.clear()
    HELD.update(held)
    return acts


def release(P, slot: int, stay) -> None:
    """Hand a slot the script steered last tick back to its brain: its queue still holds the script's
    last choice, which would otherwise run for the next ticks (a refused `sandbox` off the station;
    review of 4bf9ade, F4). Refill it with `stay`, as the engine does when its own walk-to-post or
    outhouse control lets go (simulation.py, `P.queue[slot] = self._stay`), so the brain's next
    choices run with the usual delay, like every other founder's (precompact review 2026-11-30: an
    earlier version refilled it with the brain's choice, which gave scripted founders a zero-delay
    eat_pack)."""
    if slot in HELD and P.queue.shape[1]:
        P.queue[slot] = stay


Batch.decide_all = decide        # a no-op unless SCRIPTED (this script's processes only)


class Groups:
    """race_brains watcher: after the race, the founders still alive (as race_brains counts
    them), split into scripted and plain."""

    def __init__(self, sim):
        self.sim = sim

    def after_tick(self) -> None:
        pass

    def result(self) -> dict:
        return groups(self.sim)


def groups(sim) -> dict:
    out = {}
    first = [n for n in sim.npcs if n.origin == ""]
    for name, members in (("scripted", [n for n in first if scripted(int(n.id))]),
                          ("plain", [n for n in first if not scripted(int(n.id))])):
        out[f"{name}_left"] = len(members)
        out[f"{name}_collapses"] = (1000.0 * sum(n.collapses for n in members) / sum(n.lifetime for n in members)
                                    if members else float("nan"))
    return out


def world(dims: int, a, scale: float, fraction: float, sandbox_wage: float) -> dict:
    ns = argparse.Namespace(**{**vars(a), "wage": a.base_wage * fraction,
                               "set": f"{a.set},sandbox=true,sandbox_wage={sandbox_wage}"})
    return z_calibrate.world(dims, ns, scale)


def play(task: tuple) -> list[dict]:
    global SCRIPTED, FOUNDERS
    pool, k, rules, seeds, ticks, founders, cell = task
    SCRIPTED = cell["mode"] == "mixed"
    FOUNDERS = founders
    HELD.clear()
    entry = load_brain_pool(ROOT / pool)[k]
    rows = race_brains(Path(pool).name, [{"brain": entry["brain"], "merit": float("nan")}], rules, seeds,
                       ticks, founders, watch=Groups)
    for r in rows:
        r.update(entry=k, **cell)
    return rows


def cells(rows: list[dict]) -> dict:
    out = {}
    for key in sorted({(r["fraction"], r["sandbox_wage"], r["scale"], r["mode"]) for r in rows}):
        sub = [r for r in rows if (r["fraction"], r["sandbox_wage"], r["scale"], r["mode"]) == key]
        b = brain_means(sub)
        mean = lambda k: float(np.nanmean([r[k] for r in sub]))  # noqa: E731
        out[key] = {"brains": len(b), "collapses": float(np.mean([x["collapses"] for x in b])),
                    "optional": float(np.nanmean([x["optional"] for x in b])),
                    "fed": float(np.nanmean([x["fed"] for x in b])),
                    **{k: mean(k) for k in ("sandbox_opened", "sandbox_done", "sandbox_refused", "work_unpaid",
                                            "scripted_collapses", "plain_collapses", "scripted_left", "plain_left")}}
    return out


def ends(c: dict, fraction: float, sw: float) -> tuple:
    scales = sorted({k[2] for k in c if k[0] == fraction and k[1] == sw})
    get = lambda s, m: c.get((fraction, sw, s, m))  # noqa: E731
    easy = [s for s in scales if get(s, "brain") and EASY_MIN <= get(s, "brain")["collapses"] <= EASY_MAX]
    hard = [s for s in scales if get(s, "brain") and get(s, "mixed")
            and get(s, "brain")["collapses"] >= HARD_LOW_MIN and get(s, "mixed")["scripted_collapses"] <= HARD_HIGH_MAX]
    return (min(easy) if easy else None, min(hard) if hard else None)


def report(saved: dict) -> None:
    print(f"settings: {saved['settings']}")
    c = cells(saved["rows"])
    print(f"{'f':>5} {'s_wage':>6} {'scale':>6} {'mode':>6} | {'coll':>6} {'attend':>6} {'fed':>5} | {'scr coll':>8} "
          f"{'plain coll':>10} {'scr left':>8} | {'opened':>6} {'done':>6} {'refused':>7} {'unpaid':>6}")
    for (f, sw, s, m), v in c.items():
        print(f"{f:5.2f} {sw:6.2f} {s:6.3f} {m:>6} | {v['collapses']:6.2f} {v['optional']:6.3f} {v['fed']:5.3f} | "
              f"{v['scripted_collapses']:8.2f} {v['plain_collapses']:10.2f} {v['scripted_left']:8.1f} | "
              f"{v['sandbox_opened']:6.1f} {v['sandbox_done']:6.1f} {v['sandbox_refused']:7.1f} {v['work_unpaid']:6.1f}")
    for f, sw in sorted({(k[0], k[1]) for k in c}):
        easy, hard = ends(c, f, sw)
        print(f"f {f} sandbox_wage {sw}: easy end (brain collapses {EASY_MIN}-{EASY_MAX}): {easy}; hard end (brain >= "
              f"{HARD_LOW_MIN}, mixed scripted <= {HARD_HIGH_MAX}): {hard}")


def parser() -> argparse.ArgumentParser:
    """The command line, also read by scripts/view.py for this world's defaults."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--pools", nargs="+", default=["snapshots/z3-best-2d"])
    ap.add_argument("--scales", type=float, nargs="+", default=[0.2, 0.25, 0.3, 0.35, 0.45])
    ap.add_argument("--base-wage", type=float, default=4.0, help="the zero-food loop's wage (z_calibrate's)")
    ap.add_argument("--wage-fractions", type=float, nargs="+", default=[0.5])
    ap.add_argument("--sandbox-wages", type=float, nargs="+", default=[0.4])
    ap.add_argument("--food", type=float, default=0.0)
    ap.add_argument("--posts", type=int, default=2)
    ap.add_argument("--meal-breaks", type=int, default=5)
    ap.add_argument("--set", default=z_calibrate.ZERO_FOOD_SET,
                    help="the zero-food race loop's rules (z_calibrate's default); sandbox is added")
    ap.add_argument("--scenarios", type=int, default=8)
    ap.add_argument("--ticks", type=int, default=1200)
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--smoke", action="store_true", help="the first brain only, the first scale, every pair")
    ap.add_argument("--csv", default=None)
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--report-only", action="store_true")
    return ap


def main() -> None:
    ap = parser()
    a = ap.parse_args()
    if len(a.wage_fractions) != len(a.sandbox_wages):
        ap.error("--sandbox-wages pairs with --wage-fractions, one each")
    if a.report_only:
        report(json.loads((ROOT / a.csv).read_text()))
        return
    if not (a.smoke or a.csv):
        ap.error("--csv is needed (except with --smoke)")
    seeds = scenario_seeds(0, a.scenarios)
    tasks = []
    for f, sw in zip(a.wage_fractions, a.sandbox_wages):
        for scale in (a.scales[:1] if a.smoke else a.scales):
            rules = world(a.dims, a, scale, f, sw)
            for pool in a.pools:
                n = 1 if a.smoke else len(load_brain_pool(ROOT / pool))
                tasks += [(pool, k, rules, seeds, a.ticks, a.founders,
                           {"mode": m, "fraction": f, "sandbox_wage": sw, "scale": scale})
                          for k in range(n) for m in MODES]
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        rows = [r for part in ex.map(play, tasks) for r in part]
    saved = {"settings": {k: v for k, v in vars(a).items() if k not in ("jobs", "report_only")}, "rows": rows}
    if a.csv:
        csv = ROOT / a.csv
        csv.parent.mkdir(parents=True, exist_ok=True)
        csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
