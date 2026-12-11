"""Relay item HU4 step HU4d, the hunter probe (the AI-LLM's design, a probe for the item in hand: rule R3): scripted
hunters in the hunter gym's worlds, scored as the gym scores brains (`hu4_gym.totals`: net food per 1,000 NPC-ticks,
food eaten minus the food every strike's effort burns). It says where the gym's limit sits (predictions.md "item HU4
step HU4d", slow thinking step 6):

- **oracle**: knows where every creature is (true positions, not senses). Strikes only with a creature in reach (its
  cell or a neighbour: `creatures.strike`'s reach), else walks one step toward the nearest creature (the largest
  axis of the wrapped difference). The best case the world allows a hunter with this body and these actions: if it
  can't eat its upkeep, the step's pass mark is out of reach for any brain.
- **sense T**: sees only the sense vector, as a brain does. Strikes when the creature-scent strength (the first
  creature sense, s / (s + scent_half)) is at least T, else walks up the scent gradient (the axis with the largest
  |gradient|); no gradient: a wander keyed on (id + tick), as `SenseController`. If it passes where brains don't, the
  senses carry enough and the limit is the search.
- **blind**: strikes every tick it isn't eating or pooping, and wanders as `sense` does with no gradient: the value of
  pure spam.

Every hunter eats its pack whenever it holds food (a bite a tick; eating past full grows the body, and the gym's
score counts every bite, so a hunter that waited until hungry would sit on its kill: the first version of this probe
ate only under 0.95 of a nutrient, and its 4D oracle reached 0.49 of the upkeep), and poops above 0.8 of its bowel
(as `SenseController`). The world is the gym's (`hu4_gym.stage_rules`, gym-only: no births, no top-ups), the training
scenarios, --founders NPCs, a random brain built for the world under the override (it decides nothing). --set changes
the world (e.g. `reaction_queue=0`: no action queue).

    python scripts/hu4_probe.py --dims 2 --out runs/relay-HU4/probe-2d.json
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
from sim.simulation import Batch, Simulation  # noqa: E402
from sim.world import wrapped_delta  # noqa: E402
from hu4_gym import COUNTS, food_per_tick, stage_rules, totals  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race import clonal_world  # noqa: E402
from o2_race_loop import scenario_seeds  # noqa: E402
from o2_step0 import Intake  # noqa: E402

POOP_ABOVE = 0.8        # share of bowel_capacity


class Hunter:
    """One scripted hunter kind (the docstring): 'oracle', 'sense' (with a threshold) or 'blind'."""

    def __init__(self, kind: str, threshold: float = 0.5):
        self.kind, self.threshold = kind, threshold

    def decide(self, sim, npc, obs: np.ndarray) -> int:
        cfg, A, L = sim.cfg, {n: i for i, n in enumerate(sim.actions)}, sim.sense_layout()
        if float(npc.bowel) > POOP_ABOVE * cfg.bowel_capacity:
            return A["poop"]
        if float(np.asarray(npc.inventory).sum()) > 1e-9:
            return A["eat_pack"]
        pos = tuple(int(v) for v in npc.pos)
        if self.kind == "oracle":
            reach = {pos, *sim.world.adjacent(pos)}
            if any(c.cell in reach for c in sim.creatures):
                return A["strike"]
            if sim.creatures:
                deltas = [wrapped_delta(pos, c.cell, cfg.size) for c in sim.creatures]
                d = min(deltas, key=lambda v: (int(np.abs(v).sum()), tuple(v)))
                axis = int(np.argmax(np.abs(d)))
                if d[axis]:
                    return A[f"move{'+' if d[axis] > 0 else '-'}{axis}"]
            return A["stay"] if "stay" in A else A["poop"]
        c = obs[L["creatures"]]
        strength, grad = float(c[0]), c[1:1 + cfg.dims]
        if self.kind == "blind" or strength >= self.threshold:
            return A["strike"]
        if self.kind == "sense" and np.any(np.abs(grad) > 1e-9):
            axis = int(np.argmax(np.abs(grad)))
            return A[f"move{'+' if grad[axis] > 0 else '-'}{axis}"]
        axis = (int(npc.id) + sim.tick) % cfg.dims
        return A[f"move+{axis}"]


def label(kind: str, threshold: float) -> str:
    return f"sense {threshold:g}" if kind == "sense" else kind


def measure(task: tuple) -> list[dict]:
    """One hunter kind on the scenarios (hu4_gym.measure's loop, every NPC overridden)."""
    kind, threshold, brain, rules, seeds, ticks, founders = task
    sims = [clonal_world(rules, seed, founders, brain, log_every=10**9) for seed in seeds]
    hunter = Hunter(kind, threshold)
    for s in sims:
        s.overrides = {n.id: hunter for n in s.npcs}
    intakes = [Intake(s, 0) for s in sims]
    batch = Batch(sims)
    for _ in range(ticks):
        batch.step()
        for i in intakes:
            i.after_tick()
    rows = [{"key": label(kind, threshold), "seed": seed, "eaten": i.eaten, "npc_ticks": i.npc_ticks,
             **{c: int(s.stats.window.get(c, 0)) for c in COUNTS}}
            for seed, s, i in zip(seeds, sims, intakes)]
    for r, s in zip(rows, sims):
        r["effort"] = (r["strikes"] + r["strikes_refused"]) * s.cfg.attack_effort * food_per_tick(s)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--stage", type=int, default=4)
    ap.add_argument("--thresholds", type=float, nargs="+", default=[0.2, 0.4, 0.6, 0.8])
    ap.add_argument("--scenarios", type=int, default=16)
    ap.add_argument("--ticks", type=int, default=300)
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--set", default="", help="extra rules (e.g. reaction_queue=0)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rules = stage_rules(a.dims, 1.0, a.stage, parse_overrides(a.set) if a.set else {})
    upkeep_sim = Simulation(Config(**{**rules, "initial_npcs": 1}))
    brain = upkeep_sim.npcs[0].brain           # under the override it decides nothing; built for this world's senses
    seeds = scenario_seeds(0, a.scenarios)
    kinds = [("oracle", 0.0), ("blind", 0.0)] + [("sense", t) for t in a.thresholds]
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        tasks = [(k, t, brain, rules, [s], a.ticks, a.founders) for k, t in kinds for s in seeds]
        rows = [r for part in ex.map(measure, tasks) for r in part]
    upkeep = 1000.0 * food_per_tick(upkeep_sim)
    out = {"settings": vars(a), "upkeep": upkeep, "rows": rows}
    path = ROOT / a.out
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, default=float))
    print(f"HU4 probe, {a.dims}D, step {a.stage}, {a.scenarios} scenarios x {a.ticks} ticks x {a.founders} hunters; "
          f"net food per 1,000 NPC-ticks (eaten minus strike effort); upkeep {upkeep:.2f}")
    for name in dict.fromkeys(r["key"] for r in rows):
        t = totals([r for r in rows if r["key"] == name])
        print(f"  {name:10s} net {t['score']:7.2f} ({t['score'] / upkeep:5.2f} of upkeep) eaten/1k {t['eaten_k']:6.2f} "
              f"kills/1k {t['kills_k']:6.2f} strikes/1k {t['strikes_k']:6.1f} refused/1k {t['refused_k']:6.1f} "
              f"collapses/1k {t['collapses_k']:5.2f}")


if __name__ == "__main__":
    main()
