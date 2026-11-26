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
    plain = dict(size=8, initial_npcs=2)                       # no posts: still checked
    for bad in (dict(post_pain=-1.0), dict(dole_margin=float("nan")), dict(unemployment_dole=True)):
        with pytest.raises(ValueError):
            Simulation(Config(**plain, **bad))


ZERO = dict(food_growth_rate=0.0, initial_food_fraction=0.0)


@pytest.mark.parametrize("engine", ENGINES)
def test_newcomers_are_fed_just_enough_until_their_first_shift_tick(engine):
    # Idle hunger off: standing still in 2D burns nutrients (0.0075 a tick)
    # faster than satiation lets any eater refill them (~0.0047), dole or not.
    sim = engine(Config(**{**WORK, **ZERO, "adult_age": 10_000, "unemployment_dole": True,   # never a post
                           "idle_hunger_multiplier": 1.0}))
    sim.overrides = {n.id: Do("stay") for n in sim.npcs}
    start = sim.total_mass()
    cfg, top = sim.cfg, 0.0
    for _ in range(600):                          # six bodies' worth of time with no food at all
        sim.step()
        assert len(sim.npcs) == 3                 # nobody dropped out of the checks below
        for n in sim.npcs:
            assert not n.employed and n.collapses == 0
            assert n.body >= cfg.min_body_mass and n.nutrients.min() >= cfg.starving_threshold
            top = max(top, n.body)
    # Just enough: the nutrients need ~0.011 mass a tick (3 x 0.003 / (0.15 x 1.1) bites of 0.2),
    # which holds a body near 1.1 at metabolism 0.01; no climb past that.
    assert top < 1.5
    assert counted(sim, "work_dole") > 0
    assert sim.total_mass() == pytest.approx(start, rel=1e-12)


@pytest.mark.parametrize("engine", ENGINES)
def test_the_dole_waits_for_an_empty_stomach_on_the_nutrient_trigger(engine):
    """All nutrients low together (fifth review): ungated, the dole fed a bite
    most ticks, satiation ratcheted to 1 and the body ballooned while starving."""
    def run(gate):
        sim = engine(Config(**{**WORK, **ZERO, "adult_age": 10_000, "unemployment_dole": True,
                               "initial_npcs": 1, "dole_satiation": gate}))
        sim.overrides = {n.id: Do("stay") for n in sim.npcs}
        n = first(sim)
        n.nutrients[:] = 0.1
        top = 0.0
        for _ in range(100):
            sim.step()
            top = max(top, n.body)
        return top
    assert run(1.0) > 4.0                         # the old rule (any satiation passes)
    assert run(0.0) < 2.0                         # the default: empty stomach for the picked food


@pytest.mark.parametrize("engine", ENGINES)
def test_the_dole_ends_at_the_first_shift_tick(engine):
    sim = engine(Config(**{**WORK, **ZERO, "unemployment_dole": True}))
    sim.overrides = {n.id: Do("stay") for n in sim.npcs}
    sim.run(1)
    worker = first(sim)
    assert worker.post == 0 and worker.employed          # post 0's shift starts at tick 0
    assert not any(n.employed for n in sim.npcs if n.post < 0)
    sim.run(300)
    assert first(sim).collapses > 0                      # employed, unpaid at no wage: starves


@pytest.mark.parametrize("engine", ENGINES)
def test_without_the_dole_newcomers_starve(engine):
    sim = engine(Config(**{**WORK, **ZERO, "adult_age": 10_000}))
    sim.overrides = {n.id: Do("stay") for n in sim.npcs}
    sim.run(300)
    assert all(n.collapses > 0 for n in sim.npcs)
    assert counted(sim, "work_dole") == 0
