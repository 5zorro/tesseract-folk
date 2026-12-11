"""scripts/ws2_walls.py and scripts/ws2_nursery.py (relay item WS step WS2): the counts add up, the move counter is
removed after a world, and the nursery chains its rounds."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import ws2_walls  # noqa: E402
from sim import Config, Simulation  # noqa: E402
from sim.simulation import Batch  # noqa: E402
from sim.snapshot import save_snapshot  # noqa: E402

HUNGRY = {"metabolism_rate": 0.06, "nutrient_decay": 0.018}     # x6: collapses happen in a short run


def pool(tmp_path) -> str:
    path = tmp_path / "pool"
    save_snapshot(Simulation(Config(seed=3, dims=2, size=8, initial_npcs=4)), path)
    return str(path)


def test_counts_add_up_and_the_counter_is_removed(tmp_path):
    queued = Batch.queued
    row = ws2_walls.one((pool(tmp_path), 0, 2, "rooms", 4, 0, 300, 20, HUNGRY))
    assert Batch.queued is queued
    assert row["sight"] == 4 and 0 < row["blocked"] < row["moves"] <= row["npc_ticks"]
    assert 0 < row["founder_collapses"] <= row["collapses"] == sum(row["causes"].values())
    assert 0 < row["founder_ticks"] <= row["npc_ticks"]
    open_row = ws2_walls.one((pool(tmp_path), 0, 2, "", 0, 0, 100, 20, HUNGRY))
    assert open_row["blocked"] == 0 and open_row["moves"] > 0


def test_report_has_every_arm_and_the_price_check(tmp_path):
    rows = [ws2_walls.one((pool(tmp_path), 0, 2, w, s, seed, 60, 20, HUNGRY))
            for w, s in (("", 0), ("rooms", 4)) for seed in (0, 1)]
    rows += [dict(r, entry=k) for k in (1, 2) for r in rows if r["walls"]]   # three entries for the link
    text = ws2_walls.report(rows)
    assert "none:0" in text and "rooms:4" in text and "Price check" in text and "Collapse causes" in text


def test_the_nursery_chains_rounds(tmp_path, monkeypatch, capsys):
    import ws2_nursery
    save, out = tmp_path / "ws2", tmp_path / "n.json"
    monkeypatch.setattr(sys, "argv", ["ws2_nursery.py", "--pool", pool(tmp_path), "--sights", "2", "--seeds", "1",
                                      "--rounds", "2", "--ticks", "30", "--jobs", "1", "--save", str(save),
                                      "--out", str(out)])
    ws2_nursery.main()
    rows = json.loads(out.read_text())["nurseries"]
    assert [(r["round"], r["sight"]) for r in rows] == [(1, 2), (2, 2)]
    assert rows[1]["from"] == f"{save}-w2-r1-s100" and Path(rows[1]["saved"]).exists()


def test_summary_gives_a_line_per_hall_and_a_mean_per_sight(tmp_path):
    rows = [ws2_walls.one((pool(tmp_path), 0, 2, w, s, 0, 60, 20, HUNGRY)) for w in ("", "rooms") for s in (0,)]
    paths = []
    for k in range(2):
        p = tmp_path / f"hall{k}.json"
        p.write_text(json.dumps({"rows": rows}))
        paths.append(str(p))
    text = ws2_walls.summary(paths)
    assert "hall0" in text and "hall1" in text and "mean of 2 halls" in text


def test_zeroed_rays_change_nothing_for_a_zero_weight_pool(tmp_path):
    # An old pool's rays are already zero weight: zeroing them is the intact run, exactly (same world, same cells).
    task = (pool(tmp_path), 0, 2, "rooms", 4, 0, 200, 20, HUNGRY)
    intact, zeroed = ws2_walls.one(task), ws2_walls.one((*task, True))
    assert zeroed["zeroed"] and not intact["zeroed"]
    assert {k: v for k, v in zeroed.items() if k != "zeroed"} == {k: v for k, v in intact.items() if k != "zeroed"}


def test_zeroed_rays_reach_the_running_brains(tmp_path):
    # Random brains drawn with the rays on weight them: zeroing them changes what the founders do.
    path = tmp_path / "sighted"
    save_snapshot(Simulation(Config(seed=3, dims=2, size=8, initial_npcs=4, walls="rooms", wall_sight=4)), path)
    task = (str(path), 0, 2, "rooms", 4, 0, 200, 20, HUNGRY)
    intact, zeroed = ws2_walls.one(task), ws2_walls.one((*task, True))
    assert (intact["moves"], intact["blocked"], intact["eats"]) != (zeroed["moves"], zeroed["blocked"], zeroed["eats"])


def test_ablation_pairs_intact_and_zeroed(tmp_path):
    path = tmp_path / "sighted"
    save_snapshot(Simulation(Config(seed=3, dims=2, size=8, initial_npcs=4, walls="rooms", wall_sight=4)), path)
    task = (str(path), 0, 2, "rooms", 4, 0, 100, 20, HUNGRY)
    p = tmp_path / "ablate.json"
    p.write_text(json.dumps({"rows": [ws2_walls.one(task), ws2_walls.one((*task, True))]}))
    text = ws2_walls.ablation([str(p), str(p)])
    assert text.count("ablate ") == 2 and "of 2 halls" in text


def test_guards_missing_arms_mixed_files_and_clashing_overrides(tmp_path):
    import pytest
    rooms = ws2_walls.one((pool(tmp_path), 0, 2, "rooms", 0, 0, 40, 20, HUNGRY))
    only_rooms = tmp_path / "rooms.json"
    only_rooms.write_text(json.dumps({"rows": [rooms]}))
    text = ws2_walls.summary([str(only_rooms)])
    assert "n/a" in text and "[none: 0 of 1 halls]" in text            # a missing arm is n/a, never 0.00
    mixed = tmp_path / "mixed.json"
    mixed.write_text(json.dumps({"rows": [rooms, dict(rooms, sight=4)]}))
    with pytest.raises(ValueError, match="one sight"):
        ws2_walls.summary([str(mixed)])
    with pytest.raises(ValueError, match="intact and zeroed"):
        ws2_walls.ablation([str(only_rooms)])                         # no zeroed rows to pair
    unpaired = tmp_path / "unpaired.json"
    unpaired.write_text(json.dumps({"rows": [rooms, dict(rooms, zeroed=True, seed=9)]}))
    with pytest.raises(ValueError, match="intact and zeroed"):
        ws2_walls.ablation([str(unpaired)])
    with pytest.raises(ValueError, match="arms set them"):
        ws2_walls.forager_world(2, "rooms", 4, {"wall_sight": 0})
