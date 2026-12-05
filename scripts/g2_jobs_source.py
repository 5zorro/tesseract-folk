"""Shelf card G2-a, option e (5zorro 2026-12-02, "run e"; docs/plan-memory-reaction.md MR3 "Check e"):
where do the trained pools' sandbox jobs come from?

Every press of `sandbox` is sorted by where the presser stood: on the open task's station while
workable (a job), on that station before it was workable (chime delay), on the other station while
a task was open, on a station with no task open, in the area off the stations, or away from it.
Per NPC: presses and jobs at station 0 / 1, to see whether job-doers park on one station.
Measured only; nothing scored (rule 6). Patches `sandbox.act` (a module attribute both engines
call) to sort the presses; the worlds are the gym's (g1_gym: O5b's world, hunger x0.3, delay 2,
window 4), and for G2a's pool the same without the chime and with G2a's 20-tick window.

    python scripts/g2_jobs_source.py --out runs/relay-G2/check-e-2d.json      # ~1 min, 12 jobs
    python scripts/g2_jobs_source.py --report runs/relay-G2/check-e-2d.json
    python scripts/g2_jobs_source.py --pools effort --out runs/relay-G2/check-e-effort-2d.json   # option a's pool
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402

from sim import sandbox  # noqa: E402
from sim.config import Config  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from sim.simulation import Simulation  # noqa: E402
import g1_gym  # noqa: E402
import o5b_calibrate  # noqa: E402
from o2_race import fit, race_brains  # noqa: E402
from o2_race_loop import scenario_seeds  # noqa: E402

REC: dict[int, dict] = {}
_act = sandbox.act


def where(sim, npc) -> tuple[str, int]:
    """(kind, station index or -1) of a press, judged before the press changes the task."""
    if npc.post < 0:
        return "no_post", -1
    p = int(npc.post)
    cell = sim.posts[p][0]
    pos = tuple(int(v) for v in npc.pos)
    st = next((k for k in (0, 1) if pos == sandbox.station_cell(sim.cfg, cell, k)), -1)
    t = sim.tasks[p]
    if st >= 0:
        if t[sandbox.STATION] < 0:
            return "station_no_task", st
        if st != t[sandbox.STATION]:
            return "other_station", st
        return ("job" if sandbox.workable(sim, p) else "station_early"), st
    if bool(sandbox.in_area(sim.cfg, pos, cell)):
        return "area_off_station", -1
    return "away", -1


def act(sim, npc) -> bool:
    rec = REC.get(id(sim))
    kind, st = where(sim, npc) if rec is not None else ("", -1)
    did = _act(sim, npc)
    if rec is not None:
        rec["kinds"][kind] += 1
        if did != (kind == "job"):        # the sort disagrees with the sim: counted apart, never in the presses
            rec["mismatch"] += 1
        per = rec["npc"].setdefault(int(npc.id), [0, 0, 0, 0])   # presses st0, st1, jobs st0, jobs st1
        if st >= 0:
            per[st] += 1
            if did:
                per[2 + st] += 1
    return did


sandbox.act = act   # module attribute: both engines call sandbox.act at call time


class Watch:
    def __init__(self, sim):
        REC[id(sim)] = {"kinds": Counter(), "npc": {}, "mismatch": 0}
        self.sim = sim

    def after_tick(self) -> None:
        pass

    def result(self) -> dict:
        r = REC.pop(id(self.sim))
        return {"kinds": dict(r["kinds"]), "npc": r["npc"], "mismatch": r["mismatch"]}


# Each pool, and the rules it was trained in on top of the gym's world (copied from the training commands in
# docs/plan-memory-reaction.md MR3 "G2a", "G2b" and "Option a: effort": pools don't record their rules yet,
# openitems). "chime": the gym's chime world (g1_gym.world, delay 2); otherwise O5b's world without it.
# "effort": the trainer's-order run (from G2a's pool, effort 1.0, runs/relay-G2/best-effort-2d.json).
POOLS = {"g2a": ("snapshots/g2a-best-2d", False, "sandbox_task_ticks=20"),
         "learned": ("snapshots/g2b-learned-best-2d", True, ""),
         "buffer": ("snapshots/g2b-buffer-best-2d", True, "sandbox_chime_memory=12"),
         "effort": ("snapshots/g2a-effort-best-2d", False, "sandbox_task_ticks=20,sandbox_effort=1.0")}


def rules_for(name: str, a) -> dict:
    _, chime, extra = POOLS[name]
    ns = argparse.Namespace(**{**vars(a), "set": f"{a.set},{extra}" if extra else a.set})
    if chime:
        return g1_gym.world(ns, 2)
    return o5b_calibrate.world(a.dims, ns, a.scale, a.wage_fraction, a.sandbox_wage)


def play(task):
    name, k, scenarios, ticks = task
    a = g1_gym.parser().parse_args([])
    rules = rules_for(name, a)
    probe = Simulation(Config(**{**rules, "initial_npcs": 1}))
    brain = fit(load_brain_pool(ROOT / POOLS[name][0])[k]["brain"], probe)
    rows = race_brains(name, [{"brain": brain, "merit": float("nan")}], rules, scenario_seeds(0, scenarios),
                       ticks, a.founders, watch=Watch)
    for r in rows:     # every press the sim counted must have been sorted (else the patch missed some)
        sorted_presses = sum(r["kinds"].values())
        if sorted_presses != r["sandbox_done"] + r["sandbox_refused"]:
            raise SystemExit(f"{name} entry {k}: sorted {sorted_presses} presses, the sim counted "
                             f"{r['sandbox_done'] + r['sandbox_refused']}: does an engine call sandbox.act directly?")
    return [{"pool": name, "entry": k, "kinds": r["kinds"], "npc": r["npc"], "mismatch": r["mismatch"],
             "opened": r["sandbox_opened"], "done": r["sandbox_done"]} for r in rows]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scenarios", type=int, default=4)
    ap.add_argument("--ticks", type=int, default=900)
    ap.add_argument("--entries", type=int, default=20)
    ap.add_argument("--out", help="where to save the rows (JSON); needed unless --report")
    ap.add_argument("--report", metavar="JSON", help="print the report of a saved run and stop")
    ap.add_argument("--jobs", type=int, default=12)
    ap.add_argument("--pools", nargs="+", choices=list(POOLS), default=["g2a", "learned", "buffer"])
    x = ap.parse_args()
    if x.report:
        report(json.loads(Path(x.report).read_text()))
        return
    if not x.out:
        ap.error("--out is needed (except with --report)")
    out = Path(x.out)
    out.parent.mkdir(parents=True, exist_ok=True)       # runs/ is not in git
    tasks = [(n, k, x.scenarios, x.ticks) for n in x.pools
             for k in range(min(x.entries, len(load_brain_pool(ROOT / POOLS[n][0]))))]
    with ProcessPoolExecutor(max_workers=x.jobs) as ex:
        rows = [r for part in ex.map(play, tasks) for r in part]
    out.write_text(json.dumps(rows))
    report(rows)


def report(rows):
    for name in [n for n in POOLS if any(r["pool"] == n for r in rows)]:
        sub = [r for r in rows if r["pool"] == name]
        kinds = Counter()
        for r in sub:
            kinds.update(r["kinds"])
        presses = sum(kinds.values())
        jobs, opened = sum(r["done"] for r in sub), sum(r["opened"] for r in sub)
        print(f"\n== {name}: {len(sub)} worlds, opened {opened}, jobs {jobs} ({jobs / max(opened, 1):.2f}), "
              f"presses {presses} ({presses / max(jobs, 1):.0f} a job)")
        for k, v in kinds.most_common():
            print(f"   {k:18s} {v:8d}  {v / max(presses, 1):.3f}")
        mismatch = sum(r.get("mismatch", 0) for r in sub)   # older saved runs counted none apart
        if mismatch:
            print(f"   WARNING: {mismatch} presses sorted differently from the sim's own result")
        fav_press, fav_job, doers = [], [], 0
        all_jobs = []
        for r in sub:
            for nid, (p0, p1, j0, j1) in r["npc"].items():
                if p0 + p1:
                    fav_press.append(max(p0, p1) / (p0 + p1))
                if j0 + j1:
                    doers += 1
                    fav_job.append(max(j0, j1) / (j0 + j1))
                    all_jobs.append(j0 + j1)
        js = sorted(all_jobs, reverse=True)
        top = sum(js[: max(1, len(js) // 10)]) / max(sum(js), 1)
        print(f"   NPCs pressing on a station: {len(fav_press)}; mean share at their favourite station "
              f"{np.mean(fav_press) if fav_press else float('nan'):.2f}")
        print(f"   job-doers: {doers}; mean share of jobs at their favourite station "
              f"{np.mean(fav_job) if fav_job else float('nan'):.2f} (>=0.8 for "
              f"{np.mean([f >= 0.8 for f in fav_job]) if fav_job else float('nan'):.2f} of them); "
              f"top 10% of doers do {top:.2f} of jobs")
        s0, s1, d0, d1 = (sum(v[i] for r in sub for v in r["npc"].values()) for i in range(4))
        print(f"   station 0 (the post's cell) share: of station presses {s0 / max(s0 + s1, 1):.2f}, "
              f"of jobs {d0 / max(d0 + d1, 1):.2f}")


if __name__ == "__main__":
    main()
