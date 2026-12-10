"""Sandbox duties (plan-occupations O5a; sim/sandbox.py): an occupation area with two
stations, decaying-timer tasks a script opens on shift, the `sandbox` action that works
them, and the wage it adds. Both engines, 2D and 4D."""
import numpy as np
import pytest

from sim import Config, Simulation
from sim import sandbox
from sim.brain import Brain
from sim.nursery import add_new_outputs
from sim.reference import ReferenceSimulation
from sim.snapshot import load_snapshot, save_snapshot
from sim.work import work_inputs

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


def setup(engine, **extra):
    sim = engine(Config(**{**BASE, **extra}))
    npc = sim.npcs[0]
    npc.pos = tuple(sim.posts[0][0])
    return sim, npc


def act(sim, npc, name):
    sim.overrides = {npc.id: Do(name)}
    sim.step()


def test_off_by_default():
    plain = Simulation(Config(size=8, initial_npcs=1, n_posts=1))
    assert "sandbox" not in plain.actions
    on = Simulation(Config(**{**BASE, "compost_holes": True}))
    assert on.actions[-3:] == ["eat_pack", "dig", "sandbox"]
    assert work_inputs(on.cfg) == work_inputs(plain.cfg) + 2 + on.cfg.dims
    assert on.n_inputs == Simulation(Config(**{**BASE, "compost_holes": True, "sandbox": False})).n_inputs + 4


@pytest.mark.parametrize("bad, match", [(dict(n_posts=0), "needs posts"), (dict(dims=1, size=12), "dims >= 2"),
                                        (dict(wage_rule="clean"), "wage_rule"),
                                        (dict(sandbox_width=1, sandbox_depth=1), "at least 2 cells"),
                                        (dict(sandbox_task_ticks=0), "sandbox_task_ticks"),
                                        (dict(sandbox_wage=-1.0), "sandbox_wage"),
                                        (dict(sandbox_effort=-1.0), "sandbox_effort"),
                                        (dict(size=5, dims=4, sandbox_depth=3), "wider than half")])
def test_settings_are_checked(bad, match):
    with pytest.raises(ValueError, match=match):
        Simulation(Config(**{**BASE, **bad}))


def test_area_and_stations_2d_and_4d():
    cfg = Config(**BASE)
    post = (11, 0)
    assert sandbox.station_cell(cfg, post, 0) == post
    assert sandbox.station_cell(cfg, post, 1) == (0, 2)             # wraps on axis 0
    assert sandbox.in_area(cfg, (0, 2), post) and sandbox.in_area(cfg, (11, 1), post)
    assert not sandbox.in_area(cfg, (10, 0), post) and not sandbox.in_area(cfg, (11, 3), post)
    rows = sandbox.in_area(cfg, np.array([[0, 2], [1, 2]]), np.array([post, post]))
    assert rows.tolist() == [True, False]
    cfg4 = Config(**{**BASE, "dims": 4, "size": 8})
    p4 = (1, 1, 1, 1)
    assert sandbox.station_cell(cfg4, p4, 1) == (2, 3, 1, 1)
    assert sandbox.in_area(cfg4, (2, 3, 1, 1), p4) and not sandbox.in_area(cfg4, (2, 3, 1, 2), p4)


@pytest.mark.parametrize("engine", ENGINES)
def test_tasks_open_expire_and_alternate(engine):
    sim, npc = setup(engine)
    act(sim, npc, "stay")                          # tick 1: the shift's first tick (tick 0 never runs)
    assert sim.tasks[0][:2] == [0, 1] and counted(sim, "sandbox_opened") == 1
    for _ in range(3):
        act(sim, npc, "stay")                      # ticks 2-4: still open (4 ticks with tick 1)
    assert sim.tasks[0][0] == 0
    act(sim, npc, "stay")                          # tick 5: expired; the gap is 2 ticks
    assert sim.tasks[0][0] == -1 and counted(sim, "sandbox_expired") == 1
    act(sim, npc, "stay")
    act(sim, npc, "stay")                          # tick 7: the next one, at station 1
    assert sim.tasks[0][:2] == [1, 7] and counted(sim, "sandbox_opened") == 2
    while sim.tick < 15:
        act(sim, npc, "stay")                      # tick 15 is off shift: nothing open
    assert sim.tasks[0][0] == -1


@pytest.mark.parametrize("engine", ENGINES)
def test_working_a_task_pays_with_the_wage_and_conserves_mass(engine):
    sim, npc = setup(engine)
    twin, other = setup(engine, sandbox_wage=0.0)
    for s, n in ((sim, npc), (twin, other)):
        act(s, n, "stay")
        act(s, n, "sandbox")                       # on station 0 with its task open
    assert counted(sim, "sandbox_done") == 1 and sim.sandbox_done == {npc.id: 1}
    assert sim.tasks[0][0] == -1 and sim.tasks[0][2] == 2 + 1 + 2   # the gap starts the next tick
    act(sim, npc, "sandbox")                       # nothing open: refused
    assert counted(sim, "sandbox_refused") == 1
    total = sim.total_mass()
    while sim.tick < 16:                           # tick 16: paid for the shift (15 ticks)
        act(sim, npc, "stay")
        act(twin, other, "stay")
    assert abs(sim.total_mass() - total) < 1e-9
    assert sim.sandbox_done == {}
    assert float(npc.inventory.sum()) == pytest.approx(float(other.inventory.sum()) + 0.5, abs=1e-6)


@pytest.mark.parametrize("engine", ENGINES)
def test_effort_costs_every_press_done_or_refused(engine):
    """Card G2-a option a (5zorro 2026-12-02): a press burns sandbox_effort extra ticks of hunger."""
    sim, npc = setup(engine, sandbox_effort=2.0)
    twin, other = setup(engine)
    cost = 2.0 * sim.cfg.nutrient_decay
    for s, n in ((sim, npc), (twin, other)):
        act(s, n, "stay")
    act(sim, npc, "sandbox")                       # on station 0 with its task open: done
    act(twin, other, "sandbox")
    assert counted(sim, "sandbox_done") == counted(twin, "sandbox_done") == 1
    np.testing.assert_allclose(npc.nutrients, other.nutrients - cost, atol=1e-12)
    act(sim, npc, "sandbox")                       # nothing open: refused, and still costs
    act(twin, other, "sandbox")
    assert counted(sim, "sandbox_refused") == 1
    np.testing.assert_allclose(npc.nutrients, other.nutrients - 2 * cost, atol=1e-12)
    total = sim.total_mass()
    act(sim, npc, "sandbox")
    assert abs(sim.total_mass() - total) < 1e-9    # nutrients are levels, not mass


@pytest.mark.parametrize("engine", ENGINES)
def test_effort_costs_a_press_without_a_post_and_stops_at_zero(engine):
    """Check e's largest share of presses was by NPCs with no post: those cost too; nutrients never go below 0."""
    sim, npc = setup(engine, sandbox_effort=2.0)
    act(sim, npc, "stay")
    cost = 2.0 * sim.cfg.nutrient_decay
    npc.post = -1
    before = np.array(npc.nutrients, dtype=float)
    assert not sandbox.act(sim, npc)
    np.testing.assert_allclose(npc.nutrients, before - cost, atol=1e-12)
    npc.nutrients[:] = cost / 2
    sandbox.act(sim, npc)
    assert (np.asarray(npc.nutrients) == 0.0).all()


@pytest.mark.parametrize("engine", ENGINES)
def test_the_far_station_is_at_the_post_and_its_task_needs_standing_on_it(engine):
    sim, npc = setup(engine)
    act(sim, npc, "stay")
    act(sim, npc, "stay")
    far = sandbox.station_cell(sim.cfg, sim.posts[0][0], 1)
    npc.pos = far                                  # 1 + 2 steps from the post's cell: not within reach
    for _ in range(5):
        act(sim, npc, "stay")                      # the station-0 task expires at tick 5
    assert counted(sim, "work_post_ticks") == 7    # every shift tick so far counted at the post
    assert sim.tasks[0][:2] == [1, 7]              # station 1's task, opened at tick 7
    act(sim, npc, "sandbox")                       # tick 8: worked from station 1
    assert counted(sim, "sandbox_done") == 1


@pytest.mark.parametrize("engine", ENGINES)
def test_senses_point_to_the_open_task(engine):
    sim, npc = setup(engine)
    act(sim, npc, "stay")
    s = sandbox.sense(sim, npc)
    assert s[0] == 1.0 and s[1] == pytest.approx((1 + 4 - 1) / 4) and np.all(s[2:] == 0)   # standing on it
    npc.pos = (int(npc.pos[0]) + 3) % 12, int(npc.pos[1])
    s = sandbox.sense(sim, npc)
    assert s[2:].tolist() == [-3 / 6, 0.0]


@pytest.mark.parametrize("engine", ENGINES)
def test_snapshot_resumes_with_a_task_open(engine, tmp_path):
    if engine is ReferenceSimulation:
        pytest.skip("snapshots save the array engine")
    sim, npc = setup(engine, initial_npcs=6, min_population=4, seed=9)
    sim.run(30)
    sim.sandbox_done[sim.npcs[0].id] = 2
    save_snapshot(sim, tmp_path / "s")
    back = load_snapshot(tmp_path / "s")
    assert back.tasks == sim.tasks and back.sandbox_done == sim.sandbox_done
    sim.run(60)
    back.run(60)
    assert back.tasks == sim.tasks and back.sandbox_done == sim.sandbox_done
    assert sorted(n.to_dict()["body"] for n in back.npcs) == sorted(n.to_dict()["body"] for n in sim.npcs)


def test_a_brain_from_before_gains_the_sandbox_output():
    off = Simulation(Config(**{**BASE, "sandbox": False}))
    on = Simulation(Config(**BASE))
    old = Brain.random(off.n_inputs, 6, off.brain_spec()[2], np.random.default_rng(1))
    new = add_new_outputs(old, on)
    assert new.n_out == on.brain_spec()[2] and np.all(new.w2[on.actions.index("sandbox")] == 0)


@pytest.mark.parametrize("engine", ENGINES)
def test_the_sandbox_senses_end_the_work_senses(engine):
    sim, npc = setup(engine)
    act(sim, npc, "stay")
    npc.pos = (int(npc.pos[0]) + 1) % 12, int(npc.pos[1]) + 2
    work = Simulation(Config(**BASE)).sense_layout()["work"]
    obs = sim.sense(npc, sim._spatial_index())
    assert np.array_equal(obs[work][-4:], sandbox.sense(sim, npc)) and obs[work][-4] == 1.0


@pytest.mark.parametrize("extra", [{}, dict(reaction_queue=2), dict(worker_net=True)])
def test_a_posts_pool_without_sandbox_seeds_a_sandbox_world(extra):
    from sim.nursery import seed_brains
    old = Simulation(Config(**{**BASE, **extra, "sandbox": False, "initial_npcs": 4}))
    pool = [{"brain": n.brain, "fitness": 0.0, "generation": 0} for n in old.npcs]
    new = Simulation(Config(**{**BASE, **extra, "initial_npcs": 4}))
    seed_brains(new, pool)
    brain = new.npcs[0].brain
    assert brain.n_in == new.n_inputs and brain.n_out == new.brain_spec()[2]
    assert np.all(brain.w1[:, -4:] == 0)              # the sandbox senses come in at zero weight


@pytest.mark.parametrize("engine", ENGINES)
def test_the_bonus_pays_at_wage_zero(engine):
    sim, npc = setup(engine, wage=0.0)
    act(sim, npc, "stay")
    act(sim, npc, "sandbox")
    total = sim.total_mass()
    while sim.tick < 16:
        act(sim, npc, "stay")
    assert sim.sandbox_done == {} and float(npc.inventory.sum()) == pytest.approx(0.5, abs=1e-6)
    assert abs(sim.total_mass() - total) < 1e-9


@pytest.mark.parametrize("engine", ENGINES)
def test_a_task_open_at_the_shifts_end_is_counted_unfinished(engine):
    sim, npc = setup(engine, sandbox_task_ticks=30)
    while sim.tick < 15:
        act(sim, npc, "stay")
    assert counted(sim, "sandbox_unfinished") == 1 and counted(sim, "sandbox_opened") == 1


@pytest.mark.parametrize("engine", ENGINES)
def test_tallies_of_the_dead_are_dropped(engine):
    sim, npc = setup(engine)
    sim.sandbox_done[10_000] = 3                      # nobody alive has this id
    while sim.tick < 40:
        act(sim, npc, "stay")
    assert 10_000 not in sim.sandbox_done


@pytest.mark.parametrize("state, match", [({"tasks": [[0, 1, 2]], "done": []}, "doesn't fit"),
                                          ({"tasks": [[-1, 0, 0, 0]], "done": [[1, -1]]}, "tallies"),
                                          ({"tasks": [[-1, 0, 0, 0]], "done": [[1]]}, "malformed"),
                                          ({"tasks": [[2, 0, 0, 0]], "done": []}, "doesn't fit")])
def test_a_bad_sandbox_state_is_refused(state, match):
    sim, _ = setup(Simulation)
    with pytest.raises(ValueError, match=match):
        sandbox.from_state(sim, state)


# The chime (relay item G1; sim/sandbox.py "The chime"): a random station, named for one tick,
# workable only after the delay, the task senses dark.
CHIME = dict(sandbox_chime=True, sandbox_chime_delay=3)


def test_the_chime_adds_two_senses_and_needs_sandbox():
    plain = Simulation(Config(**BASE))
    on = Simulation(Config(**{**BASE, **CHIME}))
    assert on.n_inputs == plain.n_inputs + sandbox.N_STATIONS
    assert work_inputs(on.cfg) == work_inputs(plain.cfg) + sandbox.N_STATIONS
    with pytest.raises(ValueError, match="needs sandbox"):
        Simulation(Config(**{**BASE, **CHIME, "sandbox": False}))
    with pytest.raises(ValueError, match="sandbox_chime_delay"):
        Simulation(Config(**{**BASE, **CHIME, "sandbox_chime_delay": -1}))


@pytest.mark.parametrize("engine", ENGINES)
def test_the_chime_names_the_station_once_and_the_task_opens_after_the_delay(engine):
    sim, npc = setup(engine, **CHIME)
    d = sim.cfg.dims
    act(sim, npc, "stay")                          # tick 1: drawn, chimed; workable from tick 4
    station = sim.tasks[0][sandbox.STATION]
    assert sim.tasks[0][sandbox.OPENED] == 4 and sandbox.chiming(sim, 0) and not sandbox.workable(sim, 0)
    s = sandbox.sense(sim, npc)
    assert np.all(s[:2 + d] == 0) and s[2 + d + station] == 1.0 and s.sum() == 1.0
    npc.pos = sandbox.station_cell(sim.cfg, sim.posts[0][0], station)
    act(sim, npc, "sandbox")                       # tick 2: too early, refused
    assert counted(sim, "sandbox_refused") == 1 and not sandbox.chiming(sim, 0)
    assert np.all(sandbox.sense(sim, npc) == 0)    # nothing marks the task after the chime
    act(sim, npc, "stay")
    act(sim, npc, "sandbox")                       # tick 4: workable, from its station
    assert counted(sim, "sandbox_done") == 1 and sim.tasks[0][sandbox.STATION] == -1


@pytest.mark.parametrize("engine", ENGINES)
def test_a_chimed_task_expires_task_ticks_after_it_opens(engine):
    sim, npc = setup(engine, **CHIME)
    npc.pos = tuple((int(v) + 5) % 12 for v in npc.pos)   # away from both stations
    for _ in range(7):
        act(sim, npc, "stay")                      # ticks 1-7: open (workable 4-7)
    assert sim.tasks[0][sandbox.STATION] >= 0
    act(sim, npc, "stay")                          # tick 8: expired
    assert sim.tasks[0][sandbox.STATION] == -1 and counted(sim, "sandbox_expired") == 1


def test_chimed_stations_are_random_and_keyed():
    seen = []
    for seed in range(40):
        sim, npc = setup(Simulation, seed=seed, **CHIME)
        act(sim, npc, "stay")
        twin, other = setup(ReferenceSimulation, seed=seed, **CHIME)
        act(twin, other, "stay")
        assert sim.tasks[0] == twin.tasks[0]
        seen.append(sim.tasks[0][sandbox.STATION])
    assert 8 <= sum(seen) <= 32                    # both stations, about half each


def test_the_chime_survives_a_snapshot(tmp_path):
    sim, npc = setup(Simulation, **CHIME)
    act(sim, npc, "stay")
    save_snapshot(sim, tmp_path / "s")
    back = load_snapshot(tmp_path / "s")
    assert back.tasks == sim.tasks and back.cfg.sandbox_chime and sandbox.chiming(back, 0)


def test_the_chime_delay_must_fit_the_shift_and_cannot_change_mid_run():
    with pytest.raises(ValueError, match="shorter than shift_length"):
        Simulation(Config(**{**BASE, **CHIME, "sandbox_chime_delay": BASE["shift_length"]}))
    sim = Simulation(Config(**{**BASE, **CHIME}))
    with pytest.raises(ValueError, match="sandbox_chime_delay"):
        sim.set_rule("sandbox_chime_delay", 2)


# G2b (relay item G2b; sim/sandbox.py "G2b's two additions"): the cue shows the task senses at a
# strength alongside the chime, and the chime buffer is each worker's own fading copy of the chime.
BUFFER = dict(**CHIME, sandbox_chime_memory=6)


def test_cue_and_buffer_settings():
    plain = Simulation(Config(**{**BASE, **CHIME}))
    on = Simulation(Config(**{**BASE, **BUFFER}))
    assert on.n_inputs == plain.n_inputs + sandbox.N_STATIONS
    assert sandbox.input_groups(on.cfg) == (2 + on.cfg.dims, sandbox.N_STATIONS, sandbox.N_STATIONS)
    assert sandbox.input_groups(Simulation(Config(**{**BASE, **CHIME, "sandbox_chime_cue": 0.5})).cfg) == \
        sandbox.input_groups(plain.cfg)                  # the cue adds no senses
    for bad, match in [(dict(sandbox_chime_cue=1.5), "sandbox_chime_cue"), (dict(sandbox_chime_cue=-0.1), "within 0-1"),
                       (dict(sandbox_chime_memory=-1), "sandbox_chime_memory")]:
        with pytest.raises(ValueError, match=match):
            Simulation(Config(**{**BASE, **CHIME, **bad}))
    for bad in (dict(sandbox_chime_cue=0.5), dict(sandbox_chime_memory=3)):
        with pytest.raises(ValueError, match="need sandbox_chime"):
            Simulation(Config(**{**BASE, **bad}))
    with pytest.raises(ValueError, match="mid-run"):
        on.set_rule("sandbox_chime_memory", 3)          # it shapes the senses


@pytest.mark.parametrize("engine", ENGINES)
def test_the_cue_shows_the_task_at_its_strength(engine):
    sim, npc = setup(engine, **CHIME, sandbox_chime_cue=0.5)
    full, other = setup(engine, **CHIME, sandbox_chime_cue=1.0)
    d = sim.cfg.dims
    act(sim, npc, "stay")                                # tick 1: chimed, workable from tick 4
    act(full, other, "stay")
    station = sim.tasks[0][sandbox.STATION]
    half, one = sandbox.sense(sim, npc), sandbox.sense(full, other)
    assert half[2 + d + station] == 1.0 == one[2 + d + station]       # the chime itself at full strength
    assert half[0] == 0.5 and np.allclose(half[:2 + d], 0.5 * one[:2 + d])
    assert one[1] == (4 + sim.cfg.sandbox_task_ticks - 1) / sim.cfg.sandbox_task_ticks   # > 1 while waiting
    act(sim, npc, "stay")                                # tick 2: no chime; the cue stays on the task
    s = sandbox.sense(sim, npc)
    assert s[0] == 0.5 and np.all(s[2 + d:] == 0)


@pytest.mark.parametrize("engine", ENGINES)
def test_the_buffer_holds_the_heard_chime_and_fades(engine):
    sim, npc = setup(engine, **BUFFER)
    d = sim.cfg.dims
    act(sim, npc, "stay")                                # tick 1: the chime; the NPC holds post 0
    assert int(npc.post) == 0
    station = sim.tasks[0][sandbox.STATION]
    buf = 2 + d + sandbox.N_STATIONS
    assert sim.chime_heard == {int(npc.id): (1, station)}
    assert sandbox.sense(sim, npc)[buf + station] == 1.0
    npc.pos = sandbox.station_cell(sim.cfg, sim.posts[0][0], station)
    for tick, want in [(2, 1 - 1 / 6), (3, 1 - 2 / 6), (4, 1 - 3 / 6)]:
        act(sim, npc, "stay")
        s = sandbox.sense(sim, npc)
        assert sim.tick == tick and s[buf + station] == pytest.approx(want) and s[buf + 1 - station] == 0
        assert np.all(s[:buf] == 0)                      # nothing else marks the task
    act(sim, npc, "sandbox")                             # tick 5: done; the buffer is the NPC's, it stays
    assert counted(sim, "sandbox_done") == 1
    assert sandbox.sense(sim, npc)[buf + station] == pytest.approx(1 - 4 / 6)
    act(sim, npc, "stay")
    act(sim, npc, "stay")                                # tick 7: faded (6 ticks after the chime)
    assert np.all(sandbox.sense(sim, npc)[buf:] == 0)


def test_only_the_posts_workers_hear_and_a_snapshot_keeps_the_buffer(tmp_path):
    sim = Simulation(Config(**{**BASE, **BUFFER, "initial_npcs": 2}))
    a, b = sim.npcs
    a.pos = tuple(sim.posts[0][0])
    b.pos = tuple((int(v) + 5) % 12 for v in a.pos)
    sim.overrides = {a.id: Do("stay"), b.id: Do("stay")}
    sim.step()                                           # tick 1: both hold post 0 (no cap), both hear
    assert set(sim.chime_heard) == {int(a.id), int(b.id)}
    save_snapshot(sim, tmp_path / "s")
    back = load_snapshot(tmp_path / "s")
    assert back.chime_heard == sim.chime_heard
    one = Simulation(Config(**{**BASE, **BUFFER, "initial_npcs": 2, "workers_per_post": 1}))
    x, y = one.npcs
    one.overrides = {x.id: Do("stay"), y.id: Do("stay")}
    one.step()
    holders = {int(n.id) for n in one.npcs if int(n.post) == 0}
    assert set(one.chime_heard) == holders and len(holders) == 1


def test_a_sandbox_pool_seeds_a_chime_world_with_a_buffer():
    """The seeding gap (review 2026-12-01): the chime and buffer senses are trailing groups."""
    from sim.nursery import seed_brains
    old = Simulation(Config(**{**BASE, "initial_npcs": 4}))
    pool = [{"brain": n.brain, "fitness": 0.0, "generation": 0} for n in old.npcs]
    for extra, added in [(CHIME, 2), (BUFFER, 4)]:
        new = Simulation(Config(**{**BASE, **extra, "initial_npcs": 4}))
        seed_brains(new, pool)
        brain = new.npcs[0].brain
        assert brain.n_in == new.n_inputs == old.n_inputs + added
        assert np.all(brain.w1[:, -added:] == 0)          # the new senses come in at zero weight
        assert np.array_equal(brain.w1[:, :-added], old.npcs[0].brain.w1)


# --- Per-NPC tasks (sandbox_per_npc, relay item O5s step 1; plan-occupations slice O5 "O5s") ----------

def two_workers(engine, **extra):
    """Two holders of post 0, both standing on station 0, per-NPC tasks on."""
    sim = engine(Config(**{**BASE, "initial_npcs": 2, "sandbox_per_npc": True, **extra}))
    a, b = sim.npcs[0], sim.npcs[1]
    for n in (a, b):
        n.post = 0
        n.pos = tuple(sim.posts[0][0])
    return sim, a, b


@pytest.mark.parametrize("engine", ENGINES)
def test_per_npc_each_worker_gets_and_works_its_own_task(engine):
    sim, a, b = two_workers(engine)
    sim.overrides = {a.id: Do("stay"), b.id: Do("stay")}
    sim.step()                                     # tick 1: each holder's own task opens at station 0
    assert sim.npc_tasks[a.id][:2] == [0, 1] and sim.npc_tasks[b.id][:2] == [0, 1]
    assert sim.tasks[0][0] == -1                   # the post's own record stays idle
    assert counted(sim, "sandbox_opened") == 2
    sim.overrides = {a.id: Do("sandbox"), b.id: Do("stay")}
    sim.step()                                     # a works its own; b's stays open
    assert counted(sim, "sandbox_done") == 1 and sim.sandbox_done == {a.id: 1}
    assert sim.npc_tasks[a.id][0] == -1 and sim.npc_tasks[b.id][0] == 0
    sim.overrides = {a.id: Do("sandbox"), b.id: Do("sandbox")}
    sim.step()                                     # same cell, same tick: a has none open, b works its own
    assert sim.sandbox_done == {a.id: 1, b.id: 1}
    assert counted(sim, "sandbox_refused") == 1


@pytest.mark.parametrize("engine", ENGINES)
def test_per_npc_senses_read_the_npcs_own_task(engine):
    sim, a, b = two_workers(engine)
    sim.overrides = {a.id: Do("stay"), b.id: Do("stay")}
    sim.step()
    sim.overrides = {a.id: Do("sandbox"), b.id: Do("stay")}
    sim.step()
    assert sandbox.sense(sim, a)[0] == 0.0         # a's task is done: nothing open for a
    assert sandbox.sense(sim, b)[0] == 1.0         # b's is still open


def test_per_npc_needs_sandbox():
    with pytest.raises(ValueError, match="sandbox_per_npc needs sandbox"):
        Simulation(Config(**{**BASE, "sandbox": False, "sandbox_per_npc": True}))


def test_per_npc_tasks_survive_a_snapshot(tmp_path):
    sim = Simulation(Config(**{**BASE, "initial_npcs": 6, "min_population": 4, "seed": 9,
                               "sandbox_per_npc": True}))        # snapshots save the array engine
    sim.run(30)
    assert sim.npc_tasks
    save_snapshot(sim, tmp_path / "s")
    back = load_snapshot(tmp_path / "s")
    assert back.npc_tasks == sim.npc_tasks
    sim.run(60)
    back.run(60)
    assert back.npc_tasks == sim.npc_tasks and back.sandbox_done == sim.sandbox_done
    with pytest.raises(ValueError, match="without sandbox_per_npc"):
        sandbox.from_state(Simulation(Config(**BASE)), sandbox.to_state(sim))


@pytest.mark.parametrize("engine", ENGINES)
def test_per_npc_chime_is_drawn_per_npc_and_heard_by_its_owner_only(engine):
    sim, a, b = two_workers(engine, sandbox_chime=True, sandbox_chime_delay=2, sandbox_chime_memory=6)
    sim.overrides = {a.id: Do("stay"), b.id: Do("stay")}
    sim.step()                                     # tick 1: each owner's own chime
    for n in (a, b):
        t = sim.npc_tasks[n.id]
        assert sim.chime_heard[n.id] == (1, t[sandbox.STATION])   # it heard its own task's station
        expected = int(sim.keys.uniform(1, n.id, sandbox.keyed.CHIME)[0] * sandbox.N_STATIONS)
        assert t[sandbox.STATION] == expected                      # drawn on its own id


@pytest.mark.parametrize("engine", ENGINES)
def test_per_npc_a_holder_without_a_record_gets_one_that_opens_at_once(engine):
    sim, a, b = two_workers(engine)
    sim.overrides = {a.id: Do("stay"), b.id: Do("stay")}
    for _ in range(9):
        sim.step()
    del sim.npc_tasks[b.id]                        # as for a holder new to its post, mid-shift (the engines
    sim.step()                                     # hand posts out themselves, so a test can't time that)
    assert sim.npc_tasks[b.id][:2] == [0, sim.tick]


@pytest.mark.parametrize("engine", ENGINES)
def test_per_npc_a_dead_owners_open_task_counts_as_unfinished_when_dropped(engine):
    sim, a, b = two_workers(engine)
    sim.overrides = {a.id: Do("stay"), b.id: Do("stay")}
    sim.step()                                     # both tasks open
    b.health = 0.0
    b.alive = False
    while sim.tick % sim.cfg.day_length:           # the step of tick 40 (day_length) drops it
        sim.step()
    assert b.id not in sim.npc_tasks and a.id in sim.npc_tasks
    opened, done, expired, unfinished = (counted(sim, k) for k in
                                         ("sandbox_opened", "sandbox_done", "sandbox_expired", "sandbox_unfinished"))
    open_now = sum(1 for t in sim.npc_tasks.values() if t[sandbox.STATION] >= 0)
    assert opened == done + expired + unfinished + open_now


def test_per_npc_per_post_readers_refuse_and_set_rule_refuses():
    sim = Simulation(Config(**{**BASE, "sandbox_per_npc": True}))
    with pytest.raises(ValueError, match="idle with sandbox_per_npc"):
        sandbox.workable(sim, 0)
    with pytest.raises(ValueError, match="idle with sandbox_per_npc"):
        sandbox.chiming(sim, 0)
    with pytest.raises(ValueError, match="can't change mid-run"):
        sim.set_rule("sandbox_per_npc", False)


# --- The filler (sandbox_filler, relay item O5s step 2b; plan-occupations slice O5 "O5s") ---------------

def at_filler(engine, **extra):
    """One worker standing on the filler station (the area's middle cell), filler on."""
    sim, npc = setup(engine, sandbox_filler=True, sandbox_filler_wage=0.2, sandbox_filler_ticks=3, **extra)
    npc.pos = sandbox.station_cell(sim.cfg, sim.posts[0][0], sandbox.FILLER_STATION)
    return sim, npc


def test_filler_station_is_the_middle_cell_apart_from_the_task_stations():
    sim, _ = setup(Simulation, sandbox_filler=True)          # BASE's area is 2 x 3
    post = sim.posts[0][0]
    cells = [sandbox.station_cell(sim.cfg, post, k) for k in (0, 1, sandbox.FILLER_STATION)]
    assert len(set(cells)) == 3
    assert [(c - p) % sim.cfg.size for c, p in zip(cells[2], post)] == [0, 1]
    assert sandbox.inputs(sim.cfg) == 2 * (2 + sim.cfg.dims)  # the task's group, then the filler's


@pytest.mark.parametrize("bad, match", [(dict(sandbox=False), "sandbox_filler needs sandbox"),
                                        (dict(sandbox_width=2, sandbox_depth=2), "bigger than 2 x 2"),
                                        (dict(sandbox_filler_ticks=0), "sandbox_filler_ticks"),
                                        (dict(sandbox_filler_wage=-0.1), "sandbox_filler_wage")])
def test_filler_settings(bad, match):
    with pytest.raises(ValueError, match=match):
        Simulation(Config(**{**BASE, "sandbox_filler": True, **bad}))


@pytest.mark.parametrize("engine", ENGINES)
def test_filler_pays_at_most_once_per_wait(engine):
    sim, npc = at_filler(engine)
    for _ in range(6):                                        # ticks 1-6: pays on 1 and 4, refused between
        act(sim, npc, "sandbox")
    assert counted(sim, "sandbox_filler_done") == 2 and counted(sim, "sandbox_refused") == 4
    assert sim.filler[npc.id] == [7, 2]


@pytest.mark.parametrize("engine", ENGINES)
def test_filler_is_closed_off_shift_and_on_other_cells(engine):
    sim, npc = at_filler(engine)
    while sim.tick < 16:                                      # shift is ticks 0-14
        act(sim, npc, "stay")
    act(sim, npc, "sandbox")
    assert counted(sim, "sandbox_filler_done") == 0 and counted(sim, "sandbox_refused") == 1
    sim2, npc2 = setup(engine, sandbox_filler=True)           # on the post's cell, station 0
    act(sim2, npc2, "stay")                                   # tick 1: a task opens at station 0
    act(sim2, npc2, "sandbox")                                # on station 0: works the task, not the filler
    assert counted(sim2, "sandbox_done") == 1 and counted(sim2, "sandbox_filler_done") == 0


@pytest.mark.parametrize("engine", ENGINES)
def test_filler_pay_comes_with_the_wage_and_conserves_mass(engine):
    sim, npc = at_filler(engine, wage=0.0, sandbox_wage=0.0)  # only the filler pays: the wage is still due
    total = sim.total_mass()
    for _ in range(3):
        act(sim, npc, "sandbox")                              # one paid press (tick 1), two refused
    while sim.tick < 16:
        act(sim, npc, "stay")
    assert sim.filler[npc.id][sandbox.FILLER_OWED] == 0
    assert float(npc.inventory.sum()) == pytest.approx(0.2, abs=1e-6)
    assert abs(sim.total_mass() - total) < 1e-9


@pytest.mark.parametrize("engine", ENGINES)
def test_filler_senses(engine):
    sim, npc = at_filler(engine)
    act(sim, npc, "stay")
    s = sandbox.sense(sim, npc)
    f = 2 + sim.cfg.dims
    assert s[f] == 1.0 and s[f + 1] == 0.0 and np.all(s[f + 2:] == 0)   # ready, no wait, standing on it
    act(sim, npc, "sandbox")                                  # paid on tick 2: waits until tick 5
    s = sandbox.sense(sim, npc)
    assert s[f] == 0.0 and s[f + 1] == pytest.approx(3 / 3)
    npc.pos = tuple(sim.posts[0][0])                          # station 0: the filler is one step up axis 1
    s = sandbox.sense(sim, npc)
    assert s[f + 3] == pytest.approx(1 / (sim.cfg.size / 2)) and s[f + 2] == 0.0
    while sim.tick < 16:
        act(sim, npc, "stay")
    assert np.all(sandbox.sense(sim, npc)[f:] == 0)            # off shift: dark


def test_filler_survives_a_snapshot_and_the_dead_are_dropped(tmp_path):
    sim = Simulation(Config(**{**BASE, "initial_npcs": 6, "min_population": 4, "seed": 9, "sandbox_filler": True,
                               "sandbox_per_npc": True}))
    sim.filler[10_000] = [0, 3]                               # nobody alive has this id
    sim.filler[int(sim.npcs[0].id)] = [5, 1]
    save_snapshot(sim, tmp_path / "s")
    back = load_snapshot(tmp_path / "s")
    assert back.filler == sim.filler
    sim.run(45)                                               # past tick 40: the dead's entry is dropped
    assert 10_000 not in sim.filler
    with pytest.raises(ValueError, match="without sandbox_filler"):
        sandbox.from_state(Simulation(Config(**BASE)), sandbox.to_state(back))
    with pytest.raises(ValueError, match="filler records"):
        sandbox.from_state(sim, {"tasks": [[-1, 0, 0, 0]], "done": [], "filler": [[1, 0, -1]]})


def test_a_sandbox_pool_seeds_a_filler_world():
    plain = Simulation(Config(**{**BASE, "initial_npcs": 2}))
    filled = Simulation(Config(**{**BASE, "initial_npcs": 2, "sandbox_filler": True}))
    assert filled.n_inputs == plain.n_inputs + 2 + plain.cfg.dims
    from sim.nursery import seed_brains
    seed_brains(filled, [{"brain": n.brain, "fitness": 0.0, "generation": 0} for n in plain.npcs])
    added = 2 + plain.cfg.dims
    brain = filled.npcs[0].brain
    assert np.all(brain.w1[:, -added:] == 0)                  # the filler senses come in at zero weight
    assert np.array_equal(brain.w1[:, :-added], plain.npcs[0].brain.w1)


# --- The count-up (sandbox_countup, relay item O5s step 2c; plan-occupations slice O5 "O5s") -------------

def counting(engine, **extra):
    """One worker on station 1 (where its first count-up opens), per-NPC tasks and the count-up on."""
    sim, npc = setup(engine, sandbox_per_npc=True, sandbox_countup=True, sandbox_countup_ticks=3, **extra)
    npc.pos = sandbox.station_cell(sim.cfg, sim.posts[0][0], 1)
    return sim, npc


def test_countup_settings_and_senses_group():
    with pytest.raises(ValueError, match="needs sandbox_per_npc"):
        Simulation(Config(**{**BASE, "sandbox_countup": True}))
    with pytest.raises(ValueError, match="shorter than shift_length"):
        Simulation(Config(**{**BASE, "sandbox_per_npc": True, "sandbox_countup": True, "sandbox_countup_ticks": 15}))
    sim, _ = counting(Simulation, sandbox_filler=True)
    assert sandbox.inputs(sim.cfg) == 3 * (2 + sim.cfg.dims)    # task, filler, count-up


@pytest.mark.parametrize("engine", ENGINES)
def test_countup_pays_on_its_target_tick_only(engine):
    sim, npc = counting(engine)
    act(sim, npc, "stay")                                      # tick 1: opens at station 1, target tick 4
    assert sim.countup[npc.id][:2] == [1, 4]
    for _ in range(2):
        act(sim, npc, "stay")
    act(sim, npc, "sandbox")                                   # tick 4: on target
    assert counted(sim, "sandbox_countup_done") == 1 and sim.sandbox_done == {npc.id: 1}
    assert sim.countup[npc.id][sandbox.STATION] == -1


@pytest.mark.parametrize("engine", ENGINES)
def test_countup_spoils_early_and_expires_late(engine):
    sim, npc = counting(engine)
    act(sim, npc, "stay")
    act(sim, npc, "sandbox")                                   # tick 2, before the target: spoiled
    assert counted(sim, "sandbox_countup_spoiled") == 1 and sim.sandbox_done == {}
    assert sim.countup[npc.id][sandbox.STATION] == -1 and counted(sim, "sandbox_refused") == 0
    sim2, npc2 = counting(engine)
    for _ in range(5):                                         # ticks 1-5: target 4 passes unpressed
        act(sim2, npc2, "stay")
    assert counted(sim2, "sandbox_countup_expired") == 1


@pytest.mark.parametrize("engine", ENGINES)
def test_countup_is_not_spoiled_by_working_the_countdown_on_its_station(engine):
    sim, npc = counting(engine, sandbox_gap=0)
    npc.pos = tuple(sim.posts[0][0])                           # station 0: the countdown's first task
    act(sim, npc, "stay")                                      # tick 1: countdown at 0, count-up at 1
    act(sim, npc, "sandbox")                                   # tick 2: works the countdown
    assert counted(sim, "sandbox_done") == 1
    # The next countdown opens at station 1 (alternating), where the count-up waits: a press works it, and
    # leaves the count-up open.
    npc.pos = sandbox.station_cell(sim.cfg, sim.posts[0][0], 1)
    act(sim, npc, "sandbox")                                   # tick 3: countdown (station 1) done, target is 4
    assert counted(sim, "sandbox_done") == 2 and counted(sim, "sandbox_countup_spoiled") == 0
    assert sim.countup[npc.id][sandbox.STATION] == 1


@pytest.mark.parametrize("engine", ENGINES)
def test_countup_senses(engine):
    sim, npc = counting(engine)
    act(sim, npc, "stay")                                      # tick 1: target 4
    s = sandbox.sense(sim, npc)
    u = s.size - (2 + sim.cfg.dims)
    assert s[u] == 1.0 and s[u + 1] == pytest.approx(3 / 3) and np.all(s[u + 2:] == 0)
    act(sim, npc, "stay")
    act(sim, npc, "stay")                                      # tick 3
    assert sandbox.sense(sim, npc)[u + 1] == pytest.approx(1 / 3)


@pytest.mark.parametrize("engine", ENGINES)
def test_countup_tallies_add_up_and_the_dead_are_dropped(engine):
    sim, npc = counting(engine)
    sim.countup[10_000] = [0, 5, 0, 1]                         # a dead owner's open count-up
    while sim.tick < 41:
        act(sim, npc, "stay")
    assert 10_000 not in sim.countup
    opened, done, spoiled, expired, unfinished = (counted(sim, k) for k in sandbox.COUNTUP_COUNTERS)
    open_now = sum(1 for c in sim.countup.values() if c[sandbox.STATION] >= 0)
    assert opened + 1 == done + spoiled + expired + unfinished + open_now   # + 1: the planted record


def test_countup_survives_a_snapshot(tmp_path):
    sim = Simulation(Config(**{**BASE, "initial_npcs": 6, "min_population": 4, "seed": 9, "sandbox_per_npc": True,
                               "sandbox_countup": True}))
    sim.run(30)
    assert sim.countup
    save_snapshot(sim, tmp_path / "s")
    back = load_snapshot(tmp_path / "s")
    assert back.countup == sim.countup
    sim.run(60)
    back.run(60)
    assert back.countup == sim.countup
    with pytest.raises(ValueError, match="without sandbox_countup"):
        sandbox.from_state(Simulation(Config(**{**BASE, "sandbox_per_npc": True})), sandbox.to_state(sim))


def test_loaded_countup_and_filler_records_must_fit_their_windows():
    """Fresh review 2026-12-06, F2: an open count-up's target far ahead loaded and gave a huge sense."""
    sim = Simulation(Config(**{**BASE, "sandbox_per_npc": True, "sandbox_countup": True, "sandbox_filler": True}))
    base = {"tasks": [[-1, 0, 0, 0]], "done": []}
    for state in ({**base, "countup": [[1, 1, 10 ** 15, 0, 1]]}, {**base, "filler": [[1, 10 ** 6, 0]]}):
        with pytest.raises(ValueError, match="window|longer than"):
            sandbox.from_state(sim, state)
    sandbox.from_state(sim, {**base, "countup": [[1, 1, sim.tick + 3, 0, 1]], "filler": [[1, sim.tick + 5, 0]]})


def test_a_dead_owners_past_countup_survives_a_snapshot_but_a_living_owners_does_not(tmp_path):
    """Relay item TL (2026-12-10): a dead owner's open count-up isn't advanced, only dropped at the next day's
    start, so a snapshot saved mid-day holds a past target; the loader refused it and the race loop crashed.
    A living post holder's past target is still refused (the rules never make one)."""
    sim = Simulation(Config(**{**BASE, "initial_npcs": 6, "min_population": 4, "seed": 9, "sandbox_per_npc": True,
                               "sandbox_countup": True}))
    sim.run(50)
    assert sim.tick > sim.cfg.day_length and sim.tick % sim.cfg.day_length   # mid-day 2: today's drop ran
    dead = sim.next_id                                          # an issued id no living NPC holds: a dead owner
    sim.next_id += 1
    sim.countup[dead] = [1, sim.tick - 7, 0, 3]                 # its open record, target 7 ticks past
    save_snapshot(sim, tmp_path / "dead")
    back = load_snapshot(tmp_path / "dead")
    assert back.countup == sim.countup
    for name, key, record in (("unissued", sim.next_id, [1, sim.tick - 7, 0, 3]),     # an id never issued
                              ("yesterday", dead, [1, 0, 0, 3])):                    # older than today's drop
        sim.countup[key] = record
        save_snapshot(sim, tmp_path / name)
        with pytest.raises(ValueError, match="window"):
            load_snapshot(tmp_path / name)
        sim.countup.pop(key) if key != dead else sim.countup.__setitem__(dead, [1, sim.tick - 7, 0, 3])
    holder = next(n for n in sim.npcs if n.alive and n.post >= 0)
    sim.countup[int(holder.id)] = [1, sim.tick - 1, 0, 3]
    save_snapshot(sim, tmp_path / "living")
    with pytest.raises(ValueError, match="window"):
        load_snapshot(tmp_path / "living")
