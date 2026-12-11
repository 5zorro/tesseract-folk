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
the world (e.g. `reaction_queue=0`: no action queue). The creature-scent strength differs by dimension (in step 4 the
useful thresholds were ~0.15-0.2 in 2D and ~0.02 in 4D), so pass --thresholds per dimension. The output JSON keeps the
world's creature counts beside the settings.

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
from sim.simulation import Simulation  # noqa: E402
from hu4_gym import food_per_tick, measure as gym_measure, stage_rules, totals  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race_loop import scenario_seeds  # noqa: E402

POOP_ABOVE = 0.8        # share of bowel_capacity


class Hunter:
    """One scripted hunter kind (the docstring): 'oracle', 'sense' (with a threshold) or 'blind'."""

    def __init__(self, kind: str, threshold: float = 0.5):
        self.kind, self.threshold = kind, threshold
        self._cache: dict = {}            # per world: (action index, sense layout); per tick: the creatures' cells

    def decide(self, sim, npc, obs: np.ndarray) -> int:
        cfg = sim.cfg
        key = id(sim)
        if key not in self._cache:
            self._cache[key] = ({n: i for i, n in enumerate(sim.actions)}, sim.sense_layout(), None, None)
        A, L, tick, cells = self._cache[key]
        if self.kind == "oracle" and tick != sim.tick:
            cells = np.array([c.cell for c in sim.creatures], dtype=int).reshape(-1, cfg.dims)
            self._cache[key] = (A, L, sim.tick, cells)
        if float(npc.bowel) > POOP_ABOVE * cfg.bowel_capacity:
            return A["poop"]
        if float(np.asarray(npc.inventory).sum()) > 1e-9:
            return A["eat_pack"]
        pos = tuple(int(v) for v in npc.pos)
        if self.kind == "oracle":
            if len(cells):
                deltas = (cells - np.asarray(pos) + cfg.size // 2) % cfg.size - cfg.size // 2   # wrapped_delta, all at once
                dist = np.abs(deltas).sum(axis=1)
                if dist.min() <= 1:                         # its cell or a face neighbour: creatures.strike's reach
                    return A["strike"]
                d = deltas[int(np.argmin(dist))]            # the nearest (the first in creature order on a tie)
                axis = int(np.argmax(np.abs(d)))
                return A[f"move{'+' if d[axis] > 0 else '-'}{axis}"]
            return A["stay"]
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
    """One hunter kind on the scenarios: hu4_gym.measure with the hunter deciding for every NPC."""
    kind, threshold, brain, rules, seeds, ticks, founders = task
    return gym_measure((label(kind, threshold), brain, rules, seeds, ticks, founders, Hunter(kind, threshold)))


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
    out = {"settings": vars(a), "creature_counts": rules["creature_counts"], "upkeep": upkeep, "rows": rows}
    path = ROOT / a.out
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, default=float))
    print(f"HU4 probe, {a.dims}D, step {a.stage}, {a.scenarios} scenarios x {a.ticks} ticks x {a.founders} hunters; "
          f"creatures {rules['creature_counts']}; net food per 1,000 NPC-ticks (eaten minus strike effort); upkeep {upkeep:.2f}")
    for name in dict.fromkeys(r["key"] for r in rows):
        t = totals([r for r in rows if r["key"] == name])
        print(f"  {name:10s} net {t['score']:7.2f} ({t['score'] / upkeep:5.2f} of upkeep) eaten/1k {t['eaten_k']:6.2f} "
              f"kills/1k {t['kills_k']:6.2f} strikes/1k {t['strikes_k']:6.1f} refused/1k {t['refused_k']:6.1f} "
              f"collapses/1k {t['collapses_k']:5.2f}")


if __name__ == "__main__":
    main()
