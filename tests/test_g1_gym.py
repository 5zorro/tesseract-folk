"""The memory gym's measure (scripts/g1_gym.py, relay item G1a): a worker standing on the chimed
station while the task can be worked counts a hit; on the other station, a wrong."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from sim import Config, Simulation, sandbox  # noqa: E402
from sim.brain import Brain  # noqa: E402
from sim.nursery import entry_to_dict  # noqa: E402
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


def test_the_deaf_version_silences_the_chime_buffer_too(tmp_path):
    """G2b: with the chime buffer on, the deaf version zeroes the chime and buffer senses (the last 4)."""
    rules = {**GYM, "sandbox_chime_memory": 6}
    sim = Simulation(Config(**{**rules, "initial_npcs": 2}))
    wired = [Brain(np.ones_like(b.w1), b.b1, b.w2, b.b2, b.memory, b.worker)   # every input wired, chime and
             for b in (n.brain for n in sim.npcs)]                              # buffer too
    pool = [{"brain": b, "fitness": 0.0, "generation": 0} for b in wired]
    (tmp_path / "state.json").write_text(json.dumps({"hall_of_fame": [entry_to_dict(e) for e in pool], "npcs": []}))
    out = g1_gym.versions(str(tmp_path), rules, 2, trained=True)
    deaf, trained = out[0][2], out[1][2]
    assert np.all(deaf.w1[:, -4:] == 0) and np.all(deaf.w1[:, :-4] == 1.0) and np.all(trained.w1 == 1.0)


@pytest.mark.parametrize("dims", [2, 4])
def test_per_npc_chimes_are_each_workers_own(dims):
    """G3's rerun (sandbox_per_npc): each worker's own task chimes to it alone; standing on one's own named
    station is a hit, on one's own other station a wrong, whatever the other worker's task names."""
    sim = Simulation(Config(**{**GYM, "dims": dims, "initial_npcs": 2, "sandbox_per_npc": True}))
    watch = g1_gym.ChimeWatch(sim)
    for npc in sim.npcs:
        npc.pos = tuple(sim.posts[0][0])
    sim.overrides = {npc.id: Do("stay") for npc in sim.npcs}
    for _ in range(5):                             # until both workers' own chimes have sounded
        sim.step()
        watch.after_tick()
        if watch.events_seen >= 2:
            break
    assert watch.events_seen == 2 and all(int(n.post) == 0 for n in sim.npcs)
    a, b = sim.npcs
    for npc, k in ((a, 0), (b, 1)):                # a on its named station, b on its other one
        st = sim.npc_tasks[int(npc.id)][sandbox.STATION]
        npc.pos = sandbox.station_cell(sim.cfg, sim.posts[0][0], st if k == 0 else 1 - st)
    for _ in range(10):
        sim.step()
        watch.after_tick()
    r = watch.result()
    assert r["chimes"] == 2 and r["worker_events"] == 2 and r["hits"] == 1 and r["wrongs"] == 1
