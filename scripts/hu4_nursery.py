"""Relay item HU4 step HU4d, the hunter nursery (docs/plan-hunting.md HU4 step 3, 5zorro's design: "thin the creatures a
bit more and move from the gym to a nursery, where surviving hunger (and having children) does the selecting; then the
hall of fame as usual"). **The AI-LLM's numbers, vetoable** (card HU4-i):

- **World:** `hu2_ladder.world_rules`: the play world at --dims (o2_check.rules, no posts), hunting and eat_pack on,
  wild food off and none at the start, hunger x1; creature kind A only, --creatures of them (default 3/4 of the hunter
  gym's step 4: `hu4_gym.stage_rules`, so prey within a strike's reach as the gym counts it; 12 in 2D, 65 in 4D).
  Births and the hall of fame's top-ups as in any world (`min_population` 30).
- **Start:** the gym's saved group (--pool), seeded as any nursery (`Config.brains_from`, `seed_brains`).
- **Selection:** the world's own. These hunters barely breed (the gym had births off: 0-2 births in 3,000 ticks in the
  ladder worlds, predictions.md "item HU4 step HU4d"), so it runs through the hall of fame's top-ups, which rank lives
  by their collapses (and children, if any): surviving hunger, as the plan says.
- **Saved:** each seed's world as a snapshot (`--save` + `-s<seed>`); its hall of fame is the pool a later check or
  nursery starts from (`hu2_ladder.py --pools`).

Prints, per quarter of the run: mean population, births, collapses and kills per 1,000 NPC-ticks, and the collapse
causes over the whole run; --out keeps the same as JSON (a snapshot doesn't keep the stats history). NPC-ticks are
estimated from the population sampled at every log (every LOG_EVERY ticks), not counted tick by tick. Judge selection
from the first quarter at the floor (population 30): the first quarter holds the founders' die-off from 60.

    python scripts/hu4_nursery.py --dims 2 --pool snapshots/hu4-gym-2d-d --save snapshots/hu4-nursery-2d
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim.snapshot import save_snapshot  # noqa: E402
from hu2_ladder import LOG_EVERY, world_rules  # noqa: E402
from hu4_gym import stage_rules  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from pg_gym import refuse_existing  # noqa: E402
from sweep import Run  # noqa: E402

THIN = 0.75             # the nursery's creatures: this x the gym's step 4 ("thin the creatures a bit more")
SEED0 = 100             # nursery seeds start here, apart from the ladder's (0, 1, 2)


def default_creatures(dims: int) -> int:
    step4 = int(stage_rules(dims, 1.0, 4, {})["creature_counts"].split("+")[0])
    return max(1, round(THIN * step4))


def quarters(history: list[dict], ticks: int) -> list[dict]:
    """Per quarter of the run: mean population and the counts per 1,000 NPC-ticks."""
    out = []
    for q in range(4):
        lo, hi = q * ticks // 4, (q + 1) * ticks // 4
        rows = [h for h in history if lo < h["tick"] <= hi]
        npc_ticks = sum(h.get("population", 0) for h in rows) * LOG_EVERY
        per = lambda k: 1000.0 * sum(h.get(k, 0) for h in rows) / npc_ticks if npc_ticks else float("nan")  # noqa: E731
        out.append({"quarter": q + 1, "pop": npc_ticks / max(hi - lo, 1), "births": per("births"),
                    "collapses": per("collapses"), "kills": per("kills"), "spawns": per("spawns")})
    return out


def nurse(task: tuple) -> dict:
    rules, pool, seed, ticks, save = task
    r = Run({**rules, "brains_from": str(ROOT / pool)}, seed, ticks, 0.5, LOG_EVERY)
    for _ in range(ticks):
        r.before_tick()
        r.sim.step()
        r.after_tick()
    path = save_snapshot(r.sim, ROOT / f"{save}-s{seed}")
    causes: dict = {}
    for h in r.sim.stats.history:
        for k, v in h.items():
            if k.startswith("collapse_") and v:
                causes[k[len("collapse_"):]] = causes.get(k[len("collapse_"):], 0) + v
    return {"seed": seed, "saved": str(path), "quarters": quarters(r.sim.stats.history, ticks), "causes": causes}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--pool", required=True)
    ap.add_argument("--creatures", type=int, default=None, help="kind A creatures (default: 3/4 of the gym's step 4)")
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--ticks", type=int, default=20_000)
    ap.add_argument("--save", required=True, help="snapshot folder prefix; each seed adds -s<seed>")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--out", default=None, help="JSON of the settings and every seed's quarters and causes")
    a = ap.parse_args()
    seeds = [SEED0 + i for i in range(a.seeds)]
    for s in seeds:
        refuse_existing(ap, f"{a.save}-s{s}")
    n = a.creatures or default_creatures(a.dims)
    rules = world_rules({"dims": a.dims, "hunger": 1.0, "creatures": f"{n}+0", "food": 0.0})
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        results = list(ex.map(nurse, [(rules, a.pool, s, a.ticks, a.save) for s in seeds]))
    if a.out:
        out = ROOT / a.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"settings": vars(a), "creatures": n, "rules": rules, "seeds": results}, default=float))
    print(f"HU4 nursery, {a.dims}D, {n} creatures, from {a.pool}, {a.ticks} ticks a seed; per 1,000 NPC-ticks")
    for res in results:
        print(f"seed {res['seed']} -> {res['saved']}; collapse causes {res['causes']}")
        for q in res["quarters"]:
            print(f"  quarter {q['quarter']}: population {q['pop']:.1f} births {q['births']:.3f} collapses "
                  f"{q['collapses']:.2f} kills {q['kills']:.2f} top-ups {q['spawns']:.2f}")


if __name__ == "__main__":
    main()
