"""The zero-food world's rules (5zorro, 2026-11-21; plan-occupations "5zorro's
zero-food world"): a worker's own post hurts it while its shift is off, and
carry room can be a ratio of body weight."""
import pytest

from sim import Config, Simulation
from sim.reference import ReferenceSimulation

ENGINES = [Simulation, ReferenceSimulation]
WORK = dict(size=12, initial_npcs=3, min_population=0, seed=4, adult_age=0, n_posts=1,
            day_length=20, shift_length=6, frazzled_ticks=0)


class Do:
    def __init__(self, name):
        self.name = name

    def decide(self, sim, npc, obs):
        return sim.actions.index(self.name)


def first(sim):
    return min(sim.npcs, key=lambda n: n.id)


def counted(sim, name):
    return sum(h.get(name, 0) for h in sim.stats.history) + sim.stats.window.get(name, 0)


def camp(engine, **extra):
    """The worker stands on its post all day (the others stand where they are)."""
    sim = engine(Config(**{**WORK, **extra}))
    sim.overrides = {n.id: Do("stay") for n in sim.npcs}
    first(sim).pos = sim.posts[0][0]
    return sim


@pytest.mark.parametrize("engine", ENGINES)
def test_pain_is_off_by_default(engine):
    sim = camp(engine)
    sim.run(40)
    assert counted(sim, "work_pain_ticks") == 0
    assert "pain" not in first(sim).damage


@pytest.mark.parametrize("engine", ENGINES)
def test_the_own_post_hurts_only_off_shift(engine):
    sim = camp(engine, post_pain=0.01)
    sim.run(5)                                    # the shift: ticks 1-5 (a step advances the tick first)
    assert counted(sim, "work_pain_ticks") == 0
    sim.run(14)                                   # off shift
    assert counted(sim, "work_pain_ticks") == 14
    assert first(sim).damage["pain"] == pytest.approx(0.14)
    assert first(sim).health < 1.0


@pytest.mark.parametrize("engine", ENGINES)
def test_stepping_off_the_post_ends_the_pain(engine):
    sim = camp(engine, post_pain=0.01)
    sim.run(5)
    npc = first(sim)
    cell = sim.posts[0][0]
    npc.pos = ((int(cell[0]) + 2) % sim.cfg.size,) + tuple(int(v) for v in cell[1:])
    sim.run(14)
    assert counted(sim, "work_pain_ticks") == 0


@pytest.mark.parametrize("engine", ENGINES)
def test_others_posts_dont_hurt(engine):
    sim = camp(engine, post_pain=0.01)
    others = [n for n in sim.npcs if n.post < 0]
    assert others                                 # one post, one worker
    for n in others:
        n.pos = sim.posts[0][0]
    sim.run(20)
    assert counted(sim, "work_pain_ticks") == 14  # the worker's alone


@pytest.mark.parametrize("engine", ENGINES)
def test_carry_room_follows_body_weight(engine):
    sim = engine(Config(**WORK, wage_rule="pack", wage=0.8, carry_capacity=5.0, carry_body_ratio=0.5,
                        metabolism_rate=0.0))
    sim.overrides = {n.id: Do("stay") for n in sim.npcs}
    npc = first(sim)
    npc.pos = sim.posts[0][0]
    npc.body = 1.2                                # room 0.6 (carry_capacity is ignored)
    npc.inventory[:] = 0.0
    start = sim.total_mass()
    sim.run(7)                                    # paid at the first tick off shift
    assert first(sim).inventory.sum() == pytest.approx(0.6)
    assert counted(sim, "work_unpaid") == pytest.approx(0.8 * 5 / 6 - 0.6)     # paid for ticks 1-5 of 6
    assert sim.total_mass() == pytest.approx(start, rel=1e-12)


@pytest.mark.parametrize("engine", ENGINES)
def test_pick_up_stops_at_body_room(engine):
    sim = engine(Config(size=8, initial_npcs=1, min_population=0, seed=2, carry_capacity=5.0,
                        carry_body_ratio=0.25, metabolism_rate=0.0, food_baseline_fraction=1.0,
                        initial_food_fraction=1.0))
    sim.overrides = {n.id: Do("pick_up") for n in sim.npcs}
    first(sim).body = 1.0
    sim.run(10)
    assert first(sim).inventory.sum() == pytest.approx(0.25)


def test_bad_settings_are_refused():
    with pytest.raises(ValueError, match="post_pain"):
        Simulation(Config(**WORK, post_pain=-0.1))
    with pytest.raises(ValueError, match="carry_body_ratio"):
        Simulation(Config(**WORK, carry_body_ratio=float("nan")))
