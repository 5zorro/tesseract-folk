"""The eat_pack output and the pack wage (5zorro, 2026-11-20; plan-occupations
O2 "5zorro's alternative"): wages go into the backpack, and one output eats
from it even on a cell with food."""
import numpy as np
import pytest

from sim import Config, Simulation
from sim.brain import Brain
from sim.npc import build_actions
from sim.nursery import seed_brains
from sim.reference import ReferenceSimulation

ENGINES = [Simulation, ReferenceSimulation]
WORK = dict(size=12, initial_npcs=3, min_population=0, seed=4, adult_age=0, n_posts=1,
            day_length=20, shift_length=6, frazzled_ticks=5)


class Do:
    def __init__(self, name):
        self.name = name

    def decide(self, sim, npc, obs):
        return sim.actions.index(self.name)


def first(sim):
    return min(sim.npcs, key=lambda n: n.id)


def counted(sim, name):
    return sum(h.get(name, 0) for h in sim.stats.history) + sim.stats.window.get(name, 0)


def test_eat_pack_is_the_last_action_and_off_by_default():
    for dims in (2, 4):
        plain = build_actions(dims, True)
        assert build_actions(dims, True, eat_pack=True) == plain + ["eat_pack"]
    assert "eat_pack" not in Simulation(Config(size=8, initial_npcs=2)).actions


@pytest.mark.parametrize("engine", ENGINES)
def test_eat_pack_eats_from_the_pack_even_on_food(engine):
    sim = engine(Config(size=8, initial_npcs=1, min_population=0, seed=3, eat_pack_action=True))
    npc = first(sim)
    food = np.asarray(sim.world.food)
    cell = tuple(int(v) for v in np.unravel_index(np.argmax(food.sum(axis=0)), food.shape[1:]))
    npc.pos = cell
    npc.nutrients[:] = 0.3
    npc.inventory[:] = 0.0
    npc.inventory[2] = 0.5
    sim.overrides = {npc.id: Do("eat_pack")}
    here_before = np.asarray(sim.world.food_at(cell)).copy()
    mass = sim.total_mass()
    sim.step()
    npc = first(sim)
    assert counted(sim, "eats_pack") == 1 and counted(sim, "eats") == 1
    assert npc.inventory[2] == pytest.approx(0.5 - sim.cfg.bite_size)
    assert np.all(np.asarray(sim.world.food_at(cell)) >= here_before - 1e-12)    # the ground wasn't eaten
    assert sim.total_mass() == pytest.approx(mass, rel=1e-12)


@pytest.mark.parametrize("engine", ENGINES)
def test_eat_pack_with_an_empty_pack_does_nothing(engine):
    sim = engine(Config(size=8, initial_npcs=1, min_population=0, seed=3, eat_pack_action=True))
    npc = first(sim)
    npc.inventory[:] = 0.0
    sim.overrides = {npc.id: Do("eat_pack")}
    sim.step()
    assert counted(sim, "eats") == 0 and counted(sim, "eats_pack") == 0


@pytest.mark.parametrize("engine", ENGINES)
def test_pack_wage_splits_between_the_two_lowest_nutrients_foods(engine):
    sim = engine(Config(**WORK, wage_rule="pack", wage=0.8, carry_capacity=2.0))
    sim.overrides = {n.id: Do("stay") for n in sim.npcs}
    npc = first(sim)
    npc.pos = sim.posts[0][0]
    sim.run(20)                                              # the shift starts
    npc = first(sim)
    npc.inventory[:] = 0.0
    npc.nutrients[:] = [0.9, 0.2, 0.5]                       # lowest: nutrient 1, then 2
    start = sim.total_mass()
    paid = counted(sim, "work_paid")
    sim.run(6)                                               # the first tick off shift: paid
    npc = first(sim)
    rich = np.asarray(sim.world.rich)
    t1, t2 = int(np.flatnonzero(rich == 1)[0]), int(np.flatnonzero(rich == 2)[0])
    assert counted(sim, "work_paid") == paid + 1
    assert npc.inventory[t1] == pytest.approx(0.4) and npc.inventory[t2] == pytest.approx(0.4)
    assert npc.inventory.sum() == pytest.approx(0.8)
    assert sim.total_mass() == pytest.approx(start, rel=1e-12)


@pytest.mark.parametrize("engine", ENGINES)
def test_pack_wage_stops_at_carry_room(engine):
    sim = engine(Config(**WORK, wage_rule="pack", wage=0.8, carry_capacity=1.0))
    sim.overrides = {n.id: Do("stay") for n in sim.npcs}
    npc = first(sim)
    npc.pos = sim.posts[0][0]
    sim.run(20)
    npc = first(sim)
    npc.inventory[:] = 0.0
    npc.inventory[0] = 0.7                                   # room for 0.3
    sim.run(6)
    assert first(sim).inventory.sum() == pytest.approx(1.0)


def test_old_brains_gain_the_eat_pack_output_at_warm_start():
    old = Simulation(Config(size=8, initial_npcs=2, seed=1))
    brain = old.npcs[0].brain
    sim = Simulation(Config(size=8, initial_npcs=2, seed=1, eat_pack_action=True))
    seed_brains(sim, [{"brain": brain, "fitness": 1.0, "rate": 0.0, "generation": 0}])
    new = sim.npcs[0].brain
    assert new.n_out == brain.n_out + 1 == sim.brain_spec()[2]
    k = sim.n_actions - 1                                     # eat_pack's row: after the actions,
    keep = [i for i in range(new.n_out) if i != k]            # before any memory outputs
    assert np.array_equal(new.w2[keep], brain.w2) and np.array_equal(new.b2[keep], brain.b2)
    assert not new.w2[k].any() and new.b2[k] == sim.cfg.new_output_bias


def test_the_new_output_goes_before_the_memory_outputs():
    old = Simulation(Config(size=8, initial_npcs=2, seed=1, memory_units=2))
    brain = old.npcs[0].brain
    sim = Simulation(Config(size=8, initial_npcs=2, seed=1, memory_units=2, eat_pack_action=True))
    seed_brains(sim, [{"brain": brain, "fitness": 1.0, "rate": 0.0, "generation": 0}])
    new = sim.npcs[0].brain
    assert np.array_equal(new.w2[sim.n_actions:], brain.w2[sim.n_actions - 1:])    # memory rows unchanged
    assert new.b2[sim.n_actions - 1] == sim.cfg.new_output_bias
    assert isinstance(Brain.add_output(brain, -3.0), Brain)
