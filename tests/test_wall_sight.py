"""Wall sight (relay item WS; Config.wall_sight, sim/sight.py): one ray per axis direction, each the nearness of
the first wall within range, last in the sense vector, off by default."""
import numpy as np
import pytest

from sim import Config, Simulation, sight
from sim.nursery import seed_brains
from sim.reference import ReferenceSimulation
from sim.snapshot import load_snapshot, save_snapshot

ENGINES = [Simulation, ReferenceSimulation]
BASE = dict(size=12, initial_npcs=1, min_population=0, seed=5, walls="border")


def rays(sim, npc):
    """The sense's values (last in the vector)."""
    return sim.sense(npc, sim._spatial_index())[-sight.inputs(sim.cfg):]


def place(npc, cell):
    npc.pos = tuple(cell)


def test_off_by_default_last_and_checked():
    plain = Simulation(Config(**BASE))
    on = Simulation(Config(**BASE, wall_sight=4))
    assert Config().wall_sight == 0 and "wall_rays" not in plain.sense_layout()
    assert on.n_inputs == plain.n_inputs + 4
    assert on.sense_layout()["wall_rays"] == slice(on.n_inputs - 4, on.n_inputs)   # last: old brains widen
    for bad in (-1, 2.5, True, None, [1], 12):         # 12: not under size
        with pytest.raises(ValueError, match="wall_sight"):
            Simulation(Config(**BASE, wall_sight=bad))


def test_rays_measure_the_first_wall_in_adjacent_order():
    """A hand-built 2D wall array, size 12, walls at coordinate 0 and 11 (not the "border" pattern, which is 0 only).
    From (3, 9), range 4: +axis 0 sees nothing within 4 (wall
    at 11 is 8 away), -axis 0 the wall 3 away, +axis 1 the wall 2 away, -axis 1 nothing (9 away)."""
    wall = np.zeros((12, 12), dtype=bool)
    wall[0, :] = wall[-1, :] = wall[:, 0] = wall[:, -1] = True
    got = sight.rays(wall, 12, (3, 9), 4)
    assert np.allclose(got, [0.0, (5 - 3) / 4, (5 - 2) / 4, 0.0])
    assert np.allclose(sight.rays(wall, 12, (1, 1), 4), [0.0, 1.0, 0.0, 1.0])     # next to a wall: 1.0
    assert not sight.rays(None, 12, (3, 9), 4).any()                                 # no walls: zeros


def test_a_ray_stops_at_the_first_wall_and_wraps_without_a_border():
    wall = np.zeros((10,), dtype=bool)
    wall[[2, 4]] = True
    assert np.allclose(sight.rays(wall, 10, (6,), 5), [0.0, (6 - 2) / 5])   # +: 7..1 open; -: 5, then 4
    wall = np.zeros((10,), dtype=bool)
    wall[1] = True                                       # from 8 going + wraps 9, 0, 1: 3 cells
    assert np.allclose(sight.rays(wall, 10, (8,), 3), [(4 - 3) / 3, 0.0])


@pytest.mark.parametrize("dims", [2, 4])
@pytest.mark.parametrize("engine", ENGINES)
def test_both_engines_feed_the_brain_the_rays(engine, dims):
    size = 12 if dims == 2 else 6
    sim = engine(Config(**{**BASE, "dims": dims, "size": size}, wall_sight=3))
    npc = sim.npcs[0]
    cell = (1,) + (size // 2,) * (dims - 1)              # next to the border along -axis 0 only
    place(npc, cell)
    want = sight.rays(sim.world.wall, size, cell, 3)
    assert want[1] == 1.0 and np.allclose(rays(sim, npc), want)


def test_without_walls_it_reads_zeros():
    sim = Simulation(Config(**{**BASE, "walls": ""}, wall_sight=3))
    assert not rays(sim, sim.npcs[0]).any()


def test_old_brains_widen_at_zero_weight_and_act_as_before():
    old_sim = Simulation(Config(**BASE))
    new_sim = Simulation(Config(**BASE, wall_sight=3))
    old = old_sim.npcs[0].brain
    seed_brains(new_sim, [{"fitness": 1.0, "generation": 0, "rate": 0.0, "lineage": 0.0, "brain": old}])
    got = new_sim.npcs[0].brain
    got.check(*new_sim.brain_spec())
    assert np.array_equal(got.w1[:, :-4], old.w1) and not got.w1[:, -4:].any()
    x = np.random.default_rng(2).normal(size=new_sim.n_inputs)
    assert np.allclose(got.forward(x), old.forward(x[:-4]))


def test_survives_a_snapshot(tmp_path):
    sim = Simulation(Config(**BASE, wall_sight=5))
    sim.run(3)
    save_snapshot(sim, tmp_path / "s")
    back = load_snapshot(tmp_path / "s")
    assert back.cfg.wall_sight == 5
    assert np.allclose(rays(back, back.npcs[0]), rays(sim, sim.npcs[0]))
