"""Would compost holes raise K if they were used? (relay item I, 2026-11-28.) A
hand-built digger on top of the brains: whenever a brain picks `poop` on a cell
with no open hole, it digs there instead, and on its next decision it poops (into
the hole). Every other choice stays the brain's, including its own digs. The poop
lands in the pool instead when the dig was refused (within the city radius of a
post, or a hole already there) or the NPC collapsed (and moved) in between, and
accidents are never buried: so it buries ~97% of poops in a density world without
posts, but only 29-58% in the potty run's worlds (plan-occupations, "Potty pain"). A probe,
not a rule: this is a controller in a script, not a world rule (AGENT_CONVENTIONS
rule 6), and holes stay off by default.

Runs `density_ladder.py` with the digger patched into every worker, so the
ladder's own options and report apply (it needs `--set compost_holes=true`):

    python scripts/probe_digger.py --dims 3 4 --seeds 3 --ticks 20000 --skip persist-n101-r35 \\
        --floor 0 --lever initial_npcs --values 5 15 45 135 405 --series \\
        --set compost_holes=true --csv runs/relay-I/digger.json
    python scripts/probe_digger.py --smoke     # one 4D world: holes dug and poops buried
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim.simulation import Batch  # noqa: E402

_decide = Batch.decide_all
_pending: set = set()                  # (batch, world, NPC id) that dug last decision: poop next


def digging(self, order: np.ndarray) -> np.ndarray:
    acts = _decide(self, order)
    idx = {a: i for i, a in enumerate(self.sims[0].actions)}
    poop, dig = idx.get("poop"), idx.get("dig")
    if poop is None or dig is None:
        raise ValueError("probe_digger needs compost_holes=true (no 'dig' action)")
    P = self.pop
    for i, slot in enumerate(order.tolist()):
        if not P.alive[slot]:
            continue
        key = (id(self), int(P.world[slot]), int(P.id[slot]))     # id(self): no stale keys from an earlier batch
        if key in _pending:
            _pending.discard(key)
            acts[i] = poop
        elif acts[i] == poop and tuple(int(v) for v in P.pos[slot]) not in self.sims[int(P.world[slot])].holes:
            acts[i] = dig
            _pending.add(key)
    return acts


if os.environ.get("PROBE_DIGGER") == "1":          # set by main, inherited by the ladder's workers
    Batch.decide_all = digging


def smoke() -> None:
    from sim import Config, Simulation
    from sim.nursery import load_brain_pool, seed_brains
    from density_ladder import LADDER, ROOT, overrides
    import argparse
    from sweep import RESEARCH_DEFAULTS
    opts = argparse.Namespace(patches=1, floor=0, cap=4000, founders=135, extra={"compost_holes": True})
    cfg = Config(**{**overrides(4, 6, opts), **RESEARCH_DEFAULTS, "seed": 0})
    sim = Simulation(cfg)
    seed_brains(sim, load_brain_pool(ROOT / LADDER[4][3][0]))
    for _ in range(2000):
        sim.batch.step()
    keys = ("holes_dug", "holes_refused", "holes_expired", "hole_poops", "poops")
    print({k: sum(h.get(k, 0) for h in sim.stats.history) + sim.stats.window.get(k, 0) for k in keys},
          "population", len(sim.npcs))


if __name__ == "__main__":
    if "--no-digger" not in sys.argv:          # --smoke --no-digger: the brains' own digs only
        os.environ["PROBE_DIGGER"] = "1"
        Batch.decide_all = digging
    if "--smoke" in sys.argv:
        smoke()
    else:
        import density_ladder
        density_ladder.main()
