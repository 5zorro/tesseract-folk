"""Relay item Z, step Z2 (5zorro's Shelf C1 answer, 2026-11-29): find the hunger ladder's ends
in the zero-food race loop's world. Easy end: hunger where basically everyone survives; hard end:
where only those who do their occupation survive.

Brains from --pools are raced, as `o2_race_loop.py` races them (clonal worlds, shared scenarios,
`o2_race.race_brains`), in the loop's world built exactly as its nurseries are (`train`'s rules,
from --food --wage --posts --meal-breaks --set), with hunger scaled by each --scales value
(`o2_race_loop.round_overrides`). Per scale: each brain's attendance and founders' collapses per
1,000 ticks; the report splits brains into attendance quarters (pooled over --pools).

Reading (the AI-LLM's thresholds, not 5zorro's; docs/plan-occupations.md "Item Z"): a collapse
adds `collapse_age_penalty` (600) ticks of age in nurseries, so c collapses per 1,000 ticks age an
NPC 1 + 0.6c times as fast. Easy end: the highest scale where the least-attending quarter
collapses <= 0.5 per 1,000 (ages <= 1.3x). Hard end: the lowest scale where the least-attending
quarter collapses >= 5 per 1,000 (ages >= 4x) while the most-attending quarter collapses <= 1.7
(ages <= 2x).

    python scripts/z_calibrate.py --dims 2 --pools snapshots/o2-rungB-start-2d snapshots/o2-loopZ-best-2d \\
        --scales 0.1 0.2 0.4 0.7 1.0 --csv runs/relay-Z/calib-2d.json
    python scripts/z_calibrate.py --report-only --csv runs/relay-Z/calib-2d.json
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

from sim.config import parse_overrides  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from mr1_ladder import nursery_rules  # noqa: E402
from o2_check import QUEUE, work_rules  # noqa: E402
from o2_race import race_brains  # noqa: E402
from o2_race_loop import brain_means, round_overrides, scenario_seeds  # noqa: E402

EASY_MAX = 0.5        # least-attending quarter's collapses per 1,000 ticks at the easy end
HARD_LOW_MIN = 5.0    # ... at least this at the hard end
HARD_HIGH_MAX = 1.7   # while the most-attending quarter collapses at most this
# The zero-food race loop's rules on top of work_rules (plan-occupations, "Zero-food race loop");
# also o5b_calibrate's and the viewer's default.
ZERO_FOOD_SET = ("wage_rule=pack,eat_pack_action=true,forced_share=0,initial_food_fraction=0,"
                 "carry_body_ratio=1,post_pain=0.01,unemployment_dole=true")


def world(dims: int, a, scale: float) -> dict:
    """The loop's nursery world (o2_race_loop.train's rules) with hunger scaled."""
    extra = {**work_rules(dims, "naive", a.food, a.posts, a.wage, True, a.meal_breaks), **parse_overrides(a.set)}
    rules = nursery_rules(dims, QUEUE, 0, extra)
    rules.update(round_overrides(rules, 0, {"hunger": [scale]}))
    rules.pop("seed")
    return rules


def play(task: tuple) -> list[dict]:
    pool, k, rules, seeds, ticks, founders, scale = task
    entry = load_brain_pool(ROOT / pool)[k]
    rows = race_brains(f"{Path(pool).name}", [{"brain": entry["brain"], "merit": float("nan")}], rules, seeds,
                       ticks, founders)
    for r in rows:
        r.update(entry=k, scale=scale)
    return rows


def quarters(rows: list[dict]) -> dict:
    """Per scale: attendance and collapses of the least- and most-attending quarters of brains."""
    out = {}
    for scale in sorted({r["scale"] for r in rows}):
        b = brain_means([r for r in rows if r["scale"] == scale])
        b.sort(key=lambda x: (x["optional"] if np.isfinite(x["optional"]) else -1.0))
        q = max(len(b) // 4, 1)
        low, high = b[:q], b[-q:]
        out[scale] = {
            "brains": len(b),
            "all_collapses": float(np.mean([x["collapses"] for x in b])),
            "low_opt": float(np.nanmean([x["optional"] for x in low])),
            "low_collapses": float(np.mean([x["collapses"] for x in low])),
            "high_opt": float(np.nanmean([x["optional"] for x in high])),
            "high_collapses": float(np.mean([x["collapses"] for x in high])),
            "fed": float(np.nanmean([x["fed"] for x in b]))}
    return out


def ends(q: dict) -> tuple:
    """(easy end, hard end) by the thresholds above; None where no scale qualifies."""
    easy = [s for s, v in q.items() if v["low_collapses"] <= EASY_MAX]
    hard = [s for s, v in q.items() if v["low_collapses"] >= HARD_LOW_MIN and v["high_collapses"] <= HARD_HIGH_MAX]
    return (max(easy) if easy else None, min(hard) if hard else None)


def report(saved: dict) -> None:
    print(f"settings: {saved['settings']}")
    q = quarters(saved["rows"])
    print(f"{'scale':>6} {'brains':>6} {'coll all':>8} | {'low q opt':>9} {'coll':>6} | {'high q opt':>10} {'coll':>6} | {'fed':>5}")
    for s, v in q.items():
        print(f"{s:6.3f} {v['brains']:6d} {v['all_collapses']:8.2f} | {v['low_opt']:9.3f} {v['low_collapses']:6.2f} | "
              f"{v['high_opt']:10.3f} {v['high_collapses']:6.2f} | {v['fed']:5.3f}")
    easy, hard = ends(q)
    print(f"easy end (least-attending quarter collapses <= {EASY_MAX}): {easy}; hard end (low quarter >= "
          f"{HARD_LOW_MIN}, high quarter <= {HARD_HIGH_MAX}): {hard}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--pools", nargs="+", default=[])
    ap.add_argument("--scales", type=float, nargs="+", default=[0.1, 0.2, 0.4, 0.7, 1.0])
    ap.add_argument("--food", type=float, default=0.0)
    ap.add_argument("--wage", type=float, default=4.0)
    ap.add_argument("--posts", type=int, default=2)
    ap.add_argument("--meal-breaks", type=int, default=5)
    ap.add_argument("--set", default=ZERO_FOOD_SET,
                    help="the zero-food race loop's rules (plan-occupations, \"Zero-food race loop\")")
    ap.add_argument("--scenarios", type=int, default=8)
    ap.add_argument("--ticks", type=int, default=1200)
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    seeds = scenario_seeds(0, a.scenarios)
    tasks = []
    for scale in a.scales:
        rules = world(a.dims, a, scale)
        for pool in a.pools:
            tasks += [(pool, k, rules, seeds, a.ticks, a.founders, scale) for k in range(len(load_brain_pool(ROOT / pool)))]
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        rows = [r for part in ex.map(play, tasks) for r in part]
    saved = {"settings": {k: v for k, v in vars(a).items() if k not in ("jobs", "report_only")}, "rows": rows}
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()
