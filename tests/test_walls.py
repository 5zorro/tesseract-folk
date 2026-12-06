"""Walls (relay item T1, docs/plan-sidescroller.md rung 1; Config.walls): a wall cell can't be
entered and holds nothing, fields don't cross it, and mass stays exact. Both engines."""
import numpy as np
import pytest

from sim import Config, Simulation
from sim.reference import ReferenceSimulation
from sim import work
from sim.world import wall_mask, wrapped_delta

BUSY = dict(size=12, initial_npcs=30, min_population=24, max_population=60, seed=11, adult_age=60,
            old_age=250, reproduce_min_mass=1.0, mate_cooldown=30, hidden_units=6)
CASES = [dict(walls="border"),
         dict(walls="rooms", poop_diffusion=0.4, soil_diffusion=0.2, mate_sense=True),
         dict(dims=4, size=6, food_growth_rate=0.005, walls="rooms", poop_diffusion=0.4, soil_diffusion=0.2)]


def test_patterns():
    cfg = Config(size=8, walls="rooms")
    wall = wall_mask(cfg)
    assert wall[0].all() and wall[:, 0].all()                   # the border on both axes
    assert wall[4, 1] and not wall[4, 2]                        # the cross at size // 2, its doorway at size // 4
    assert wall_mask(Config(size=8)) is None
    w4 = wall_mask(Config(dims=4, size=5, walls="border"))
    assert w4.sum() == 5 ** 4 - 4 ** 4                          # every cell with a 0 coordinate
    with pytest.raises(ValueError, match="walls must be one of"):
        Simulation(Config(walls="maze"))
    with pytest.raises(ValueError, match="whole world"):
        wall_mask(Config(dims=1, size=2, walls="rooms"))     # the border and the cross take both cells


def test_a_wider_door():
    wide = wall_mask(Config(size=12, walls="rooms", wall_door_width=3))    # centred on size // 4 = 3
    assert [bool(v) for v in wide[6, :7]] == [True, True, False, False, False, True, True]
    assert (wall_mask(Config(size=12, walls="rooms", wall_door_width=1)) ==
            wall_mask(Config(size=12, walls="rooms"))).all()              # 1 = T1's pattern
    with pytest.raises(ValueError, match="wall_door_width"):
        wall_mask(Config(size=12, walls="rooms", wall_door_width=0))
    with pytest.raises(ValueError, match="too wide"):
        wall_mask(Config(size=12, walls="rooms", wall_door_width=7))    # past the border at size 12
    with pytest.raises(ValueError, match="wall_door_width"):
        wall_mask(Config(size=12, walls="border", wall_door_width=0))   # checked with any walls


def test_an_outhouse_with_every_neighbour_walled_sits_on_its_post():
    wall = np.ones((5, 5), bool)
    wall[2, 2] = False
    assert work.outhouse_cell((2, 2), 5, wall) == (2, 2)


@pytest.mark.parametrize("engine", [Simulation, ReferenceSimulation])
@pytest.mark.parametrize("extra", CASES)
def test_walls_hold_nothing_and_nobody_enters(engine, extra):
    sim = engine(Config(**{**BUSY, **extra}), log_every=10_000)   # one stats window: the counts add up
    wall = sim.world.wall
    start = sim.total_mass()
    for _ in range(300):
        sim.step()
        assert not any(wall[tuple(n.pos)] for n in sim.npcs), "an NPC stands in a wall"
    w = sim.world
    for field in (w.soil, w.poop, w.stink, w.pheromone):
        assert not field[wall].any()
    assert not w.food[:, wall].any() and not w.scent[:, wall].any() and not w.capacity[:, wall].any()
    assert abs(sim.total_mass() - start) < 1e-9 * start
    assert sim.stats.window.get("blocked_moves", 0) > 0
    assert all(not wall[s] for s in w.shrines)


@pytest.mark.parametrize("engine", [Simulation, ReferenceSimulation])
def test_a_move_into_a_wall_is_a_stay(engine):
    sim = engine(Config(**{**BUSY, "walls": "border"}))
    npc = sim.npcs[0]
    npc.pos = (1, 5)                                            # (0, 5) is the border
    before = sim.stats.window.get("blocked_moves", 0)
    sim._act(npc, sim.actions.index("move-0"), sim._spatial_index(), [])
    assert tuple(npc.pos) == (1, 5) and not npc.moved_last
    assert sim.stats.window.get("blocked_moves", 0) == before + 1
    sim._act(npc, sim.actions.index("move+0"), sim._spatial_index(), [])
    assert tuple(npc.pos) == (2, 5) and npc.moved_last


def test_fields_dont_cross_a_wall():
    """Stink laid on one side of the rooms' cross never reaches the other side except
    through the doorway: with the doorway far away and few ticks, the far side stays 0."""
    cfg = Config(size=16, walls="rooms", initial_npcs=1, min_population=1, stink_diffusion=0.5, stink_decay=0.0)
    w = Simulation(cfg).world
    w.stink[:] = 0.0
    w.stink[7, 12] = 1.0                                        # just before the cross (axis 0 = 8), far from the doorway (axis 1 = 4)
    for _ in range(3):
        w.step()
    assert w.stink[9:, 10:15].max() == 0.0                      # behind the wall, 3 steps can't go around
    assert w.stink[6, 12] > 0.0


def test_a_wall_reflects_a_field():
    """Reflection, not a sink: a uniform field next to a wall stays uniform after a step
    (an absorbing wall would drain the cells beside it)."""
    cfg = Config(size=8, walls="border", initial_npcs=1, min_population=1, stink_diffusion=0.5, stink_decay=0.0)
    w = Simulation(cfg).world
    w.stink[:] = 1.0
    w.stink[w.wall] = 0.0
    w.poop[:] = 0.0
    w.step()
    assert np.allclose(w.stink[~w.wall], 1.0) and not w.stink[w.wall].any()


@pytest.mark.parametrize("engine", [Simulation, ReferenceSimulation])
def test_posts_and_shrines_land_off_walls(engine):
    for seed in range(6):
        sim = engine(Config(**{**BUSY, "seed": seed, "walls": "rooms", "n_posts": 4, "n_shrines": 6}))
        wall = sim.world.wall
        assert all(not wall[tuple(c)] for c, _ in sim.posts) and all(not wall[s] for s in sim.world.shrines)


@pytest.mark.parametrize("engine", [Simulation, ReferenceSimulation])
def test_outhouses_land_off_walls(engine):
    """A post whose next cell on axis 0 is a wall gets its outhouse on another open neighbour."""
    moved = 0
    for seed in range(20):
        sim = engine(Config(**{**BUSY, "seed": seed, "walls": "rooms", "n_posts": 4, "outhouses": True}))
        wall = sim.world.wall
        for c, _ in sim.posts:
            toilet = work.outhouse_cell(c, sim.cfg.size, wall)
            assert not wall[toilet] and sim.world.quiet[toilet]
            assert int(np.abs(wrapped_delta(np.array(toilet), np.array(c), sim.cfg.size)).sum()) == 1
            moved += toilet != work.outhouse_cell(c, sim.cfg.size)
        assert not (sim.world.quiet & wall).any()
    assert moved                                    # some seed put a post against a wall on +axis 0
