"""Potty pain (5zorro, 2026-11-28, relay item D; Config.potty_pain): a poop that
lands in the poop pool outside an outhouse hurts the pooper for potty_pain_ticks
ticks, cause "potty". Off by default."""
import pytest

from sim import Config, Simulation
from sim.reference import ReferenceSimulation

ENGINES = [Simulation, ReferenceSimulation]
BASE = dict(size=12, initial_npcs=1, min_population=0, seed=5, compost_holes=True, compost_hole_ticks=10,
            potty_pain=0.01, potty_pain_ticks=4, stink_damage=0.0)


class Do:
    def __init__(self, name):
        self.name = name

    def decide(self, sim, npc, obs):
        return sim.actions.index(self.name)


def act(sim, npc, name):
    sim.overrides = {npc.id: Do(name)}
    sim.step()


def potty_damage(npc):
    return dict(npc.damage).get("potty", 0.0)


def test_off_by_default():
    assert Config().potty_pain == 0.0


@pytest.mark.parametrize("engine", ENGINES)
def test_a_poop_outside_a_hole_hurts_for_its_ticks(engine):
    sim = engine(Config(**BASE))
    npc = sim.npcs[0]
    npc.bowel = 0.2
    act(sim, npc, "poop")
    assert npc.potty == BASE["potty_pain_ticks"] - 1          # the poop's own tick counts
    assert potty_damage(npc) == pytest.approx(BASE["potty_pain"])
    sim.overrides = {npc.id: Do("stay")}
    sim.run(BASE["potty_pain_ticks"] - 1)
    assert npc.potty == 0
    assert potty_damage(npc) == pytest.approx(BASE["potty_pain"] * BASE["potty_pain_ticks"])
    sim.run(3)
    assert potty_damage(npc) == pytest.approx(BASE["potty_pain"] * BASE["potty_pain_ticks"])


@pytest.mark.parametrize("engine", ENGINES)
def test_a_poop_into_a_hole_doesnt_hurt(engine):
    sim = engine(Config(**BASE))
    npc = sim.npcs[0]
    act(sim, npc, "dig")
    npc.bowel = 0.2
    act(sim, npc, "poop")
    assert npc.potty == 0 and potty_damage(npc) == 0.0


@pytest.mark.parametrize("engine", ENGINES)
def test_an_accident_hurts_too(engine):
    sim = engine(Config(**BASE))
    npc = sim.npcs[0]
    npc.bowel = sim.cfg.bowel_capacity
    act(sim, npc, "stay")
    assert npc.bowel == 0.0 and npc.potty == BASE["potty_pain_ticks"] - 1


@pytest.mark.parametrize("engine", ENGINES)
def test_off_means_no_counter(engine):
    sim = engine(Config(**{**BASE, "potty_pain": 0.0}))
    npc = sim.npcs[0]
    npc.bowel = 0.2
    act(sim, npc, "poop")
    assert npc.potty == 0 and potty_damage(npc) == 0.0


@pytest.mark.parametrize("bad", [dict(potty_pain=-0.1), dict(potty_pain=float("nan")), dict(potty_pain_ticks=0),
                                 dict(potty_pain_ticks=2.5)])
def test_bad_settings_are_refused(bad):
    with pytest.raises(ValueError):
        Simulation(Config(**{**BASE, **bad}))


@pytest.mark.parametrize("engine", ENGINES)
def test_a_new_poop_restarts_the_count(engine):
    sim = engine(Config(**BASE))
    npc = sim.npcs[0]
    npc.bowel = 0.2
    act(sim, npc, "poop")
    act(sim, npc, "stay")
    assert npc.potty == BASE["potty_pain_ticks"] - 2
    npc.bowel = 0.2
    act(sim, npc, "poop")
    assert npc.potty == BASE["potty_pain_ticks"] - 1


@pytest.mark.parametrize("engine", ENGINES)
def test_an_outhouse_poop_doesnt_hurt(engine):
    import numpy as np
    sim = engine(Config(**{**BASE, "n_posts": 1, "outhouses": True, "workers_per_post": 0}))
    npc = sim.npcs[0]
    quiet = np.argwhere(sim.world.quiet)
    assert len(quiet)
    npc.pos = tuple(int(v) for v in quiet[0])
    npc.bowel = 0.2
    act(sim, npc, "poop")
    assert npc.potty == 0 and potty_damage(npc) == 0.0


def test_a_fractional_snapshot_count_is_refused():
    from sim.snapshot import load_snapshot, save_snapshot
    import json, tempfile
    from pathlib import Path
    sim = Simulation(Config(**BASE))
    with tempfile.TemporaryDirectory() as d:
        save_snapshot(sim, d)
        state = json.loads((Path(d) / "state.json").read_text())
        state["npcs"][0]["potty"] = 2.5
        (Path(d) / "state.json").write_text(json.dumps(state))
        with pytest.raises(ValueError):
            load_snapshot(d)
