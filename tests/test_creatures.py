"""Creatures (docs/plan-hunting.md slice HU1, sim/creatures.py): bodies from the soil, topped up
per kind, scripted moves that respect walls, and a fleeing kind. Both engines agree on them in
tests/test_engines.py; here, the rules one at a time."""
import json

import numpy as np
import pytest

from sim import Config, Simulation, creatures
from sim.reference import ReferenceSimulation
from sim.snapshot import load_snapshot, save_snapshot

ENGINES = [Simulation, ReferenceSimulation]
BASE = dict(size=10, initial_npcs=8, min_population=4, seed=4, creature_counts="4+3")


def counts(sim) -> list[int]:
    return [sum(c.kind == k for c in sim.creatures) for k in range(len(creatures.kinds(sim.cfg)))]


@pytest.mark.parametrize("engine", ENGINES)
def test_each_kind_is_topped_up_from_the_soil(engine):
    sim = engine(Config(**BASE))
    assert sim.creatures == []                               # they appear after the first tick
    twin = engine(Config(**{**BASE, "creature_counts": ""}))     # the same world without creatures
    sim.step()
    twin.step()
    assert counts(sim) == [4, 3]
    assert sum(c.body for c in sim.creatures) == pytest.approx(7 * sim.cfg.creature_body, rel=1e-12)
    assert twin.world.soil.sum() - sim.world.soil.sum() == pytest.approx(7 * sim.cfg.creature_body, rel=1e-9)
    assert all(c.health == sim.cfg.creature_health for c in sim.creatures)
    assert [c.id for c in sim.creatures] == list(range(7)) and sim.next_creature_id == 7
    sim.creatures = [c for c in sim.creatures if c.kind == 1][1:]   # as a kill will (HU2): body gone with them
    sim.step()
    assert counts(sim) == [4, 3] and sim.next_creature_id == 12


@pytest.mark.parametrize("dims", [2, 4])
def test_mass_stays_exact_with_creatures(dims):
    kw = dict(dims=4, size=5, food_growth_rate=0.005) if dims == 4 else {}
    sim = Simulation(Config(**{**BASE, **kw, "mass_plug_every": 0}))
    start = sim.total_mass()
    sim.run(5000 if dims == 2 else 2000)
    assert sim.creatures and sim.total_mass() == pytest.approx(start, rel=1e-10)


@pytest.mark.parametrize("engine", ENGINES)
def test_a_short_soil_makes_new_creatures_wait(engine):
    sim = engine(Config(**BASE))
    sim.world.soil[...] = 0.0
    sim.world.food[...] = 0.0
    sim.step()
    assert sim.creatures == [] and sim.stats.window["creature_spawns_waiting"] >= 1


@pytest.mark.parametrize("engine", ENGINES)
def test_moves_keep_to_open_cells_and_the_kinds_schedule(engine):
    sim = engine(Config(**{**BASE, "walls": "rooms", "size": 12}))
    sim.step()
    seen = {c.id: c.cell for c in sim.creatures}
    for _ in range(60):
        sim.step()
        for c in sim.creatures:
            assert not sim.world.blocked(c.cell)
            if c.id in seen and c.cell != seen[c.id]:
                _, every, _ = creatures.kinds(sim.cfg)[c.kind]
                assert (sim.tick + c.id) % every == 0, "moved off its kind's schedule"
                assert c.cell in sim.world.adjacent(seen[c.id]), "moved more than one step"
            seen[c.id] = c.cell


class Stub:
    """Just what creatures.step reads, for one creature beside hand-placed NPC cells."""
    def __init__(self, cfg, kind, cell):
        sim = Simulation(cfg, populate=False)
        self.cfg, self.world, self.keys, self.stats, self.tick = cfg, sim.world, sim.keys, sim.stats, 0
        self.creatures = [creatures.Creature(0, kind, cell, 1.0, 1.0)]
        self.next_creature_id = 1


def test_a_fleeing_kind_steps_away_from_npcs_beside_it():
    cfg = Config(**{**BASE, "creature_counts": "0+1", "creature_move_every": "1+1"})
    stub = Stub(cfg, kind=1, cell=(5, 5))
    npcs = {(6, 5), (5, 6)}                    # east and north of it
    creatures.step(stub, npcs)
    assert stub.creatures[0].cell in {(4, 5), (5, 4)}      # the two neighbours away from both
    assert stub.stats.window["creature_flights"] == 1


def test_a_kind_that_doesnt_flee_steps_anywhere():
    cfg = Config(**{**BASE, "creature_counts": "1+0", "creature_move_every": "1+1"})
    went = set()
    for tick in range(40):
        stub = Stub(cfg, kind=0, cell=(5, 5))
        stub.tick = tick
        creatures.step(stub, {(6, 5), (5, 6)})
        went.add(stub.creatures[0].cell)
    assert went == {(6, 5), (4, 5), (5, 6), (5, 4)}


def test_creatures_resume_from_a_snapshot(tmp_path):
    sim = Simulation(Config(**{**BASE, "walls": "border"}))
    sim.run(40)
    save_snapshot(sim, tmp_path / "s")
    back = load_snapshot(tmp_path / "s")
    assert back.creatures == sim.creatures and back.next_creature_id == sim.next_creature_id
    sim.run(50)
    back.run(50)
    assert back.creatures == sim.creatures
    assert np.array_equal(back.world.soil, sim.world.soil)


@pytest.mark.parametrize("bad", [
    lambda s: s["creatures"]["creatures"][0].__setitem__(1, 5),           # a kind the world doesn't have
    lambda s: s["creatures"]["creatures"][0].__setitem__(2, 99),          # off the map
    lambda s: s["creatures"]["creatures"][0].__setitem__(4, float("nan")),  # body not a number
    lambda s: s["creatures"].__setitem__("next_id", 0),                   # ids past next_id
    lambda s: s["creatures"]["creatures"][0].append(1.0),                 # a row too long
    lambda s: s["creatures"].__setitem__("next_id", -5),                  # review 2026-12-08 (F4)
    lambda s: s["creatures"]["creatures"][0].__setitem__(5, -7.0),        # dead health: a live world has none
    lambda s: s["creatures"]["creatures"][0].__setitem__(0, 0.5),         # a fractional id
])
def test_a_bad_saved_creature_is_refused(tmp_path, bad):
    sim = Simulation(Config(**BASE))
    sim.run(3)
    path = save_snapshot(sim, tmp_path / "s")
    state = json.loads((path / "state.json").read_text())
    bad(state)
    (path / "state.json").write_text(json.dumps(state))
    with pytest.raises(ValueError):
        load_snapshot(path)


def test_saved_creatures_need_a_world_with_creatures(tmp_path):
    sim = Simulation(Config(**BASE))
    sim.run(3)
    path = save_snapshot(sim, tmp_path / "s")
    state = json.loads((path / "state.json").read_text())
    state["config"]["creature_counts"] = ""
    (path / "state.json").write_text(json.dumps(state))
    with pytest.raises(ValueError, match="without creature_counts"):
        load_snapshot(path)


@pytest.mark.parametrize("kw", [
    dict(creature_counts="4+3", creature_move_every="3"),        # one entry short
    dict(creature_counts="4+x"),
    dict(creature_counts="4+3", creature_move_every="0+1"),
    dict(creature_counts="4+3", creature_flees="2+1"),
    dict(creature_counts="4+3", creature_body=0.0),
    dict(creature_counts="-1+3"),
])
def test_bad_creature_settings_are_refused(kw):
    with pytest.raises(ValueError, match="creature|must"):
        Simulation(Config(**{**BASE, **kw}))


def test_no_creatures_by_default():
    sim = Simulation(Config(size=8, initial_npcs=4, seed=1))
    sim.run(5)
    assert sim.creatures == [] and creatures.kinds(sim.cfg) == []


# ------------------------------------------------------------------ hunting (HU2)
HUNT = dict(BASE, initial_npcs=1, min_population=0, creature_counts="1+0", hunting=True, creature_move_every="1000+1",
            strike_damage=0.5, carry_capacity=10.0)


class Do:
    def __init__(self, name):
        self.name = name

    def decide(self, sim, npc, obs):
        return sim.actions.index(self.name)


def beside(sim):
    """The one NPC, stood next to the first creature (after the first tick made it)."""
    sim.step()
    npc, c = sim.npcs[0], sim.creatures[0]
    npc.pos = sim.world.adjacent(c.cell)[0]
    return npc, c


@pytest.mark.parametrize("engine", ENGINES)
def test_two_strikes_kill_and_the_body_goes_into_the_pack(engine):
    sim = engine(Config(**HUNT))
    assert sim.actions[-1] == "strike"
    npc, c = beside(sim)
    body, pack, mass = c.body, float(np.sum(npc.inventory)), sim.total_mass()
    each = np.array(npc.inventory, dtype=float)
    sim.overrides = {npc.id: Do("strike")}
    sim.step()
    assert sim.creatures[0].health == pytest.approx(0.5) and sim.stats.window["strikes"] >= 1
    sim.step()
    npc = sim.npcs[0]
    assert all(x.id != c.id for x in sim.creatures)                  # gone (a new one is topped up)
    assert float(np.sum(npc.inventory)) - pack == pytest.approx(body, rel=1e-12)
    assert np.allclose(np.asarray(npc.inventory) - each, body / each.size)   # split evenly across the food types
    assert sim.stats.window["kills"] == 1 and sim.stats.window["kills_0"] == 1
    assert sim.total_mass() == pytest.approx(mass, rel=1e-12)


@pytest.mark.parametrize("engine", ENGINES)
def test_what_doesnt_fit_the_pack_becomes_poop(engine):
    sim = engine(Config(**{**HUNT, "carry_capacity": 0.25, "strike_damage": 1.0}))
    npc, c = beside(sim)
    cell, poop, mass = c.cell, float(sim.world.poop[c.cell]), sim.total_mass()
    sim.overrides = {npc.id: Do("strike")}
    sim.step()
    assert float(np.sum(sim.npcs[0].inventory)) == pytest.approx(0.25)
    assert sim.stats.window["kill_poop"] == pytest.approx(0.75)
    assert sim.total_mass() == pytest.approx(mass, rel=1e-12)


@pytest.mark.parametrize("engine", ENGINES)
def test_a_strike_at_nothing_is_refused_and_still_costs(engine):
    sim = engine(Config(**{**HUNT, "attack_effort": 3.0}))
    npc, c = beside(sim)
    npc.pos = tuple((v + 4) % sim.cfg.size for v in c.cell)          # far from it
    before = np.array(sim.npcs[0].nutrients, dtype=float)
    sim.overrides = {npc.id: Do("strike")}
    sim.step()
    assert sim.stats.window["strikes_refused"] == 1 and sim.creatures[0].health == sim.cfg.creature_health
    spent = before - np.asarray(sim.npcs[0].nutrients)
    assert np.all(spent >= 3.0 * sim.cfg.nutrient_decay - 1e-12)     # the effort, on top of the tick's decay


def test_the_weakest_creature_in_reach_is_struck_first():
    sim = Simulation(Config(**{**HUNT, "creature_counts": "2+0"}))
    npc, a = beside(sim)
    b = sim.creatures[1]
    b.cell, b.health = npc.pos, 0.4                                   # on the NPC's own cell, weaker
    sim.overrides = {npc.id: Do("strike")}
    sim.step()
    assert all(x.id != b.id for x in sim.creatures) and a.health == sim.cfg.creature_health


@pytest.mark.parametrize("engine", ENGINES)
def test_the_scent_and_relative_level_point_at_creatures(engine):
    sim = engine(Config(**HUNT))
    npc, c = beside(sim)
    sim.overrides = {npc.id: Do("stay")}                              # no strikes: the creature stays level 0
    for _ in range(20):
        sim.step()
    npc = sim.npcs[0]
    npc.pos = tuple((v + 3) % sim.cfg.size if i == 0 else v for i, v in enumerate(sim.creatures[0].cell))
    layout = Simulation(Config(**HUNT)).sense_layout()["creatures"]
    s = creatures.sense(sim, npc)
    assert s.size == layout.stop - layout.start == 2 + sim.cfg.dims
    assert 0 < s[0] < 1                                               # smells something
    assert s[1] < 0                                                   # axis 0: stronger toward -1 (the creature)
    own = creatures.level(sim.cfg, npc.health, npc.body)
    assert s[-1] == pytest.approx(0.0 - own)                         # default creature: level 0


def test_level_is_log2_of_health_times_body():
    cfg = Config(**HUNT)
    assert creatures.level(cfg, 1.0, 1.0) == 0.0 and creatures.level(cfg, 1.0, 4.0) == 2.0
    assert creatures.level(cfg, 0.0, 1.0) == pytest.approx(np.log2(creatures.LEVEL_FLOOR))


def test_hunting_needs_creatures_and_is_off_by_default():
    with pytest.raises(ValueError, match="needs creatures"):
        Simulation(Config(size=8, initial_npcs=2, hunting=True))
    plain = Simulation(Config(**{**BASE, "hunting": False}))
    assert "strike" not in plain.actions and plain.creature_scent is None
    assert Simulation(Config(**HUNT)).n_inputs == Simulation(Config(**{**HUNT, "hunting": False})).n_inputs + 2 + 2


def test_hunting_resumes_from_a_snapshot(tmp_path):
    sim = Simulation(Config(**{**HUNT, "initial_npcs": 6, "creature_counts": "3+2"}))
    sim.run(30)
    save_snapshot(sim, tmp_path / "s")
    back = load_snapshot(tmp_path / "s")
    assert np.array_equal(back.creature_scent, sim.creature_scent)
    sim.run(40)
    back.run(40)
    assert back.creatures == sim.creatures and np.array_equal(back.creature_scent, sim.creature_scent)


@pytest.mark.parametrize("engine", ENGINES)
def test_two_hunters_on_one_creature_the_killing_blow_takes_the_body(engine):
    sim = engine(Config(**{**HUNT, "initial_npcs": 2}))
    sim.step()
    c = sim.creatures[0]
    a, b = sim.npcs[0], sim.npcs[1]
    a.pos, b.pos = sim.world.adjacent(c.cell)[0], sim.world.adjacent(c.cell)[1]
    packs = {n.id: float(np.sum(n.inventory)) for n in (a, b)}
    sim.overrides = {a.id: Do("strike"), b.id: Do("strike")}
    sim.step()                                          # 0.5 + 0.5: the second strike in priority order kills
    gains = sorted(float(np.sum(n.inventory)) - packs[n.id] for n in sim.npcs)
    assert sim.stats.window["kills"] == 1 and sim.stats.window["strikes"] == 2
    assert gains[0] == pytest.approx(0.0, abs=1e-12) and gains[1] == pytest.approx(sim.cfg.creature_body)


@pytest.mark.parametrize("posts", [0, 1])
def test_a_brain_from_before_hunting_keeps_its_weights_on_its_own_inputs(posts):
    """Review 2026-12-08 (F1): queue_start must count the creature senses, or an old queue
    brain's weights land on the wrong inputs (with posts) or the pool is refused (without)."""
    from sim.nursery import queue_start, seed_brains
    base = dict(size=8, initial_npcs=2, reaction_queue=2, eat_pack_action=True, n_posts=posts, creature_counts="2+2")
    old_sim, new_sim = Simulation(Config(**base)), Simulation(Config(**base, hunting=True))
    assert queue_start(new_sim) == new_sim.sense_layout()["queue"].start
    old = old_sim.npcs[0].brain
    seed_brains(new_sim, [{"fitness": 1.0, "generation": 0, "rate": 0.0, "lineage": 0.0, "brain": old}])
    got = new_sim.npcs[0].brain
    lo, ln = old_sim.sense_layout(), new_sim.sense_layout()
    a_old, a_new = old_sim.n_actions, new_sim.n_actions
    for name, s in lo.items():
        if name == "queue":
            for k in range(2):                         # each queued slot's block gains the strike column
                was = old.w1[:, s.start + k * a_old: s.start + (k + 1) * a_old]
                now = got.w1[:, ln[name].start + k * a_new: ln[name].start + k * a_new + a_old]
                assert np.array_equal(was, now)
        else:
            assert np.array_equal(old.w1[:, s], got.w1[:, ln[name]]), name
    assert not got.w1[:, ln["creatures"]].any()


def test_a_bad_kind_list_names_what_it_got():
    with pytest.raises(ValueError, match=r"joined by '\+', got '4\+x'"):
        Simulation(Config(**{**BASE, "creature_counts": "4+x"}))
