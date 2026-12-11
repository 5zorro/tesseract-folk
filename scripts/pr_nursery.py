"""Relay item PR, step 3b (docs/plan-prayer-gym.md, "Step 3 as planned"): does prayer use survive selection where it
must pay against hunger? Each arm's pool seeds a nursery in the forager world with shrines, at the world's own secret
rate (`pr_gym.gym_rules`' forager world with --secrets and --set), breeding on, at the default collapse age penalty
(300: the scratch run used it, though its notes said 600, `ladder.NURSERY_RULES`; leg-20261211-100402's --check
found it; `--set collapse_age_penalty=600` for the nursery's); per --window ticks it logs NPC-ticks, population, the highest generation, births, collapses
by cause, prayers answered and ignored, worships and secrets claimed. run_headless doesn't log worships or ignored
prayers, hence this script. It replaces leg-20261211-090403's scratch script (openitems; its results,
`runs/relay-PR/nursery3b-2d*.json`, are reproduced exactly: `--check`).

**The AI-LLM's design, vetoable** (relay rule R3): the arms are the step-2 group (`pr-step2-p4-2d`), the step-1 group
(`pr-step1-f5-2d`) and the forager hall (the control, `pr_gym.FORAGER_POOLS`). Read answered prayers per 1,000
NPC-ticks by window: prayer use survives selection if the last windows' rate stays above a third of the first two
windows' (the pass mark set with PR3-21; `predictions.md` item PR, step 3b).

    python scripts/pr_nursery.py --ticks 20000 --out runs/relay-PR/nursery3b-2d.json
    python scripts/pr_nursery.py --report-only --out runs/relay-PR/nursery3b-2d.json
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

from sim.config import Config, parse_overrides  # noqa: E402
from sim.nursery import load_brain_pool, seed_brains  # noqa: E402
from sim.simulation import Simulation  # noqa: E402
from sim.stats import CAUSES  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from pr_gym import FORAGER_POOLS, gym_rules  # noqa: E402

COUNTS = ("births", "collapses", "prayers_answered", "prayers_ignored", "worships", "secrets_claimed") + tuple(
    f"collapse_{c}" for c in CAUSES)
ARMS = {2: {"p4": "snapshots/pr-step2-p4-2d", "f5": "snapshots/pr-step1-f5-2d", "hall": FORAGER_POOLS[2]}}


def world_rules(dims: int, secrets: int, extra: dict) -> dict:
    """The forager world with shrines at the world's own secret rate (gym_rules' gym settings overridden by
    --secrets and --set; the hunger scale 0.6 is unused in the forager world)."""
    return gym_rules(dims, 0.6, secrets, extra, "forager")


def one(task: tuple) -> dict:
    """One nursery: (arm, pool, seed, rules, ticks, window) -> its rows, one per window."""
    arm, pool, seed, rules, ticks, window = task
    sim = Simulation(Config(**{**rules, "seed": seed}), log_every=10**9)
    seed_brains(sim, load_brain_pool(ROOT / pool))
    w = sim.stats.window
    rows, last, npc_ticks = [], {c: 0 for c in COUNTS}, 0
    for t in range(1, ticks + 1):
        sim.step()
        live = [n for n in sim.npcs if n.alive]
        npc_ticks += len(live)
        if t % window == 0:
            now = {c: int(w.get(c, 0)) for c in COUNTS}
            rows.append({"tick": t, "npc_ticks": npc_ticks, "population": len(live),
                         "max_generation": max((n.generation for n in live), default=0),
                         **{c: now[c] - last[c] for c in COUNTS}})
            last, npc_ticks = now, 0
    return {"arm": arm, "pool": pool, "seed": seed, "rows": rows}


def rate(runs: list[dict], key: str, lo: int, hi: int) -> float:
    """The median over seeds of `key` per 1,000 NPC-ticks over windows ending in (lo, hi]."""
    per = []
    for r in runs:
        rows = [x for x in r["rows"] if lo < x["tick"] <= hi]
        n = sum(x["npc_ticks"] for x in rows)
        per.append(sum(x[key] for x in rows) * 1000.0 / n if n else float("nan"))
    return float(np.median(per)) if per else float("nan")


def report(saved: dict) -> None:
    runs, ticks = saved["runs"], saved["settings"]["ticks"]
    if ticks < 10000:
        raise SystemExit("report: needs --ticks >= 10,000 (its spans are 0-2,000, 5,000-10,000 and the last 5,000)")
    spans = [(0, 2000), (5000, 10000), (ticks - 5000, ticks)]
    keys = ("collapses", "prayers_answered", "worships", "prayers_ignored", "secrets_claimed")
    print("arm   ticks          " + "  ".join(f"{k[:12]:>12}" for k in keys) + "   (per 1,000 NPC-ticks, median over seeds)")
    for arm in dict.fromkeys(r["arm"] for r in runs):
        mine = [r for r in runs if r["arm"] == arm]
        for lo, hi in spans:
            print(f"{arm:5} {lo:>6}-{hi:<7} " + "  ".join(f"{rate(mine, k, lo, hi):12.2f}" for k in keys))
        first = [rate([r], "prayers_answered", 0, 2000) for r in mine]
        last = [rate([r], "prayers_answered", ticks - 5000, ticks) for r in mine]
        print(f"{arm:5} last/first answered per seed: " + ", ".join(
            f"{b / a:.2f}" if a else "n/a" for a, b in zip(first, last)))


def settings(a) -> dict:
    return {k: v for k, v in vars(a).items() if k not in ("report_only", "check")}


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dims", type=int, default=2, choices=sorted(ARMS))
    ap.add_argument("--arms", default="p4,f5,hall", help="comma-separated names from ARMS")
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--ticks", type=int, default=20000)
    ap.add_argument("--window", type=int, default=1000)
    ap.add_argument("--secrets", type=int, default=5, help="max_secrets (the world's own: 5)")
    ap.add_argument("--set", default="n_shrines=2,secret_interval=50",
                    help="extra world settings, k=v,k=v; replaces the default whole, so restate secret_interval=50 "
                         "(else gym_rules' gym value 1 applies)")
    ap.add_argument("--jobs", type=int, default=None, help="worker processes (default: every CPU)")
    ap.add_argument("--out", help="the result file (required unless --check)")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--check", help="a saved result: rerun its first run and say whether its rows match")
    return ap


def main(argv=None) -> None:
    a = parser().parse_args(argv)
    out = ROOT / a.out if a.out else None
    if a.report_only and out is None:
        raise SystemExit("--report-only needs --out")
    if a.report_only:
        report(json.loads(out.read_text()))
        return
    rules = world_rules(a.dims, a.secrets, parse_overrides(a.set) if a.set else {})
    arms = [x for x in a.arms.split(",") if x]
    tasks = [(arm, ARMS[a.dims][arm], s, rules, a.ticks, a.window) for arm in arms for s in range(1, a.seeds + 1)]
    if a.check:
        old = json.loads((ROOT / a.check).read_text())   # a list: the scratch run's format, without its rules
        first = old[0] if isinstance(old, list) else old["runs"][0]
        if not first["rows"]:
            raise SystemExit(f"{a.check}: its first run has no rows")
        if isinstance(old, dict):                            # this script's format: rerun with the saved settings
            rules, a.window = old["rules"], old["settings"]["window"]
        new = one((first["arm"], first["pool"], first["seed"], rules, len(first["rows"]) * a.window, a.window))
        same = new["rows"] == [{k: r[k] for k in new["rows"][0]} for r in first["rows"]]
        print(f"--check {a.check} ({first['arm']}, seed {first['seed']}): {'MATCH' if same else 'DIFFERENT'}")
        return
    if not a.out:
        raise SystemExit("--out is required")
    if out.exists():
        raise SystemExit(f"{a.out} exists: pick a new --out")
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        runs = list(ex.map(one, tasks))
    saved = {"settings": settings(a), "rules": rules, "runs": runs}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(saved))
    report(saved)


if __name__ == "__main__":
    main()
