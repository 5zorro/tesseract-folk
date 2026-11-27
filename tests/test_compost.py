"""Compost holes (5zorro, 2026-11-26; sim/compost.py): a `dig` output makes a
one-poop hole outside city limits; its poop goes straight into the soil."""
import numpy as np
import pytest

from sim import Config, Simulation
from sim.brain import Brain
from sim.nursery import add_new_outputs
from sim.reference import ReferenceSimulation
from sim.snapshot import load_snapshot, save_snapshot
from sim.world import wrapped_delta

ENGINES = [Simulation, ReferenceSimulation]
BASE = dict(size=12, initial_npcs=1, min_population=0, seed=5, n_posts=1, compost_holes=True,
            compost_city_radius=2.0, compost_hole_ticks=10)


class Do:
    def __init__(self, name):
        self.name = name

    def decide(self, sim, npc, obs):
        return sim.actions.index(self.name)


def counted(sim, name):
    return sum(h.get(name, 0) for h in sim.stats.history) + sim.stats.window.get(name, 0)


def setup(engine, far=True, **extra):
    sim = engine(Config(**{**BASE, **extra}))
    npc = sim.npcs[0]
    post = tuple(sim.posts[0][0]) if sim.posts else (0, 0)
    npc.pos = tuple((v + 6) % sim.cfg.size for v in post) if far else post
    return sim, npc


def act(sim, npc, name):
    sim.overrides = {npc.id: Do(name)}
    sim.step()


def test_off_by_default():
    assert "dig" not in Simulation(Config(size=8, initial_npcs=1)).actions
    sim = Simulation(Config(size=8, initial_npcs=1, eat_pack_action=True, compost_holes=True))
    assert sim.actions[-2:] == ["eat_pack", "dig"]


@pytest.mark.parametrize("engine", ENGINES)
def test_a_hole_takes_one_poop_into_the_soil(engine):
    sim, npc = setup(engine)
    twin, other = setup(engine)                 # the same world, with nothing to poop
    cell = tuple(int(v) for v in npc.pos)
    act(sim, npc, "dig")
    act(twin, other, "dig")
    assert cell in sim.holes and counted(sim, "holes_dug") == 1
    npc.bowel, other.bowel = 0.3, 0.0
    poop, total = float(sim.world.poop[cell]), sim.total_mass()
    act(sim, npc, "poop")
    act(twin, other, "poop")
    assert float(sim.world.soil[cell]) == pytest.approx(float(twin.world.soil[cell]) + 0.3, abs=1e-9)   # buried
    assert float(sim.world.poop[cell]) == pytest.approx(poop, abs=1e-12)
    assert not sim.holes and counted(sim, "hole_poops") == 1
    assert sim.total_mass() == pytest.approx(total, rel=1e-12)
    npc.bowel = 0.2                                                    # closed: back to a normal poop
    act(sim, npc, "poop")
    assert float(sim.world.poop[cell]) > poop


@pytest.mark.parametrize("engine", ENGINES)
def test_no_digging_inside_city_limits(engine):
    sim, npc = setup(engine, far=False)
    act(sim, npc, "dig")
    assert not sim.holes and counted(sim, "holes_refused") == 1
    d = wrapped_delta(npc.pos, sim.posts[0][0], sim.cfg.size)
    assert float(np.sqrt(np.sum(d ** 2))) <= sim.cfg.compost_city_radius


@pytest.mark.parametrize("engine", ENGINES)
def test_without_posts_there_is_no_city(engine):
    sim, npc = setup(engine, n_posts=0)
    act(sim, npc, "dig")
    assert len(sim.holes) == 1


@pytest.mark.parametrize("engine", ENGINES)
def test_an_unused_hole_closes_after_its_ticks(engine):
    sim, npc = setup(engine)
    act(sim, npc, "dig")
    act(sim, npc, "dig")                     # one open hole per cell
    assert counted(sim, "holes_refused") == 1
    sim.overrides = {npc.id: Do("stay")}
    sim.run(sim.cfg.compost_hole_ticks - 1)            # usable on the N ticks after the dig
    assert len(sim.holes) == 1
    sim.run(1)
    assert not sim.holes and counted(sim, "holes_expired") == 1


@pytest.mark.parametrize("engine", ENGINES)
def test_a_one_tick_hole_takes_the_next_ticks_poop(engine):
    sim, npc = setup(engine, compost_hole_ticks=1)
    act(sim, npc, "dig")
    npc.bowel = 0.2
    act(sim, npc, "poop")
    assert counted(sim, "hole_poops") == 1


@pytest.mark.parametrize("engine", ENGINES)
def test_compost_settings_are_checked_mid_run(engine):
    sim = Simulation(Config(**BASE))
    for name, bad in (("compost_city_radius", -1.0), ("compost_hole_ticks", 0)):
        with pytest.raises(ValueError):
            sim.set_rule(name, bad)
        assert getattr(sim.cfg, name) == BASE[name]


@pytest.mark.parametrize("bad", [dict(compost_city_radius=-1.0), dict(compost_city_radius=float("nan")),
                                 dict(compost_hole_ticks=0), dict(compost_hole_ticks=2.5)])
def test_bad_settings_are_refused(bad):
    with pytest.raises(ValueError):
        Simulation(Config(**{**BASE, **bad}))


def test_old_brains_gain_the_dig_output():
    sim = Simulation(Config(size=8, initial_npcs=1, eat_pack_action=True, compost_holes=True))
    n_in, n_hidden, n_out = sim.brain_spec()[:3]
    rng = np.random.default_rng(0)
    for lacking in (1, 2):                          # before dig; before eat_pack and dig
        old = Brain(rng.normal(size=(n_hidden, n_in)), np.zeros(n_hidden),
                    rng.normal(size=(n_out - lacking, n_hidden)), np.zeros(n_out - lacking))
        new = add_new_outputs(old, sim)
        assert new.n_out == n_out
        assert np.array_equal(new.w2[:sim.n_actions - lacking], old.w2[:sim.n_actions - lacking])
        assert not new.w2[sim.n_actions - lacking:sim.n_actions].any()


def test_open_holes_survive_a_snapshot(tmp_path):
    sim, npc = setup(Simulation)
    act(sim, npc, "dig")
    save_snapshot(sim, tmp_path / "s")
    back = load_snapshot(tmp_path / "s")
    assert back.holes == sim.holes and back.cfg.compost_holes


@pytest.mark.parametrize("hidden", [16, 0])
def test_old_brains_in_a_queue_world_sense_their_queue_as_before(hidden):
    """With a reaction queue each new action is one more one-hot per queued slot:
    an old brain gains zero-weight inputs at the end of each slot's block, so on
    any queue without `dig` it acts exactly as before (2026-11-27: 99 vs 102)."""
    sim = Simulation(Config(size=8, initial_npcs=1, eat_pack_action=True, compost_holes=True, reaction_queue=3,
                            hidden_units=hidden))
    q, a_new = 3, sim.n_actions
    a_old = a_new - 1
    n_in, n_hid, n_out = sim.brain_spec()[:3]
    rng = np.random.default_rng(1)
    w1 = rng.normal(size=(n_hid, n_in - q)) if hidden else np.zeros((0, n_in - q))
    old = Brain(w1, np.zeros(n_hid), rng.normal(size=(n_out - 1, hidden or n_in - q)), np.zeros(n_out - 1))
    new = add_new_outputs(old, sim)
    new.check(*sim.brain_spec())
    start = sim.n_inputs - q * a_new          # no memory slots or posts here
    dig_cols = [start + i * a_new + a_old for i in range(q)]
    x = rng.normal(size=n_in)
    x[dig_cols] = 0.0                          # a queue with no dig in it
    assert np.allclose(new.forward(x)[:a_old], old.forward(np.delete(x, dig_cols))[:a_old])


@pytest.mark.parametrize("posts,slots", [(0, 0), (2, 0), (0, 2), (2, 2)])
@pytest.mark.parametrize("path", ["seed", "race"])
def test_every_warm_start_path_keeps_an_old_brains_inputs_in_place(posts, slots, path):
    """seed_brains and o2_race.fit (the race loop's path) both give an old brain
    the dig output and its queue inputs at zero weight, with every old weight still
    on its own input (fresh review 2026-11-27: fit widened first and shifted them),
    in worlds with work senses and memory slots (memory net too)."""
    import scripts.o2_race as o2_race
    from sim.nursery import queue_start, seed_brains
    sim = Simulation(Config(size=8, initial_npcs=2, eat_pack_action=True, compost_holes=True, reaction_queue=3,
                            n_posts=posts, memory_slots=slots))
    assert queue_start(sim) == sim.sense_layout()["queue"].start
    q, a_new = 3, sim.n_actions
    dig_in = [sim.sense_layout()["queue"].start + i * a_new + a_new - 1 for i in range(q)]
    new = sim.npcs[0].brain
    def drop(b, rows=False):
        return Brain(np.delete(b.w1, dig_in, axis=1), b.b1.copy(),
                     np.delete(b.w2, a_new - 1, axis=0) if rows else b.w2.copy(),
                     np.delete(b.b2, a_new - 1) if rows else b.b2.copy())
    old = drop(new, rows=True).with_memory(drop(new.memory) if new.memory else None)
    if path == "seed":
        seed_brains(sim, [{"fitness": 1.0, "generation": 0, "rate": 0.0, "lineage": 0.0, "brain": old}])
        fitted = sim.npcs[0].brain
    else:
        fitted = o2_race.fit(old, sim)
    fitted.check(*sim.brain_spec())
    for got, was in ((fitted, old), (fitted.memory, old.memory)):
        if was is None:
            continue
        assert np.array_equal(np.delete(got.w1, dig_in, axis=1), was.w1) and not got.w1[:, dig_in].any()
    assert np.array_equal(np.delete(fitted.w2, a_new - 1, axis=0), old.w2)
