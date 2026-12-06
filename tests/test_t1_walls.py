"""scripts/t1_walls.py (relay items T1c, E1): the founders' own counts sit inside the world's."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import t1_walls  # noqa: E402
from sim import Config, Simulation  # noqa: E402
from sim.snapshot import save_snapshot  # noqa: E402


def test_founder_counts_are_part_of_the_world_counts(tmp_path):
    pool = tmp_path / "pool"
    save_snapshot(Simulation(Config(seed=3, dims=2, size=8, initial_npcs=4)), pool)
    row = t1_walls.one((str(pool), 0, "rooms", 0, 300, 6.0, 6))   # hunger x6: collapses happen
    assert 0 < row["founder_ticks"] < row["npc_ticks"]
    assert 0 < row["founder_collapses"] < row["collapses"]
    rows = [row, dict(row, founder_ticks=row["npc_ticks"], founder_collapses=row["collapses"])]
    assert "n/a" not in t1_walls.report(rows)
    old = {k: v for k, v in row.items() if not k.startswith("founder")}   # rows saved before item E1
    assert "n/a" in t1_walls.report([old])
