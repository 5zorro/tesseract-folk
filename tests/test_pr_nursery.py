"""Step 3b's nursery script (relay item PR; scripts/pr_nursery.py): its window rows and the rate it reports.
No snapshots needed: a tiny pool is built here."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import pr_nursery  # noqa: E402


def test_rows_cover_every_window_and_rate_is_per_thousand_npc_ticks(monkeypatch):
    from sim import Config, Simulation
    probe = Simulation(Config(**{**pr_nursery.world_rules(2, 5, {}), "initial_npcs": 1}))
    monkeypatch.setattr(pr_nursery, "load_brain_pool", lambda path: [{"brain": probe.npcs[0].brain, "merit": 0.0, "generation": 0}])
    rules = {**pr_nursery.world_rules(2, 5, {"n_shrines": 2, "secret_interval": 50}), "initial_npcs": 8,
             "min_population": 4}
    run = pr_nursery.one(("x", "unused", 1, rules, 30, 10))
    assert [r["tick"] for r in run["rows"]] == [10, 20, 30]
    assert all(r["npc_ticks"] > 0 and set(pr_nursery.COUNTS) <= set(r) for r in run["rows"])
    rows = [{"tick": 10, "npc_ticks": 2000, "prayers_answered": 4}, {"tick": 20, "npc_ticks": 1000, "prayers_answered": 5}]
    assert pr_nursery.rate([{"rows": rows}], "prayers_answered", 0, 20) == 3.0     # 9 per 3,000 NPC-ticks
    assert pr_nursery.rate([{"rows": rows}], "prayers_answered", 10, 20) == 5.0
