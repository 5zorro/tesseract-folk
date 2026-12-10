"""Brain.grow_hidden: a narrower brain gains silent hidden units (plan-brain-size BS1)."""
import json

import numpy as np
import pytest

from sim import Config, Simulation
from sim.brain import Brain
from sim.nursery import seed_brains

SMALL = dict(size=12, initial_npcs=12, min_population=6, hall_of_fame_size=4)


def outputs(brain, xs):
    return np.array([brain.forward(x) for x in xs])


def test_grown_brain_acts_exactly_as_before():
    rng = np.random.default_rng(0)
    b = Brain.random(20, 16, 7, rng)
    g = b.grow_hidden(48, np.random.default_rng(1))
    assert (g.n_in, g.n_hidden, g.n_out) == (20, 48, 7)
    xs = rng.normal(size=(50, 20))
    # bit-exact with this machine's math library (zero columns add exact zeros); the 1e-12 allows another
    # library's summation order (gotchas.md "The engines test is bit-exact")
    assert np.allclose(outputs(g, xs), outputs(b, xs), rtol=0, atol=1e-12)
    assert (g.w2[:, 16:] == 0).all() and (g.b1[16:] == 0).all()
    assert g.w1[16:].std() > 0                          # incoming weights are random, not zero


def test_growth_keeps_dtype_and_is_keyed_by_the_rng():
    b = Brain.random(10, 4, 3, np.random.default_rng(0))
    b = Brain(*(a.astype(np.float32) for a in (b.w1, b.b1, b.w2, b.b2)))
    one, two = (b.grow_hidden(8, np.random.default_rng(5)) for _ in range(2))
    assert one.w1.dtype == np.float32 and one.w2.dtype == np.float32
    assert (one.w1 == two.w1).all()


def test_grown_brain_saves_mutates_and_crosses():
    rng = np.random.default_rng(0)
    g = Brain.random(10, 8, 5, rng).grow_hidden(16, rng)
    back = Brain.from_dict(json.loads(json.dumps(g.to_dict())))
    back.check(10, 16, 5)
    m = g.mutate(0.5, 0.5, rng)
    m.check(10, 16, 5)
    assert not (m.w2[:, 8:] == 0).all()                 # mutation reaches the new units' outgoing weights
    child = Brain.crossover(g, m, rng)
    child.check(10, 16, 5)


def test_shrinking_and_growing_a_linear_brain_are_refused():
    rng = np.random.default_rng(0)
    with pytest.raises(ValueError, match="shrink"):
        Brain.random(10, 16, 5, rng).grow_hidden(8, rng)
    with pytest.raises(ValueError, match="linear"):
        Brain.random(10, 0, 5, rng).grow_hidden(8, rng)


def test_worker_net_grows_and_memory_net_keeps_its_width():
    rng = np.random.default_rng(0)
    memory = Brain.random(10, 6, 4, rng)
    b = Brain.random(10, 8, 5, rng).split_worker().with_memory(memory)
    g = b.grow_hidden(16, rng)
    assert g.worker.n_hidden == 16 and g.memory is memory
    xs = rng.normal(size=(20, 10))
    assert np.allclose(outputs(g.worker, xs), outputs(b.worker, xs), rtol=0, atol=1e-12)


def test_seed_brains_grows_a_narrower_pool_and_refuses_a_wider_one():
    narrow = Simulation(Config(**SMALL, hidden_units=8, seed=1), log_every=1000)
    pool = [{"brain": n.brain, "generation": 0, "fitness": 0.0} for n in narrow.npcs[:3]]
    wide = Simulation(Config(**SMALL, hidden_units=16, seed=2), log_every=1000)
    mass = wide.total_mass()
    seed_brains(wide, pool)
    first = wide.npcs[0].brain
    assert first.n_hidden == 16
    xs = np.random.default_rng(3).normal(size=(20, wide.n_inputs))
    assert np.allclose(outputs(first, xs), outputs(pool[0]["brain"], xs), rtol=0, atol=1e-12)
    assert wide.total_mass() == mass
    wide.run(30)                                        # the grown brains run in the batch
    back = Simulation(Config(**SMALL, hidden_units=4, seed=2), log_every=1000)
    with pytest.raises(ValueError):
        seed_brains(back, pool)


def test_seeding_a_wider_world_is_deterministic():
    pool = [{"brain": n.brain, "generation": 0, "fitness": 0.0}
            for n in Simulation(Config(**SMALL, hidden_units=8, seed=1), log_every=1000).npcs[:3]]

    def run():
        sim = Simulation(Config(**SMALL, hidden_units=16, seed=2), log_every=1000)
        seed_brains(sim, pool)
        sim.run(40)
        return [tuple(n.pos) for n in sim.npcs], sim.total_mass()
    assert run() == run()


def test_race_fit_grows_a_narrower_brain():
    from scripts.o2_race import fit
    sim = Simulation(Config(**SMALL, hidden_units=16, seed=2), log_every=1000)
    narrow = Brain.random(sim.n_inputs, 8, sim.n_outputs, np.random.default_rng(0))
    assert fit(narrow, sim).n_hidden == 16


def test_race_fit_keeps_outputs_and_splits_the_grown_forager():
    """fit grows before the worker split (as seed_brains), so the worker is an exact copy (review F1)."""
    from scripts.o2_race import fit
    sim = Simulation(Config(**SMALL, hidden_units=16, worker_net=True, n_posts=1, seed=2), log_every=1000)
    narrow = Brain.random(sim.n_inputs, 8, sim.n_outputs, np.random.default_rng(0))
    fitted = fit(narrow, sim)
    assert fitted.n_hidden == 16 and fitted.worker.n_hidden == 16
    assert (fitted.worker.w1 == fitted.w1).all()
    xs = np.random.default_rng(1).normal(size=(20, sim.n_inputs))
    assert np.allclose(outputs(fitted, xs), outputs(narrow, xs), rtol=0, atol=1e-12)


def test_race_fit_refuses_a_wider_brain():
    from scripts.o2_race import fit
    sim = Simulation(Config(**SMALL, hidden_units=8, seed=2), log_every=1000)
    with pytest.raises(ValueError, match="hidden units"):
        fit(Brain.random(sim.n_inputs, 16, sim.n_outputs, np.random.default_rng(0)), sim)


def test_seeded_entries_grow_with_their_own_keyed_draws():
    narrow = Simulation(Config(**SMALL, hidden_units=8, seed=1), log_every=1000)
    brain = narrow.npcs[0].brain
    pool = [{"brain": brain, "generation": 0, "fitness": 0.0} for _ in range(2)]   # the same brain twice
    wide = Simulation(Config(**SMALL, hidden_units=16, seed=2), log_every=1000)
    seed_brains(wide, pool)
    a, b = wide.npcs[0].brain, wide.npcs[1].brain
    assert (a.w1[:8] == b.w1[:8]).all() and not (a.w1[8:] == b.w1[8:]).all()   # keyed by pool index


def test_bs_distinct_groups_clones_and_holds_seeds_out():
    from scripts.bs_distinct import distinct, summary
    rng = np.random.default_rng(0)
    a, b = Brain.random(6, 4, 3, rng), Brain.random(6, 4, 3, rng)
    pool = [{"brain": a}, {"brain": a}, {"brain": b}]
    assert distinct(pool) == [[0, 1], [2]]
    rows = [{"entry": e, "seed": s, "founder_ticks": 1000, "founder_collapses": (1 if e == 2 else 2) + (s == 0)}
            for e in range(3) for s in range(4)]
    s = summary(pool, rows, train_seeds=1)
    assert s["distinct"] == 2 and s["best_held"] == 1.0 and s["best_train"] == 2.0
