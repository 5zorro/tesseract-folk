"""The live viewer (scripts/view.py, relay item V1) and the race helper it shares
(o2_race.clonal_world): it builds the measured worlds, runs headless, and only reads."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

pytest.importorskip("pygame")

import o5b_calibrate  # noqa: E402
import view  # noqa: E402
import z_calibrate  # noqa: E402
from o2_race import clonal_world  # noqa: E402
from sim import Config, Simulation  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from sim.snapshot import save_snapshot  # noqa: E402


@pytest.fixture(autouse=True)
def headless(monkeypatch):
    """No window: pygame's dummy video driver, for these tests only."""
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")


def pool(tmp_path, dims: int) -> Path:
    """A tiny brain pool: a fresh world's random brains."""
    path = tmp_path / f"pool-{dims}d"
    save_snapshot(Simulation(Config(seed=3, dims=dims, size=8, initial_npcs=4)), path)
    return path


def test_clonal_world_every_founder_runs_the_brain(tmp_path):
    d = o5b_calibrate.parser().parse_args([])
    d.wage = d.base_wage
    rules = z_calibrate.world(2, d, 0.3)
    brain = load_brain_pool(pool(tmp_path, 2))[0]["brain"]
    sim = clonal_world(rules, 5, 6, brain)
    assert len(sim.npcs) == 6 and sim.cfg.collapse_age_penalty == 0
    first = sim.npcs[0].brain
    assert all(np.array_equal(n.brain.w1, first.w1) for n in sim.npcs)


@pytest.mark.parametrize("world,dims", [("zero-food", 2), ("sandbox", 2), ("sandbox", 4), ("plain", 2)])
def test_viewer_runs_headless(tmp_path, world, dims):
    shot = tmp_path / "frame.png"
    sim, rec = view.main(["--world", world, "--dims", str(dims), "--pool", str(pool(tmp_path, dims)),
                          "--founders", "6", "--frames", "3", "--speed", "4", "--shot", str(shot)])
    assert shot.stat().st_size > 0
    assert sim.tick == 12
    for n in sim.npcs:
        acts = rec.last(n.id)
        assert acts and all(a in sim.actions for a in acts)
        assert rec.state(n) in view.COLOURS


def test_recorder_only_reads(tmp_path):
    """A world watched by the recorder ends exactly where an unwatched one does."""
    a = view.parse(["--world", "sandbox", "--pool", str(pool(tmp_path, 2)), "--founders", "6"])
    watched, plain = view.build(a), view.build(a)
    view.Recorder(watched)
    for _ in range(40):
        watched.step()
        plain.step()
    pos = lambda s: sorted((n.id, tuple(n.pos), round(n.health, 12)) for n in s.npcs)  # noqa: E731
    assert pos(watched) == pos(plain)


def test_slice_wraps_and_projects():
    s = view.Slice(4, 10)
    s.fixed = [0, 0, 9, 0]
    assert s.axes == (0, 1) and s.project
    assert s.offset((3, 4, 0, 1)) == 2          # axis 2: 0 vs 9 wraps to 1; axis 3: 1
    field = np.arange(10 ** 4, dtype=float).reshape((10,) * 4)
    assert np.allclose(s.flat(field), field.mean(axis=(2, 3)))
    s.project = False
    assert np.array_equal(s.flat(field), field[:, :, 9, 0])
    assert not s.shown((3, 4, 0, 1)) and s.shown((3, 4, 9, 0))
    with pytest.raises(ValueError):
        view.Slice(1, 10)


def test_shift_helper_matches_the_rule(tmp_path):
    a = view.parse(["--world", "sandbox", "--pool", str(pool(tmp_path, 2)), "--founders", "6"])
    sim = view.build(a)
    cfg = sim.cfg
    for tick in range(0, 2 * cfg.day_length, 7):
        sim.tick = tick
        for k, (_cell, start) in enumerate(sim.posts):
            assert view.shift_on(sim, k) == ((tick - start) % cfg.day_length < cfg.shift_length)


def test_pick_finds_the_clicked_npc(tmp_path):
    a = view.parse(["--world", "zero-food", "--pool", str(pool(tmp_path, 2)), "--founders", "6"])
    sim = view.build(a)
    s, cell = view.Slice(2, sim.cfg.size), 10
    n = sim.npcs[2]
    x, y = s.plane(n.pos)
    picked = view.pick(sim, s, cell, (x * cell + 5, y * cell + 5))
    assert picked is not None and tuple(next(m for m in sim.npcs if m.id == picked).pos) == tuple(n.pos)


def test_a_pool_from_other_dims_is_refused(tmp_path):
    a = view.parse(["--world", "zero-food", "--dims", "4", "--pool", str(pool(tmp_path, 2)), "--founders", "4"])
    with pytest.raises(SystemExit, match="don.t fit a 4D zero-food world"):
        view.build(a)
