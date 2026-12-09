"""The posts' scripted walk around walls (Config.walk_around_walls; Shelf card E1-b option b):
World.path_steps' distance map, the step rule in sim/work.py walk_action, the outhouse urgency's
way, and a late worker walked in past the rooms wall in both engines."""
from collections import deque

import numpy as np
import pytest

from sim import Config, Simulation, work
from sim.reference import ReferenceSimulation
from sim.world import wall_mask, wrapped_delta

ENGINES = [Simulation, ReferenceSimulation]


def act_index(sim) -> dict:
    return {a: i for i, a in enumerate(sim.actions)}


def plain_bfs(wall: np.ndarray, target: tuple) -> np.ndarray:
    """A cell-by-cell breadth-first search (relay item WL's probe), to check the array version against."""
    size, dims = wall.shape[0], wall.ndim
    dist = np.full(wall.shape, -1, dtype=np.int32)
    dist[target] = 0
    q = deque([target])
    while q:
        c = q.popleft()
        for axis in range(dims):
            for sign in (1, -1):
                n = list(c)
                n[axis] = (n[axis] + sign) % size
                n = tuple(n)
                if dist[n] < 0 and not wall[n]:
                    dist[n] = dist[c] + 1
                    q.append(n)
    return dist


@pytest.mark.parametrize("cfg", [Config(size=12, walls="rooms"), Config(size=12, walls="rooms", wall_door_width=3),
                                 Config(dims=4, size=5, walls="rooms")])
def test_path_steps_match_a_plain_search(cfg):
    world = Simulation(cfg).world
    for target in [world.open_cell((1, 1) + (1,) * (cfg.dims - 2)), world.open_cell((cfg.size - 2,) * cfg.dims)]:
        steps = world.path_steps(target)
        assert (steps == plain_bfs(world.wall, target)).all()
        assert (steps[world.wall] == -1).all() and steps[target] == 0
        assert world.path_steps(target) is steps                    # cached: walls don't move


def walk_from(sim, pos, target, steps):
    """Follow walk_action from pos; returns the cells visited, start and end included."""
    index = act_index(sim)
    names = {i: a for a, i in index.items()}
    path = [tuple(pos)]
    for _ in range(4 * sim.cfg.size ** sim.cfg.dims):
        if path[-1] == tuple(target):
            break
        name = names[work.walk_action(index, path[-1], target, sim.cfg.size, steps)]
        cell = list(path[-1])
        cell[int(name[5:])] = (cell[int(name[5:])] + (1 if name[4] == "+" else -1)) % sim.cfg.size
        path.append(tuple(cell))
    return path


@pytest.mark.parametrize("cfg", [Config(size=12, walls="rooms"), Config(dims=3, size=7, walls="rooms")])
def test_the_walk_takes_a_shortest_path_and_never_bumps(cfg):
    sim = Simulation(cfg)
    target = sim.world.open_cell((1,) * cfg.dims)
    steps = sim.world.path_steps(target)
    for start in zip(*np.nonzero(steps > 0)):
        path = walk_from(sim, start, target, steps)
        assert path[-1] == target and len(path) - 1 == steps[tuple(start)]
        assert not any(sim.world.wall[c] for c in path)


def test_the_straight_walk_without_walls_or_with_the_rule_off():
    plain = Simulation(Config(size=12, n_posts=1))
    assert work.walk_steps(plain, (3, 3)) is None
    off = Simulation(Config(size=12, walls="rooms", n_posts=1, walk_around_walls=False))
    assert work.walk_steps(off, (3, 3)) is None
    on = Simulation(Config(size=12, walls="rooms", n_posts=1))
    assert work.walk_steps(on, (3, 3)) is on.world.path_steps((3, 3))
    index = act_index(on)
    # the straight step: farthest axis first, from beside the cross wall (axis 0 = 6), straight into it
    assert work.walk_action(index, (7, 8), (3, 8), 12) == index["move-0"]
    assert work.walk_action(index, (7, 8), (3, 8), 12, on.world.path_steps((3, 8))) != index["move-0"]


class Full:
    """A stand-in NPC for urgent(): a bowel this full, at pos."""
    def __init__(self, pos, bowel):
        self.pos, self.bowel, self.body = np.array(pos), bowel, 1.0


def test_urgency_counts_the_way_around_walls():
    cfg = Config(size=12, walls="rooms")
    world = Simulation(cfg).world
    toilet, pos = (3, 8), (8, 8)                   # either side of the cross wall; the door is at axis 1 = 3
    steps = world.path_steps(toilet)
    straight = int(np.abs(wrapped_delta(np.array(pos), toilet, cfg.size)).sum())
    assert steps[pos] > straight                   # the way round is longer than the straight line
    rate = cfg.metabolism_rate
    # a bowel with ticks left between the two ways: urgent only when the way round is counted
    bowel = cfg.bowel_capacity - rate * (straight + cfg.outhouse_margin + 1)
    assert not work.urgent(cfg, Full(pos, bowel), toilet)
    assert work.urgent(cfg, Full(pos, bowel), toilet, steps)


class Stay:
    def decide(self, sim, npc, obs):
        return sim.actions.index("stay")


WALKED = dict(size=12, walls="rooms", initial_npcs=1, min_population=0, seed=3, adult_age=0, n_posts=1,
              day_length=60, shift_length=40, walk_to_shift=True, forced_share=0.0, frazzled_ticks=0)


def far_side(sim):
    """An open cell straight across the rooms' cross wall from the post, away from the door."""
    (px, py), _ = sim.posts[0]
    cross, door = sim.cfg.size // 2, sim.cfg.size // 4
    assert py != door, "the test needs a post off the door's row"
    x = cross + (cross - px) if px < cross else cross - (px - cross)
    assert not sim.world.wall[x, py]
    return (int(x), int(py))


@pytest.mark.parametrize("engine", ENGINES)
def test_a_late_worker_is_walked_round_the_wall(engine):
    on = engine(Config(**WALKED))
    on.overrides = {n.id: Stay() for n in on.npcs}
    npc = on.npcs[0]
    npc.pos = far_side(on)
    need = int(on.world.path_steps(on.posts[0][0])[npc.pos])
    on.run(need + 2)
    assert on.npcs[0].on_post
    off = engine(Config(**{**WALKED, "walk_around_walls": False}))
    off.overrides = {n.id: Stay() for n in off.npcs}
    off.npcs[0].pos = far_side(off)
    off.run(need + 2)
    assert not off.npcs[0].on_post                 # the straight walk pushes into the wall


def test_the_map_cache_is_bounded_and_needs_walls():
    from sim import world as world_mod
    world = Simulation(Config(size=12, walls="rooms")).world
    cells = [c for c in zip(*np.nonzero(~world.wall))][: world_mod.MAX_PATH_MAPS + 5]
    first = world.path_steps(cells[0]).copy()
    for c in cells:
        world.path_steps(c)
    assert len(world._paths) <= world_mod.MAX_PATH_MAPS
    assert (world.path_steps(cells[0]) == first).all()          # rebuilt the same after eviction
    with pytest.raises(ValueError, match="needs walls"):
        Simulation(Config(size=12)).world.path_steps((1, 1))
