"""The worker net (plan-occupations O3; Config.worker_net, worker_lead_ticks,
freeze_forager). Both engines are compared in tests/test_engines.py."""
import numpy as np
import pytest

from sim import Config, Simulation, work
from sim.brain import Brain
from sim.nursery import hall_of_fame_entry, seed_brains
from sim.reference import ReferenceSimulation

WORK = dict(size=16, initial_npcs=20, min_population=10, n_posts=2, workers_per_post=0, day_length=40,
            shift_length=15, adult_age=0)


def brain(seed=0, n_in=6, hidden=4, n_out=3, memory=False):
    rng = np.random.default_rng(seed)
    b = Brain.random(n_in, hidden, n_out, rng)
    return b.with_memory(Brain.random(n_in, 2, 5, rng)) if memory else b


def entry(b: Brain) -> dict:
    """A pool entry as a saved hall of fame gives it (track-record fields filled)."""
    return hall_of_fame_entry({"fitness": 1.0, "generation": 0, "brain": b.to_dict()})


def same(a: Brain, b: Brain) -> bool:
    return all(np.array_equal(x, y) for x, y in zip(a._arrays(), b._arrays()))


def test_split_worker_is_an_exact_copy_and_round_trips():
    b = brain(memory=True).split_worker()
    assert same(b, b.worker) and b.worker.memory is None and b.worker.worker is None
    assert b.worker.w1 is not b.w1                       # a copy, not a view
    back = Brain.from_dict(b.to_dict())
    assert same(back.worker, b.worker) and same(back.memory, b.memory)
    assert b.n_params == 2 * b.own_params + b.memory.n_params
    back.check(6, 4, 3, (6, 2, 5), worker=True)
    with pytest.raises(ValueError, match="has a worker net"):
        back.check(6, 4, 3, (6, 2, 5))
    with pytest.raises(ValueError, match="lacks the worker net"):
        brain(memory=True).check(6, 4, 3, (6, 2, 5), worker=True)


def test_new_inputs_and_outputs_reach_the_worker_net():
    b = brain().split_worker().widen(8).add_output(-3.0, at=1)
    assert (b.worker.n_in, b.worker.n_out) == (8, 4)
    assert same(b, b.worker)


def test_frozen_mutation_changes_only_the_worker_and_keeps_its_draws():
    b = brain(memory=True).split_worker()
    free = b.mutate(0.5, 0.3, np.random.default_rng(7))
    frozen = b.mutate(0.5, 0.3, np.random.default_rng(7), frozen=True)
    assert same(frozen, b) and same(frozen.memory, b.memory)          # forager and memory kept
    assert same(frozen.worker, free.worker) and not same(frozen.worker, b.worker)
    assert not same(free, b)
    assert frozen.expected_mutations(0.5, frozen=True) == pytest.approx(0.5 * b.worker.n_params)
    with pytest.raises(ValueError, match="worker net"):
        Brain.crossover(b, brain(memory=True), np.random.default_rng(0))


def test_the_worker_is_in_charge_from_the_lead_until_the_shift_ends():
    start, day, shift, lead = 10, 40, 15, 5
    ticks = np.arange(80)
    on = work.worker_in_charge(ticks, start, day, shift, lead)
    want = [((t - start) % day < shift) or ((t - start) % day >= day - lead) for t in ticks]
    assert list(on) == want
    assert on[5] and not on[4] and on[24] and not on[25]                 # lead from 5, shift 10-24
    assert not work.worker_in_charge(9, start, day, shift, 0)
    assert all(bool(work.worker_in_charge(int(t), start, day, shift, lead)) == w for t, w in zip(ticks, want))


@pytest.mark.parametrize("bad, match", [(dict(worker_net=True, n_posts=0), "needs n_posts"),
                                        (dict(freeze_forager=True), "needs worker_net"),
                                        (dict(worker_net=True, worker_lead_ticks=30), "worker_lead_ticks")])
def test_settings_are_checked(bad, match):
    with pytest.raises(ValueError, match=match):
        Simulation(Config(**{**WORK, **bad}))


@pytest.mark.parametrize("dims", [2, 4])
def test_a_worker_split_off_the_forager_changes_nothing_until_it_mutates(dims):
    """A pool without worker nets seeds them as forager copies; with mutation off the
    world runs exactly as the one-net world (the worker's draws come last)."""
    extra = dict(dims=dims, size=5, food_growth_rate=0.005) if dims == 4 else {}
    base = {**WORK, **extra, "mutation_scale": 0.0, "actions_off": "mate"}   # births cross the nets apart
    pool = [entry(Simulation(Config(**base))._random_brain(np.random.default_rng(i))) for i in range(4)]
    runs = []
    for worker in (False, True):
        sim = Simulation(Config(**{**base, "worker_net": worker}), log_every=50)
        seed_brains(sim, pool)
        sim.run(120)
        runs.append(sim)
    one, two = runs
    assert sum(h.get("worker_ticks", 0) for h in two.stats.history) > 0
    assert [(n.id, tuple(n.pos), n.body) for n in one.npcs] == [(n.id, tuple(n.pos), n.body) for n in two.npcs]
    assert all(same(n.brain, n.brain.worker) for n in two.npcs)


@pytest.mark.parametrize("engine", [Simulation, ReferenceSimulation])
def test_a_frozen_forager_never_changes(engine):
    """Children (born or topped up from the hall of fame) keep a pool forager whole:
    neither mutation nor crossover makes a new one. (A spawn into an empty hall of
    fame would get a new random brain; seeding fills the hall first.)"""
    cfg = Config(**{**WORK, "worker_net": True, "freeze_forager": True, "min_population": 15,
                    "memory_slots": 2})
    sim = engine(cfg, log_every=50)
    pool = [entry(n.brain.with_worker(None)) for n in sim.npcs[:4]]
    seed_brains(sim, pool)
    sim.run(300)
    assert sum(h["births"] + h["spawns"] for h in sim.stats.history) > 0
    for n in sim.npcs:                       # exact: frozen copies are copies, not new weights
        assert any(same(n.brain, e["brain"]) and same(n.brain.memory, e["brain"].memory) for e in pool)
    assert any(not same(n.brain, n.brain.worker) for n in sim.npcs)     # the workers moved
