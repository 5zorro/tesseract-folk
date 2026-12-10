"""Relay item PG, step 2: the potty gym's brains back in the race world, against the hall they came from.

The race world is the hall's own (`z_calibrate.world` at hunger --scale, as `pg_gym.py` builds it) with the
race loop's potty rules on: compost holes, the "hole here" sense, digs refused within the default city radius
of a post (4), and potty pain at item D3's settings (2D 0.02 a tick for 3 ticks, 4D 0.04 for 10;
`runs/relay-D/d3/queue.json`). Founders live a full race (--ticks 1,200: they work from age 300), so the
posts, shifts and walks are all in play, unlike the gym.

Arms: the hall as fitted (its dig output at the warm-start bias: the floor) and the gym's kept group
(`pg_gym.py --save`). Each entry is raced as the races do (`o2_race.race_brains`: clonal worlds, shared
scenarios). Reported per arm: buried share (hole poops / (poops + accidents), every NPC in the world), the
founders' collapses per 1,000 founder-ticks, fed to mate, and potty collapses (world totals); per 1,000 NPC-ticks, poop events, refused digs, potty and hunger collapses and
outhouse poops (a worker walked to its post's outhouse when urgent, not in the buried share's poops), and the mean
body mass. And rule R2's
Price check for the race loop that follows: across every raced entry, the Spearman link between buried
share and the race's two scores (founders' collapses, fed). Measured, not selected on.

`--digger` (the best case, in its own invocation): the hall with item I's hand-built digger patched into
every NPC (`probe_digger.py`: a chosen poop on a cell with no open hole becomes a dig, and the next decision a
poop). The patch is process-wide, so this arm runs alone (its own --out), never beside the brains' arms.

    python scripts/pg_race_check.py --dims 2 --gym snapshots/pg-best-2d --out runs/relay-PG/race-2d.json
    python scripts/pg_race_check.py --dims 2 --digger --out runs/relay-PG/digger-2d.json
    python scripts/pg_race_check.py --report-only --out runs/relay-PG/race-2d.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim.nursery import load_brain_pool  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race import race_brains, spearman  # noqa: E402
from o2_race_loop import scenario_seeds  # noqa: E402
from pg_gym import POOLS, gym_rules  # noqa: E402

PAIN = {2: (0.02, 3), 4: (0.04, 10)}     # item D3's potty pain per dims (runs/relay-D/d3/queue.json)


def race_rules(dims: int, scale: float) -> dict:
    pain, ticks = PAIN[dims]
    rules = gym_rules(dims, scale, {"potty_pain": pain, "potty_pain_ticks": ticks})
    del rules["compost_city_radius"]                     # the race world's city: Config's default radius
    return rules


class Extra:
    """Per world, beside race_brains' counts: refused digs (a refused dig does nothing, so it idles: hunger
    runs idle_hunger_multiplier faster after idle_grace_ticks) and NPC-ticks (every NPC, to put world
    totals on a per-NPC-tick footing: arms that breed differently fill their worlds differently) and body mass
    summed over NPC-ticks (mass reaches the bowel at metabolism_rate x body a tick, so smaller bodies poop less often)."""

    def __init__(self, sim):
        self.sim, self.npc_ticks, self.body_ticks = sim, 0, 0.0

    def after_tick(self) -> None:
        live = self.sim.pop.live(self.sim.index)
        self.npc_ticks += int(live.size)
        self.body_ticks += float(self.sim.pop.body[live].sum())

    def result(self) -> dict:
        st = self.sim.stats
        return {"npc_ticks": self.npc_ticks, "body_ticks": self.body_ticks,
                **{k: sum(h.get(k, 0) for h in st.history) + st.window.get(k, 0)
                   for k in ("holes_refused", "work_outhouse_poops")}}


def play(task: tuple) -> list[dict]:
    arm, k, brain, rules, seeds, ticks, founders = task
    if arm == "digger":
        import probe_digger  # noqa: F401  (patches Batch.decide_all: main set PROBE_DIGGER for this run only)
    rows = race_brains(arm, [{"brain": brain, "merit": float("nan")}], rules, seeds, ticks, founders, watch=Extra)
    for r in rows:
        r.update(arm=arm, entry=k)
    return rows


def per_k(rs: list[dict], f) -> float:
    n = sum(r.get("npc_ticks", 0) for r in rs)
    return 1000.0 * sum(f(r) for r in rs) / n if n and all("holes_refused" in r for r in rs) else float("nan")


def per_entry(rows: list[dict]) -> list[dict]:
    out = []
    for key in sorted({(r["arm"], r["entry"]) for r in rows}):
        rs = [r for r in rows if (r["arm"], r["entry"]) == key]
        events = sum(r["poops"] + r["accidents"] for r in rs)
        out.append({"arm": key[0], "entry": key[1],
                    "buried": sum(r["hole_poops"] for r in rs) / events if events else float("nan"),
                    "accident": sum(r["accidents"] for r in rs) / events if events else float("nan"),
                    "digs": sum(r["holes_dug"] for r in rs) / events if events else float("nan"),
                    "collapses": float(np.mean([r["collapses"] for r in rs])),
                    "fed": float(np.nanmean([r["fed"] for r in rs])),
                    "potty": float(np.mean([r["collapse_potty"] for r in rs])),
                    "stink": float(np.mean([r["collapse_stink"] for r in rs])),
                    "hunger": float(np.mean([r["collapse_nutrient_starve"] + r["collapse_body_starve"] for r in rs])),
                    # per 1,000 NPC-ticks (every NPC in the world); nan in rows saved before the Extra watcher
                    "events_k": per_k(rs, lambda r: r["poops"] + r["accidents"]),
                    "refused_k": per_k(rs, lambda r: r["holes_refused"]),
                    "potty_k": per_k(rs, lambda r: r["collapse_potty"]),
                    "hunger_k": per_k(rs, lambda r: r["collapse_nutrient_starve"] + r["collapse_body_starve"]),
                    # a worker walked to its post's outhouse when urgent empties its bowel there (sim/work.py
                    # toilet_visit), not counted in poops or accidents
                    "outhouse_k": (per_k(rs, lambda r: r["work_outhouse_poops"])
                                   if all("work_outhouse_poops" in r for r in rs) else float("nan")),
                    # mean body mass per NPC-tick; nan in rows saved before body_ticks was counted
                    "body": (sum(r["body_ticks"] for r in rs) / sum(r["npc_ticks"] for r in rs)
                             if all("body_ticks" in r for r in rs) and sum(r["npc_ticks"] for r in rs)
                             else float("nan"))})
    return out


def report(saved: dict) -> None:
    s, es = saved["settings"], per_entry(saved["rows"])
    print(f"PG race check, {s['dims']}D, hall {s['pool']} vs gym {s['gym']}, {s['scenarios']} scenarios x "
          f"{s['ticks']} ticks x {s['founders']} founders, hunger x{s['scale']}")
    print(f"{'arm':>5} {'n':>3} {'buried':>7} {'(sd)':>6} {'digs/ev':>7} {'accid':>6} {'collapses':>9} {'(se)':>6} "
          f"{'fed':>6} {'potty':>6} {'stink':>6} {'hunger':>6}")
    for arm in ("hall", "gym", "digger"):
        sub = [e for e in es if e["arm"] == arm]
        if not sub:
            continue
        def m(k):
            return float(np.nanmean([e[k] for e in sub]))
        se = float(np.nanstd([e["collapses"] for e in sub]) / np.sqrt(len(sub)))
        print(f"{arm:>5} {len(sub):>3} {m('buried'):>7.3f} {np.nanstd([e['buried'] for e in sub]):>6.3f} "
              f"{m('digs'):>7.3f} {m('accident'):>6.3f} {m('collapses'):>9.3f} {se:>6.3f} {m('fed'):>6.3f} "
              f"{m('potty'):>6.1f} {m('stink'):>6.1f} {m('hunger'):>6.1f}")
        print(f"      per 1,000 NPC-ticks: poop events {m('events_k'):.1f}, refused digs {m('refused_k'):.1f}, "
              f"potty collapses {m('potty_k'):.2f}, hunger collapses {m('hunger_k'):.2f}, "
              f"mean body mass {m('body'):.3f}, outhouse poops {m('outhouse_k'):.1f}")
    for arm in ("gym", "all"):
        sub = [e for e in es if arm == "all" or e["arm"] == arm]
        b = [e["buried"] for e in sub]
        if len(set(b)) < 2:                  # spearman of a constant reads +1.00: say so instead
            print(f"Price check ({arm}, {len(sub)} entries): no spread in buried share, no link to read")
            continue
        print(f"Price check ({arm}, {len(sub)} entries): buried vs founders' collapses "
              f"{spearman(b, [e['collapses'] for e in sub]):+.2f}, vs fed {spearman(b, [e['fed'] for e in sub]):+.2f}")
    print("buried: hole poops / (poops + accidents), world totals (outhouse poops not counted); collapses: the founders' per 1,000 founder-ticks; "
          "potty/stink/hunger (nutrient + body starving): world collapses by cause per race")


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--pool", default=None, help="the hall (default: pg_gym.POOLS for --dims)")
    ap.add_argument("--gym", default=None, help="the gym's kept group (pg_gym.py --save)")
    ap.add_argument("--scale", type=float, default=0.6)
    ap.add_argument("--scenarios", type=int, default=4)
    ap.add_argument("--ticks", type=int, default=1200)
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--digger", action="store_true", help="only the hall with item I's hand-built digger")
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--report-only", action="store_true")
    return ap


def main() -> None:
    a = parser().parse_args()
    if a.report_only:
        report(json.loads((ROOT / a.out).read_text()))
        return
    a.pool = a.pool or POOLS[a.dims]
    rules = race_rules(a.dims, a.scale)
    seeds = scenario_seeds(2_000, a.scenarios)          # neither the gym's training nor its held-out seeds
    arms = [("hall", a.pool)] + ([("gym", a.gym)] if a.gym else [])
    if a.digger:
        if a.gym:
            raise SystemExit("--digger runs alone: its patch would reach every arm in the same workers")
        os.environ["PROBE_DIGGER"] = "1"                  # inherited by the workers, which import probe_digger
        arms = [("digger", a.pool)]
    tasks = [(arm, k, e["brain"], rules, seeds, a.ticks, a.founders)
             for arm, pool in arms for k, e in enumerate(load_brain_pool(ROOT / pool))]
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        rows = [r for part in ex.map(play, tasks) for r in part]
    saved = {"settings": {k: v for k, v in vars(a).items() if k not in ("jobs", "report_only")}, "rows": rows}
    out = ROOT / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
