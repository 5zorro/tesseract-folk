"""Relay item WS step WS2 (plan-wall-sense, archived: RELATIONSHIPS "Archived plans"): forager nurseries in the rooms world, with and without the
wall sense. **The AI-LLM's design, vetoable** (the plan's WS2 section):

- **World:** the M2 forager world (`ws2_walls.forager_world`: no posts, wild food) with `walls=rooms`, the nursery
  rules (`ladder.NURSERY_RULES`: collapse_age_penalty 600) and breeding on (5zorro: "breeding left on"), so a brain
  that wastes moves on walls reaches food later, collapses more and breeds less, and the hall of fame (fitness:
  children x 500 + lifetime - collapses x 100) ranks it lower.
- **Arms:** `wall_sight` per --sights value (e.g. 4 and 0, the blind control), on the same nursery seeds.
- **Rounds:** each seed's line is chained: round 1 starts from --pool (seeded as any nursery, `seed_brains`, the
  rays widened at zero weight), round r from the same seed's round r - 1 snapshot.
- **Saved:** `<save>-w<sight>-r<round>-s<seed>`; measure the halls with `ws2_walls.py` in fresh worlds.

Prints per arm, round and seed: the quarters (population, births, collapses, top-ups per 1,000 NPC-ticks; NPC-ticks
estimated from the population at each log, as `hu4_nursery.quarters`) and collapse causes.

    python scripts/ws2_nursery.py --dims 2 --pool <forager nursery> --sights 4 0 --rounds 3 --save snapshots/ws2-2d
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from hu4_nursery import nurse  # noqa: E402
from ladder import NURSERY_RULES  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from pg_gym import refuse_existing  # noqa: E402
from ws2_walls import forager_world  # noqa: E402

SEED0 = 100             # nursery seeds; ws2_walls' measuring worlds use --seed-base apart from these


def name(save: str, sight: int, rnd: int) -> str:
    """A round's snapshot prefix (nurse adds -s<seed>)."""
    return f"{save}-w{sight}-r{rnd}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--pool", required=True)
    ap.add_argument("--sights", type=int, nargs="+", default=[4, 0])
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--seed0", type=int, default=SEED0, help="the first nursery seed (more lineages: start past the "
                    "seeds already run)")
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--first-round", type=int, default=1, help="continue a chain: start from round N - 1's saves")
    ap.add_argument("--ticks", type=int, default=20_000)
    ap.add_argument("--set", default="", metavar="K=V,...", help="Config overrides for every nursery")
    ap.add_argument("--save", required=True, help="snapshot prefix; adds -w<sight>-r<round>-s<seed>")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--out", required=True, help="JSON of the settings and every nursery's quarters and causes")
    a = ap.parse_args()
    from sim.config import parse_overrides
    extra = parse_overrides(a.set)
    seeds = [a.seed0 + i for i in range(a.seeds)]
    rounds = range(a.first_round, a.first_round + a.rounds)
    for w in a.sights:
        for r in rounds:
            for s in seeds:
                refuse_existing(ap, f"{name(a.save, w, r)}-s{s}")
    out = ROOT / a.out
    results = json.loads(out.read_text())["nurseries"] if out.exists() else []
    for r in rounds:
        tasks = []
        for w in a.sights:
            rules = forager_world(a.dims, "rooms", w, {**NURSERY_RULES, **extra})
            for s in seeds:
                pool = a.pool if r == 1 else f"{name(a.save, w, r - 1)}-s{s}"
                tasks.append((rules, pool, s, a.ticks, name(a.save, w, r)))
        with ProcessPoolExecutor(max_workers=a.jobs) as ex:
            done = list(ex.map(nurse, tasks))
        for (rules, pool, s, _, _), res in zip(tasks, done):
            results.append({"sight": rules["wall_sight"], "round": r, "from": pool, "call": vars(a), **res})
            print(f"{a.dims}D sight {rules['wall_sight']} round {r} seed {s} -> {res['saved']}; "
                  f"causes {res['causes']}")
            for q in res["quarters"]:
                print(f"  quarter {q['quarter']}: population {q['pop']:.1f} births {q['births']:.3f} "
                      f"collapses {q['collapses']:.2f} top-ups {q['spawns']:.2f}")
        out.parent.mkdir(parents=True, exist_ok=True)
        # "settings" is the last call's; each row's "call" keeps its own (--out gathers several calls' rows)
        out.write_text(json.dumps({"settings": vars(a), "nurseries": results}, default=float))
        sys.stdout.flush()


if __name__ == "__main__":
    main()
