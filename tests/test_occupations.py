"""Occupations, O1 (docs/plan-occupations.md): posts with shifts, the fallback
walk for late workers, the frazzled debuff, wages, the work senses."""
import json

import numpy as np
import pytest

from sim import Config, Simulation
from sim.nursery import seed_brains
from sim.reference import ReferenceSimulation
from sim.snapshot import load_snapshot, save_snapshot
from sim.world import wrapped_delta

ENGINES = [Simulation, ReferenceSimulation]
WORK = dict(size=12, initial_npcs=3, min_population=0, seed=4, adult_age=0, n_posts=1,
            day_length=20, shift_length=6, frazzled_ticks=5)


class Stay:
    def decide(self, sim, npc, obs):
        return sim.actions.index("stay")


def first(sim):
    return min(sim.npcs, key=lambda n: n.id)


def still(sim):
    sim.overrides = {n.id: Stay() for n in sim.npcs}
    return sim


def counted(sim, name):
    return sum(h.get(name, 0) for h in sim.stats.history) + sim.stats.window.get(name, 0)


def away(cell, size, steps=3):
    return ((cell[0] + steps) % size,) + tuple(cell[1:])


def sense_of(sim, npc):
    return sim.sense(npc) if isinstance(sim, Simulation) else sim.sense(npc, sim._spatial_index())


def test_off_by_default_and_senses_go_last():
    plain = Simulation(Config(size=12, initial_npcs=3))
    sim = Simulation(Config(size=12, initial_npcs=3, n_posts=2, reaction_queue=2, memory_slots=1))
    assert "work" not in plain.sense_layout() and plain.posts == []
    assert list(sim.sense_layout())[-3:] == ["queue", "slots", "work"]
    assert sim.sense_layout()["work"].stop - sim.sense_layout()["work"].start == 5 + sim.cfg.dims
    assert ReferenceSimulation(sim.cfg).n_inputs == sim.n_inputs


def test_posts_follow_the_seed_and_spread_their_shifts():
    cfg = Config(size=16, n_posts=4, day_length=300, seed=9)
    a, b = Simulation(cfg), ReferenceSimulation(cfg)
    assert a.posts == b.posts
    assert [start for _, start in a.posts] == [0, 75, 150, 225]
    assert Simulation(Config(size=16, n_posts=4, seed=10)).posts != a.posts


@pytest.mark.parametrize("engine", ENGINES)
def test_adults_take_free_posts_lowest_id_first(engine):
    sim = still(engine(Config(**{**WORK, "adult_age": 3, "n_posts": 2, "initial_npcs": 4})))
    sim.step()
    assert all(n.post == -1 for n in sim.npcs)              # too young
    sim.run(3)
    assert {n.id: n.post for n in sim.npcs} == {0: 0, 1: 1, 2: -1, 3: -1}
    assert counted(sim, "work_assigned") == 2


@pytest.mark.parametrize("engine", ENGINES)
def test_on_time_shift_is_paid_from_the_soil(engine):
    sim = still(engine(Config(**WORK)))
    cell = sim.posts[0][0]
    npc = first(sim)
    npc.pos = cell
    start = sim.total_mass()
    sim.run(20)                                             # tick 20: the shift starts
    npc = first(sim)
    assert npc.post == 0 and not npc.walking and npc.shift_clean
    assert counted(sim, "work_on_time") == 1 and counted(sim, "work_late") == 0
    before = npc.inventory.copy()
    sim.run(6)                                              # tick 26: the first tick off shift
    npc = first(sim)
    assert counted(sim, "work_paid") == 1
    gained = npc.inventory - before
    t = int(np.flatnonzero(np.asarray(sim.world.rich) == int(np.argmin(npc.nutrients)))[0])
    assert gained[t] == pytest.approx(sim.cfg.wage) and gained.sum() == pytest.approx(sim.cfg.wage)
    assert sim.total_mass() == pytest.approx(start, rel=1e-12)


@pytest.mark.parametrize("engine", ENGINES)
def test_a_late_worker_is_walked_to_its_post_frazzled(engine):
    sim = still(engine(Config(**WORK)))
    cell = sim.posts[0][0]
    first(sim).pos = away(cell, 12)
    sim.step()                                              # tick 1: assigned mid-shift, far away
    npc = first(sim)
    assert counted(sim, "work_late") == 1 and npc.walking and npc.frazzled == 5 - 1   # metabolism ticked once
    assert int(np.abs(wrapped_delta(npc.pos, cell, 12)).sum()) == 2       # one step closer
    sim.step()
    npc = first(sim)
    assert int(np.abs(wrapped_delta(npc.pos, cell, 12)).sum()) == 1
    sim.step()                                              # within reach: the walk ends
    npc = first(sim)
    assert not npc.walking and npc.on_post and not npc.shift_clean
    assert counted(sim, "work_walk_ticks") == 2
    sim.run(3)                                              # tick 6, the first off shift: unpaid,
    assert counted(sim, "work_paid") == 0                   # the shift wasn't clean
    sim.run(20)                                             # the next shift starts on time: paid
    assert counted(sim, "work_on_time") == 1 and counted(sim, "work_paid") == 1


@pytest.mark.parametrize("engine", ENGINES)
def test_leaving_the_post_mid_shift_counts_and_frazzles(engine):
    sim = still(engine(Config(**WORK)))
    cell = sim.posts[0][0]
    first(sim).pos = cell
    sim.step()
    first(sim).pos = away(cell, 12, 2)
    sim.step()
    npc = first(sim)
    assert counted(sim, "work_left") == 1 and counted(sim, "work_late") == 0
    assert npc.walking and npc.frazzled > 0


@pytest.mark.parametrize("engine", ENGINES)
def test_the_walk_holds_the_queue_at_stay(engine):
    sim = still(engine(Config(**WORK, reaction_queue=3)))
    first(sim).pos = away(sim.posts[0][0], 12)
    sim.step()
    npc = first(sim)
    stay = sim.actions.index("stay")
    assert npc.walking and list(npc.queue) == [stay] * 3


@pytest.mark.parametrize("engine", ENGINES)
def test_frazzled_burns_hunger_faster(engine):
    sim = engine(Config(**{**WORK, "initial_npcs": 2, "frazzled_hunger_multiplier": 1.5}))
    a, b = sorted(sim.npcs, key=lambda n: n.id)
    b.frazzled = 3
    before = (a.nutrients.copy(), b.nutrients.copy())
    for n in (a, b):
        n.idle_streak = 0
    sim.metabolize(sorted(sim.npcs, key=lambda n: n.id), True)
    a, b = sorted(sim.npcs, key=lambda n: n.id)
    da, db = before[0] - a.nutrients, before[1] - b.nutrients
    assert np.allclose(db, 1.5 * da) and b.frazzled == 2


@pytest.mark.parametrize("engine", ENGINES)
def test_work_senses(engine):
    sim = still(engine(Config(**WORK)))
    cell = sim.posts[0][0]
    first(sim).pos = away(cell, 12, 2)
    sim.step()                                              # tick 1: late, walking, frazzled
    npc = first(sim)
    d = sim.cfg.dims
    part = sense_of(sim, npc)[-(5 + d):]
    delta = wrapped_delta(npc.pos, cell, 12)
    assert part[0] == 1.0 and part[1] == 1.0                # has a post, on shift
    assert part[2] == pytest.approx(((0 - sim.tick) % 20) / 20)
    assert part[3] == (1.0 if np.abs(delta).sum() <= 1 else 0.0)
    assert part[4] == pytest.approx(npc.frazzled / 5)
    assert np.allclose(part[5:], delta / 6)
    other = max(sim.npcs, key=lambda n: n.id)               # no post: zeros
    assert not sense_of(sim, other)[-(5 + d):].any()


def test_snapshots_keep_work_state_and_refuse_bad_posts(tmp_path):
    sim = still(Simulation(Config(**WORK)))
    first(sim).pos = away(sim.posts[0][0], 12)
    sim.step()
    save_snapshot(sim, tmp_path / "s")
    back = load_snapshot(tmp_path / "s")
    a, b = first(sim), first(back)
    assert (b.post, b.walking, b.frazzled, b.on_post, b.shift_clean) == \
           (a.post, a.walking, a.frazzled, a.on_post, a.shift_clean)
    assert back.posts == sim.posts
    state_file = tmp_path / "s" / "state.json"
    state = json.loads(state_file.read_text())
    state["npcs"][0]["post"] = 7
    state_file.write_text(json.dumps(state))
    with pytest.raises(ValueError, match="post"):
        load_snapshot(tmp_path / "s")


def test_old_snapshots_load_with_posts_off(tmp_path):
    save_snapshot(Simulation(Config(size=12, initial_npcs=3)), tmp_path / "old")
    state_file = tmp_path / "old" / "state.json"
    state = json.loads(state_file.read_text())
    for key in ("n_posts", "day_length", "shift_length", "frazzled_ticks", "frazzled_hunger_multiplier",
                "frazzled_temperature", "wage", "workers_per_post", "forced_share", "walk_to_shift",
                "wage_rule", "post_layout"):
        state["config"].pop(key)
    for npc in state["npcs"]:
        for key in ("post", "walking", "frazzled", "on_post", "shift_clean", "shift_ticks"):
            npc.pop(key)
    state_file.write_text(json.dumps(state))
    back = load_snapshot(tmp_path / "old")
    assert back.cfg.n_posts == 0 and all(n.post == -1 for n in back.npcs)


@pytest.mark.parametrize("extra", [dict(), dict(reaction_queue=3), dict(reaction_queue=2, memory_slots=2)])
def test_pools_without_work_senses_warm_start(extra):
    old = Simulation(Config(size=12, initial_npcs=4))      # a pool from before the queue, slots and posts
    pool = [{"fitness": 1.0, "generation": 1, "brain": n.brain} for n in old.npcs]
    new = Simulation(Config(size=12, initial_npcs=4, n_posts=2, **extra))
    seed_brains(new, pool)
    brain = first(new).brain
    assert brain.n_in == new.n_inputs
    assert np.allclose(brain.w1[:, :old.n_inputs], first(old).brain.w1)
    assert not brain.w1[:, old.n_inputs:].any()


@pytest.mark.parametrize("kw", [dict(shift_length=20), dict(shift_length=0), dict(day_length=1),
                                dict(frazzled_ticks=-1), dict(wage=float("nan")), dict(wage=-0.1),
                                dict(frazzled_temperature=0.0), dict(frazzled_hunger_multiplier=-1.0),
                                dict(n_posts=-1)])
def test_bad_work_settings_are_refused(kw):
    for engine in ENGINES:
        with pytest.raises(ValueError):
            engine(Config(**{**WORK, **kw}))


# ------------------------------------------------------------------ O2 (2026-11-19)
O2 = dict(WORK, wage_rule="meal", wage=1.2, forced_share=0.0, walk_to_shift=False, frazzled_ticks=0)


@pytest.mark.parametrize("engine", ENGINES)
def test_a_shared_workplace_takes_every_adult_fewest_workers_first(engine):
    sim = still(engine(Config(**{**WORK, "n_posts": 2, "workers_per_post": 0, "initial_npcs": 5})))
    sim.step()
    assert sorted(n.post for n in sim.npcs) == [0, 0, 0, 1, 1]
    assert {n.id: n.post for n in sim.npcs} == {0: 0, 1: 1, 2: 0, 3: 1, 4: 0}
    capped = still(engine(Config(**{**WORK, "n_posts": 2, "workers_per_post": 2, "initial_npcs": 5})))
    capped.step()
    assert sorted(n.post for n in capped.npcs) == [-1, 0, 0, 1, 1]


@pytest.mark.parametrize("engine", ENGINES)
def test_the_meal_wage_is_graded_by_ticks_at_the_post(engine, monkeypatch):
    from sim import work
    meals = []
    real = work.meal
    monkeypatch.setattr(work, "meal", lambda sim, npc, amount: (meals.append(amount), real(sim, npc, amount)))
    sim = still(engine(Config(**O2)))
    cell = sim.posts[0][0]
    first(sim).pos = cell
    start = sim.total_mass()
    sim.run(20)                                             # tick 20: on time
    sim.run(2)                                              # ticks 21-22 at the post
    first(sim).pos = away(cell, 12)
    sim.run(4)                                              # away (no walk: forced_share 0, walk off); tick 26 pays
    npc = first(sim)
    assert not npc.walking and counted(sim, "work_late") == 0 and counted(sim, "work_left") == 0
    # Shift one: assigned at tick 1, at the post for ticks 1-5 (5 of 6); shift two: 3 of 6.
    assert meals == [pytest.approx(1.2 * 5 / 6), pytest.approx(1.2 * 3 / 6)] and counted(sim, "work_paid") == 2
    assert counted(sim, "work_post_ticks") == 5 + 3 and counted(sim, "work_shift_ticks") == 5 + 6
    assert npc.shift_ticks == 0
    assert sim.total_mass() == pytest.approx(start, rel=1e-12)


@pytest.mark.parametrize("engine", ENGINES)
def test_a_meal_goes_into_the_body_bite_by_bite(engine):
    from sim import work
    sim = engine(Config(**O2))
    npc = first(sim)
    npc.nutrients[:] = 0.2
    body, eaten, sat, start = npc.body, npc.eaten.sum(), npc.satiation.copy(), sim.total_mass()
    work.meal(sim, npc, 0.5)
    npc = first(sim)
    assert npc.body == pytest.approx(body + 0.5) and npc.eaten.sum() == pytest.approx(eaten + 0.5)
    assert (npc.nutrients > 0.2).any() and (npc.satiation >= sat).all()
    assert sim.total_mass() == pytest.approx(start, rel=1e-12)


@pytest.mark.parametrize("engine", ENGINES)
def test_the_walk_covers_only_the_forced_share(engine):
    sim = still(engine(Config(**{**O2, "forced_share": 0.5})))       # 3 of 6 ticks forced
    cell = sim.posts[0][0]
    first(sim).pos = cell
    sim.run(21)                                             # offset 1
    first(sim).pos = away(cell, 12)
    sim.step()                                              # offset 2: forced, walked back
    assert first(sim).walking and counted(sim, "work_left") == 1
    sim.run(3)                                              # back at the post by offset 4
    assert not first(sim).walking
    first(sim).pos = away(cell, 12)
    sim.step()                                              # offset 5: optional, left alone
    assert not first(sim).walking and counted(sim, "work_left") == 1


@pytest.mark.parametrize("engine", ENGINES)
def test_walk_to_shift_brings_them_in_once_then_lets_go(engine):
    sim = still(engine(Config(**{**O2, "walk_to_shift": True})))
    cell = sim.posts[0][0]
    first(sim).pos = away(cell, 12, 2)
    sim.step()                                              # tick 1: late, walked in
    assert first(sim).walking and counted(sim, "work_late") == 1
    sim.run(2)
    assert not first(sim).walking and first(sim).on_post
    first(sim).pos = away(cell, 12)
    sim.step()
    assert not first(sim).walking and counted(sim, "work_left") == 0
    off = still(engine(Config(**O2)))                       # walk_to_shift off: never walked
    first(off).pos = away(off.posts[0][0], 12, 2)
    off.run(3)
    assert not first(off).walking and counted(off, "work_late") == 0


def test_ring_posts_sit_evenly_on_a_circle():
    sim = Simulation(Config(size=16, dims=3, n_posts=4, post_layout="ring"))
    assert [c for c, _ in sim.posts] == [(12, 8, 8), (8, 12, 8), (4, 8, 8), (8, 4, 8)]
    assert ReferenceSimulation(sim.cfg).posts == sim.posts


@pytest.mark.parametrize("kw", [dict(forced_share=1.5), dict(forced_share=float("nan")), dict(workers_per_post=-1),
                                dict(wage_rule="coins"), dict(post_layout="grid"),
                                dict(post_layout="ring", dims=1)])
def test_bad_o2_settings_are_refused(kw):
    for engine in ENGINES:
        with pytest.raises(ValueError):
            engine(Config(**{**WORK, **kw}))


def test_set_rule_rechecks_work_settings():
    sim = Simulation(Config(**WORK))
    with pytest.raises(ValueError, match="day_length"):
        sim.set_rule("day_length", 40)
    with pytest.raises(ValueError, match="shift_length"):
        sim.set_rule("shift_length", 20)
    assert sim.cfg.shift_length == 6
    sim.set_rule("shift_length", 8)
    assert sim.cfg.shift_length == 8


@pytest.mark.parametrize("engine", ENGINES)
def test_standing_at_the_post_on_shift_is_not_idling(engine):
    sim = still(engine(Config(**O2)))
    cell = sim.posts[0][0]
    a, b = sorted(sim.npcs, key=lambda n: n.id)[:2]
    a.pos, b.pos = cell, away(cell, 12, 4)
    sim.run(20 + 5)                                         # five ticks into a shift, both standing still
    a, b = sorted(sim.npcs, key=lambda n: n.id)[:2]
    assert a.post == 0 and a.idle_streak <= 1               # at work: busy
    assert b.post == -1 and b.idle_streak > sim.cfg.idle_grace_ticks



# ------------------------------------------------------------------ outhouses (2026-11-19)
LOO = dict(O2, outhouses=True, metabolism_rate=0.02)


@pytest.mark.parametrize("engine", ENGINES)
def test_a_worker_is_walked_to_the_outhouse_just_in_time_and_poops_there(engine):
    from sim import work
    sim = still(engine(Config(**LOO)))
    cell = sim.posts[0][0]
    toilet = work.outhouse_cell(cell, 12)
    npc = first(sim)
    npc.pos = away(toilet, 12, 3)
    npc.bowel = 0.0
    start = sim.total_mass()
    walked = False
    for _ in range(60):
        sim.step()
        walked |= first(sim).to_outhouse
        if counted(sim, "work_outhouse_poops"):
            break
    npc = first(sim)
    assert walked and counted(sim, "work_outhouse_poops") == 1 and counted(sim, "accidents") == 0
    assert tuple(npc.pos) == toilet and npc.bowel < 0.05 and not npc.to_outhouse   # one tick refilled it
    assert sim.world.poop[toilet] > 0 and counted(sim, "work_outhouse_walk_ticks") >= 1
    assert sim.total_mass() == pytest.approx(start, rel=1e-12)


@pytest.mark.parametrize("engine", ENGINES)
def test_outhouse_poop_emits_no_stink_and_stink_there_spares_only_the_pooper(engine):
    from sim import work
    sim = engine(Config(**LOO))
    toilet = work.outhouse_cell(sim.posts[0][0], 12)
    sim.world.poop[toilet] = 5.0
    sim.world.stink[...] = 0.0
    sim.world.step()
    assert sim.world.stink[toilet] == 0.0
    plain = engine(Config(**O2))
    plain.world.poop[toilet] = 5.0
    plain.world.stink[...] = 0.0
    plain.world.step()
    assert plain.world.stink[toilet] > 0.0
    # Only the NPC that pooped there this tick is spared; camping there isn't safe.
    for s, pooped, hurt in ((sim, True, False), (sim, False, True), (plain, True, True)):
        npc = first(s)
        npc.pos = toilet
        s.relieved = {npc.id} if pooped else set()
        s.world.stink[toilet] = 10.0
        health = npc.health
        s.metabolize([npc] if not isinstance(s, Simulation) else [first(s)], False)
        assert (first(s).health < health) == hurt


def test_bad_outhouse_settings_are_refused():
    for engine in ENGINES:
        with pytest.raises(ValueError):
            engine(Config(**{**LOO, "outhouse_margin": -1}))
    sim = Simulation(Config(**LOO))
    with pytest.raises(ValueError):
        sim.set_rule("outhouses", False)


@pytest.mark.parametrize("engine", ENGINES)
def test_meal_breaks_spread_the_wage_over_the_shift(engine, monkeypatch):
    from sim import work
    meals = []
    real = work.meal
    monkeypatch.setattr(work, "meal", lambda sim, npc, amount: (meals.append((sim.tick, amount)),
                                                                real(sim, npc, amount)))
    sim = still(engine(Config(**{**O2, "meal_breaks": 3})))   # shift 6: meals at offsets 2, 4 and 6
    first(sim).pos = sim.posts[0][0]
    sim.run(19)
    meals.clear()
    sim.run(7)                                              # ticks 20-26: one whole shift at the post
    assert [t for t, _ in meals] == [22, 24, 26]
    assert [a for _, a in meals] == [pytest.approx(1.2 * 2 / 6)] * 3


@pytest.mark.parametrize("engine", ENGINES)
def test_a_meal_is_never_more_than_the_full_wage(engine, monkeypatch):
    from sim import work
    meals = []
    monkeypatch.setattr(work, "meal", lambda sim, npc, amount: meals.append(amount))
    sim = still(engine(Config(**O2)))
    first(sim).pos = sim.posts[0][0]
    sim.run(19)
    first(sim).shift_ticks = 10**9                          # a crafted count
    meals.clear()
    sim.run(7)
    assert meals and max(meals) == pytest.approx(1.2)


def test_bad_meal_and_outhouse_records_are_refused():
    with pytest.raises(ValueError, match="bites"):
        Simulation(Config(**{**O2, "wage": 1e6, "bite_size": 0.2}))
    from sim import work
    from sim.npc import NPC
    npc = NPC.__new__(NPC)
    npc.id, npc.post, npc.frazzled, npc.shift_ticks, npc.to_outhouse = 1, -1, 0, 0, True
    with pytest.raises(ValueError, match="to_outhouse"):
        work.check_worker(npc, 2)


def test_bad_meal_breaks_are_refused():
    for kw in (dict(meal_breaks=0), dict(meal_breaks=7)):
        with pytest.raises(ValueError, match="meal_breaks"):
            Simulation(Config(**{**O2, **kw}))

