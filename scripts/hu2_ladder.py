"""HU2's hunger ladder, the smell test for hunting (docs/plan-hunting.md, HU2 "Check"; relay item
HU2L, 5zorro 2026-12-08: "WL and HU2 ladder"; DESIGN.md: "each new stimulus gets a hunger ladder
first as a smell test: where selection starts pressuring and where rewards get traction").

The 2D M2 forager pools (m3_ladder.NURSERIES[2], as o2_calibrate loads them) warm-started into a
melee world (sim/nursery.py gives the `strike` row zero weights and the starting bias `new_output_bias`, -2,
and the creature inputs zero weights): creatures
(`creature_counts`), `hunting` and `eat_pack_action` on, wild food off (`food_growth_rate` 0,
`initial_food_fraction` 0, as the zero-food world), no posts. Arms: hunger (2D `nutrient_decay`
0.003 x k, as o2_calibrate scales it) crossed with the creature counts, plus an anchor arm with
wild food on (the plain world's growth) at hunger x1 and the first creature count, so the only
difference from its hunting twin is the wild food. Each arm: every pool x --seeds worlds of --ticks,
measured over the late half.

Per arm (DESIGN.md's two measures first): starving share (NPC-ticks with the lowest nutrient under
`starving_threshold`), fed to mate, collapses per 1,000 NPC-ticks, strikes landed per 1,000
NPC-ticks, the refused share of strikes, kills per kind per 1,000 NPC-ticks, mean population.

    python scripts/hu2_ladder.py --out runs/relay-HU2L/ladder.json
    python scripts/hu2_ladder.py --report-only --out runs/relay-HU2L/ladder.json

Other pools and dimensions (relay item HU4d, 2026-12-10: the hunter gym's groups against random brains, to find the
prey count where a nursery's hunters start to breed): --pools takes snapshot folders and `random` (the world's own
random brains, never trained), --dims the world's dimension (the play world of o2_check.rules at that dimension and its
own hunger); the report then has a row per arm and pool.

    python scripts/hu2_ladder.py --dims 2 --pools snapshots/hu4-gym-2d-d random --hunger 1 --creatures 16+0 64+0 \
        --no-anchor --out runs/relay-HU4/ladder-2d.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import creatures  # noqa: E402
from sim.simulation import Batch  # noqa: E402
from m3_ladder import NURSERIES, ROOT  # noqa: E402
from o2_calibrate import Shortfall  # noqa: E402
from o2_check import rules  # noqa: E402
from o2_step0 import Intake  # noqa: E402
from sweep import Run  # noqa: E402

LOG_EVERY = 250
RANDOM = "random"      # a --pools entry: no pool, the world's own random brains
MIN_TICKS = 0          # Shortfall's shortest life for its per-life measures, which this script doesn't report


# ================================================================ pure parts (tested)
def arms(hungers: list[float], counts: list[str], anchor: bool = True, dims: int = 2) -> list[dict]:
    """The ladder's arms: every hunger x creature count with wild food off, then the anchor
    (wild food on, hunger x1, the first creature count)."""
    out = [{"dims": dims, "hunger": float(h), "creatures": c, "food": 0.0} for h in hungers for c in counts]
    if anchor:
        out.append({"dims": dims, "hunger": 1.0, "creatures": counts[0], "food": 1.0})
    return out


def label(arm: dict) -> str:
    return f"x{arm['hunger']:g} c{arm['creatures']}" + (" food" if arm["food"] else "")


def world_rules(arm: dict) -> dict:
    """An arm's rules: the play world at arm["dims"] (default 2; o2_check.rules, no posts) with wild food
    scaled by arm["food"] (0: none grows and none at the start), hunting on, hunger x arm["hunger"]."""
    r = rules(arm.get("dims", 2), "no work", arm["food"], 0, 0.0)
    if not arm["food"]:
        r["initial_food_fraction"] = 0.0
    r.update(creature_counts=arm["creatures"], hunting=True, eat_pack_action=True)
    r["nutrient_decay"] = r["nutrient_decay"] * arm["hunger"]
    return r


# ================================================================ worker
def run_arm(task: tuple) -> list[dict]:
    """One arm and one pool (`random`: the world's own random brains): every seed in one batch."""
    arm, source, seeds, ticks = task
    overrides = world_rules(arm)
    if source != RANDOM:
        overrides["brains_from"] = str(ROOT / source)
    runs = [Run(dict(overrides), seed, ticks, 0.5, LOG_EVERY) for seed in seeds]
    shorts = [Shortfall(r.sim, ticks // 2, MIN_TICKS) for r in runs]
    intakes = [Intake(r.sim, ticks // 2) for r in runs]
    batch = Batch([r.sim for r in runs])
    for _ in range(ticks):
        for r in runs:
            r.before_tick()
        batch.step()
        for r, sh, i in zip(runs, shorts, intakes):
            r.after_tick()
            sh.after_tick()
            i.after_tick()
    out = []
    for seed, r, sh, i in zip(seeds, runs, shorts, intakes):
        late = [h for h in r.sim.stats.history if h["tick"] > ticks // 2]
        total = lambda k: sum(h.get(k, 0) for h in late)  # noqa: E731
        rate = lambda n: 1000 * n / sh.ticks if sh.ticks else float("nan")  # noqa: E731
        per_k = lambda k: rate(total(k))  # noqa: E731
        tried = total("strikes") + total("strikes_refused")
        by_kind = np.zeros(len(creatures.kinds(r.sim.cfg)))                  # one per kind, A first
        for h in late:
            by_kind += h.get("kills_by_kind", 0)
        out.append({**arm, "arm": label(arm), "source": Path(source).name, "seed": seed, "ticks": ticks,
                    "starving": sh.result()["starving"], "fed": i.fed_share(),
                    "collapses": per_k("collapses"), "strikes": per_k("strikes"),
                    "refused_share": total("strikes_refused") / tried if tried else float("nan"),
                    "kills": per_k("kills"),
                    **{f"kills_{chr(65 + j)}": rate(float(n)) for j, n in enumerate(by_kind)},   # kinds A, B..
                    "npc_ticks": sh.ticks, "pop_mean": sh.ticks / max(ticks - ticks // 2, 1)})
    return out


# ================================================================ report
COLUMNS = ("starving", "fed", "collapses", "strikes", "refused_share", "kills", "pop_mean")


def report(rows: list[dict], by_pool: bool = False) -> str:
    """A row per arm (the pools averaged, as HU2L's two forager pools), or per arm and pool."""
    kinds = sorted({k for r in rows for k in r if k.startswith("kills_")})
    if by_pool:
        rows = [{**r, "arm": f"{r['arm']} {r['source']}"} for r in rows]
    head = f"{'arm':22s} {'worlds':>6s} " + " ".join(f"{c:>13s}" for c in COLUMNS + tuple(kinds))
    lines = [head, "(per 1,000 NPC-ticks: collapses, strikes landed, kills; refused_share: refused / tried strikes; "
                   "late half; nan: no strike tried)"]
    for name in dict.fromkeys(r["arm"] for r in rows):
        r = [x for x in rows if x["arm"] == name]
        cells = []
        for c in COLUMNS + tuple(kinds):
            v = np.array([x.get(c, float("nan")) for x in r], float)
            cells.append(f"{np.nanmean(v):13.4f}" if np.isfinite(v).any() else f"{'nan':>13s}")
        lines.append(f"{name:22s} {len(r):6d} " + " ".join(cells))
    return "\n".join(lines)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hunger", type=float, nargs="+", default=[1.0, 1.25, 1.5, 2.0])
    ap.add_argument("--creatures", nargs="+", default=["6+6", "12+12"], help="creature_counts per arm")
    ap.add_argument("--no-anchor", action="store_true", help="leave out the wild-food anchor arm")
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--pools", nargs="+", default=None,
                    help=f"snapshot folders or {RANDOM!r} (default: the 2D M2 forager pools, HU2L's)")
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--ticks", type=int, default=5000)
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args(argv)
    out = Path(a.out) if Path(a.out).is_absolute() else ROOT / a.out
    if a.report_only:
        saved = json.loads(out.read_text())
        print(report(saved["rows"], bool(saved["settings"].get("pools"))))
        return
    if not a.pools and a.dims != 2:
        ap.error("the default pools are 2D's: give --pools for another dimension")
    seeds = list(range(a.seeds))
    tasks = [(arm, src, seeds, a.ticks) for arm in arms(a.hunger, a.creatures, not a.no_anchor, a.dims)
             for src in (a.pools or NURSERIES[2])]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        rows = [r for part in ex.map(run_arm, tasks) for r in part]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"settings": vars(a), "minutes": (time.time() - t0) / 60, "rows": rows}, default=float))
    print(f"{(time.time() - t0) / 60:.1f} min")
    print(report(rows, bool(a.pools)))


if __name__ == "__main__":
    main()
