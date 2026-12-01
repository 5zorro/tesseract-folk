"""The live viewer (scripts/view.py, relay item V1) and the race helper it shares
(o2_race.clonal_world): it builds the measured worlds, runs headless, and only reads."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

pytest.importorskip("pygame")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import o5b_calibrate  # noqa: E402
import view  # noqa: E402
import z_calibrate  # noqa: E402
from o2_race import clonal_world  # noqa: E402
from sim import Config, Simulation  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from sim.snapshot import save_snapshot  # noqa: E402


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
