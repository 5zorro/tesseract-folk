"""The memory gym's measure (scripts/g1_gym.py, relay item G1a): a worker standing on the chimed
station while the task can be worked counts a hit; on the other station, a wrong."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from sim import Config, Simulation, sandbox  # noqa: E402
from test_sandbox import BASE, Do  # noqa: E402

import g1_gym  # noqa: E402

GYM = {**BASE, "sandbox_chime": True, "sandbox_chime_delay": 3, "sandbox_task_ticks": 4, "sandbox_gap": 50}


def run(target: str) -> dict:
    sim = Simulation(Config(**GYM))
    npc = sim.npcs[0]
    npc.pos = tuple(sim.posts[0][0])
    watch = g1_gym.ChimeWatch(sim)
    sim.overrides = {npc.id: Do("stay")}
    sim.step()                                     # tick 1: the chime
    watch.after_tick()
    st = sim.tasks[0][sandbox.STATION]
    k = st if target == "named" else 1 - st
    sim.npcs[0].pos = sandbox.station_cell(sim.cfg, sim.posts[0][0], k)
    for _ in range(10):
        sim.step()
        watch.after_tick()
    return watch.result()


def test_standing_on_the_named_station_is_a_hit():
    r = run("named")
    assert r["chimes"] == 1 and r["worker_events"] == 1 and r["hits"] == 1 and r["wrongs"] == 0
    assert r["mem_n"] > 0                          # on-shift memory sampled for the clamp


def test_standing_on_the_other_station_is_a_wrong():
    r = run("other")
    assert r["worker_events"] == 1 and r["hits"] == 0 and r["wrongs"] == 1
