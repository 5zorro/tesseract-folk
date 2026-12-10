"""The "hole here" sense (relay item PG, 5zorro 2026-12-09; Config.hole_sense): one input,
1.0 while the NPC's cell holds an open compost hole, last in the sense vector."""
import numpy as np
import pytest

from sim import Config, Simulation
from sim.nursery import seed_brains
from sim.reference import ReferenceSimulation
from sim.snapshot import load_snapshot, save_snapshot

ENGINES = [Simulation, ReferenceSimulation]
BASE = dict(size=12, initial_npcs=1, min_population=0, seed=5, compost_holes=True, compost_hole_ticks=10)


class Do:
    def __init__(self, name):
        self.name = name

    def decide(self, sim, npc, obs):
        return sim.actions.index(self.name)


def act(sim, npc, name):
    sim.overrides = {npc.id: Do(name)}
    sim.step()


def here(sim, npc):
    """The sense's value (last in the vector, as test_off_by_default_and_needs_holes checks)."""
    return float(sim.sense(npc, sim._spatial_index())[-1])


def test_off_by_default_and_needs_holes():
    plain = Simulation(Config(**BASE))
    on = Simulation(Config(**BASE, hole_sense=True))
    assert not Config().hole_sense and "hole_here" not in plain.sense_layout()
    assert on.n_inputs == plain.n_inputs + 1
    assert on.sense_layout()["hole_here"] == slice(on.n_inputs - 1, on.n_inputs)   # last: old brains widen
    with pytest.raises(ValueError, match="compost_holes"):
        Simulation(Config(**{**BASE, "compost_holes": False}, hole_sense=True))


@pytest.mark.parametrize("dims", [2, 4])
@pytest.mark.parametrize("engine", ENGINES)
def test_reads_an_open_hole_until_it_is_used(engine, dims):
    sim = engine(Config(**{**BASE, "dims": dims, "size": 12 if dims == 2 else 5}, hole_sense=True))
    npc = sim.npcs[0]
    npc.bowel = 0.0
    assert here(sim, npc) == 0.0
    act(sim, npc, "dig")
    assert tuple(int(v) for v in npc.pos) in sim.holes and here(sim, npc) == 1.0
    npc.bowel = 0.3
    act(sim, npc, "poop")                       # buried: the hole closes
    assert not sim.holes and here(sim, npc) == 0.0


class Feel:
    """Stays put and records what the brain is fed for the sense each tick."""
    def __init__(self, sim):
        self.stay, self.felt = sim.actions.index("stay"), []

    def decide(self, sim, npc, obs):
        self.felt.append(float(obs[-1]))
        return self.stay


@pytest.mark.parametrize("engine", ENGINES)
def test_felt_for_exactly_the_holes_lifetime(engine):
    """A hole dug on tick t is open for compost_hole_ticks ticks from t + 1 (sim/compost.py),
    and the brain feels it on exactly those ticks."""
    sim = engine(Config(**{**BASE, "compost_hole_ticks": 3}, hole_sense=True))
    npc = sim.npcs[0]
    npc.bowel = 0.0
    act(sim, npc, "dig")
    feel = Feel(sim)
    sim.overrides = {npc.id: feel}
    sim.run(5)
    assert feel.felt == [1.0, 1.0, 1.0, 0.0, 0.0] and not sim.holes


def test_reads_only_my_own_cell():
    sim = Simulation(Config(**BASE, hole_sense=True))
    npc = sim.npcs[0]
    cell = tuple(int(v) for v in npc.pos)
    sim.holes[((cell[0] + 1) % 12, cell[1])] = sim.tick + 50   # a neighbour's hole
    assert here(sim, npc) == 0.0


def test_old_brains_widen_at_zero_weight_and_act_as_before():
    """A pool from a world without the sense seeds into one with it: one zero-weight
    input appended (the nursery's widen), so its outputs don't change."""
    old_sim = Simulation(Config(**BASE))
    new_sim = Simulation(Config(**BASE, hole_sense=True))
    old = old_sim.npcs[0].brain
    seed_brains(new_sim, [{"fitness": 1.0, "generation": 0, "rate": 0.0, "lineage": 0.0, "brain": old}])
    got = new_sim.npcs[0].brain
    got.check(*new_sim.brain_spec())
    assert np.array_equal(got.w1[:, :-1], old.w1) and not got.w1[:, -1].any()
    x = np.random.default_rng(2).normal(size=new_sim.n_inputs)
    assert np.allclose(got.forward(x), old.forward(x[:-1]))


def test_survives_a_snapshot(tmp_path):
    sim = Simulation(Config(**BASE, hole_sense=True))
    act(sim, sim.npcs[0], "dig")
    save_snapshot(sim, tmp_path / "s")
    back = load_snapshot(tmp_path / "s")
    assert back.cfg.hole_sense and back.holes == sim.holes
    assert here(back, back.npcs[0]) == 1.0
