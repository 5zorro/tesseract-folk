"""The loiter world (relay item LW, 5zorro 2026-12-06; docs/plan-occupations.md slice O5 "O5L"): the ring
around the sandbox area (sandbox_margin), moving shift places (post_moves) and the too-far pain
(post_far_pain, post_far_distance). Both engines; the engines' exact agreement is tests/test_engines.py."""
import numpy as np
import pytest

from sim import Config, Simulation, sandbox, work
from sim.reference import ReferenceSimulation

ENGINES = [Simulation, ReferenceSimulation]
BASE = dict(size=12, initial_npcs=1, min_population=0, seed=5, n_posts=1, adult_age=0, workers_per_post=0,
            day_length=40, shift_length=15, forced_share=0.0, walk_to_shift=False, wage_rule="pack", wage=1.5,
            meal_breaks=1, eat_pack_action=True, carry_capacity=10.0, sandbox=True, sandbox_task_ticks=4,
            sandbox_gap=2, sandbox_wage=0.5)


class Do:
    def __init__(self, name):
        self.name = name

    def decide(self, sim, npc, obs):
        return sim.actions.index(self.name)


def counted(sim, name):
    return sum(h.get(name, 0) for h in sim.stats.history) + sim.stats.window.get(name, 0)


def stay(sim, npc, ticks=1):
    sim.overrides = {npc.id: Do("stay")}
    for _ in range(ticks):
        sim.step()


def offset_cell(sim, d0, d1):
    """The post's cell moved d0 along axis 0 and d1 along axis 1 (wrapped)."""
    cell = list(sim.posts[0][0])
    cell[0] = (cell[0] + d0) % sim.cfg.size
    cell[1] = (cell[1] + d1) % sim.cfg.size
    return tuple(cell)


# ------------------------------------------------------------------ LW1: the ring
def test_ring_is_in_the_area_and_keeps_the_stations():
    cfg = Config(**{**BASE, "sandbox_margin": 1})
    post = (5, 5)
    assert sandbox.station_cell(cfg, post, 0) == post and sandbox.station_cell(cfg, post, 1) == (6, 7)
    for d0, d1 in [(-1, -1), (-1, 3), (2, 0), (2, 3), (0, -1)]:
        assert sandbox.in_area(cfg, (5 + d0, 5 + d1), post), (d0, d1)
    for d0, d1 in [(-2, 0), (3, 0), (0, -2), (0, 4)]:
        assert not sandbox.in_area(cfg, (5 + d0, 5 + d1), post), (d0, d1)
    rows = sandbox.in_area(cfg, np.array([[4, 4], [3, 4]]), np.array([post, post]))
    assert rows.tolist() == [True, False]
    plain = Config(**BASE)
    assert not sandbox.in_area(plain, (4, 4), post)            # 0 = no ring, as before


@pytest.mark.parametrize("bad, match", [(dict(sandbox_margin=-1), "sandbox_margin"),
                                        (dict(sandbox_margin=0.5), "sandbox_margin"),
                                        (dict(sandbox_margin=2), "wider than half")])   # 3 + 4 > 12 // 2
def test_ring_settings_are_checked(bad, match):
    with pytest.raises(ValueError, match=match):
        Simulation(Config(**{**BASE, **bad}))


@pytest.mark.parametrize("engine", ENGINES)
def test_the_ring_counts_as_at_the_post(engine):
    """On the ring a worker is within reach (the sense, the shift's ticks); off shift, post pain hurts there."""
    sim = engine(Config(**{**BASE, "sandbox_margin": 1, "post_pain": 0.02}))
    npc = sim.npcs[0]
    npc.pos = offset_cell(sim, -1, -1)                          # the ring's corner: no station
    stay(sim, npc)                                              # tick 1: on shift
    npc = sim.npcs[0]
    obs = sim.sense_at(npc, npc.pos)                            # this cell's senses (both engines)
    start = len(obs) - work.work_inputs(sim.cfg)
    assert obs[start + 3] == 1.0                                # the within-reach sense
    assert npc.shift_ticks == 1
    stay(sim, npc, 15)                                          # to tick 16: off shift
    assert counted(sim, "work_pain_ticks") >= 1
