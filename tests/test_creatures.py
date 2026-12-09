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
    with pytest.raises(ValueError):
        Simulation(Config(**{**BASE, **kw}))


def test_no_creatures_by_default():
    sim = Simulation(Config(size=8, initial_npcs=4, seed=1))
    sim.run(5)
    assert sim.creatures == [] and creatures.kinds(sim.cfg) == []
