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


# ------------------------------------------------------------------ LW2: moving shift places
def test_post_moves_needs_posts():
    with pytest.raises(ValueError, match="post_moves needs n_posts"):
        Simulation(Config(size=8, initial_npcs=1, post_moves=True))


@pytest.mark.parametrize("engine", ENGINES)
def test_a_post_moves_at_its_shifts_end_only(engine):
    sim = engine(Config(**{**BASE, "post_moves": True, "n_posts": 2}))
    npc = sim.npcs[0]
    first = [c for c, _ in sim.posts]
    starts = [t for _, t in sim.posts]                          # post 0 at 0, post 1 at 20 (day 40)
    stay(sim, npc, 14)                                          # to tick 14: post 0's shift still on
    assert [c for c, _ in sim.posts] == first
    stay(sim, npc)                                              # tick 15: post 0's first tick off shift
    assert sim.posts[0][0] != first[0] and sim.posts[1][0] == first[1]
    assert [t for _, t in sim.posts] == starts                  # shift times never move
    moved = sim.posts[0][0]
    stay(sim, npc, 20)                                          # to tick 35: post 1's end (20 + 15)
    assert sim.posts[0][0] == moved and sim.posts[1][0] != first[1]


def test_moves_are_keyed_and_the_same_in_both_engines():
    cfg = Config(**{**BASE, "post_moves": True, "n_posts": 2})
    runs = []
    for engine in ENGINES:
        sim = engine(cfg)
        npc = sim.npcs[0]
        seen = []
        for _ in range(4):
            stay(sim, npc, 40)
            seen.append([tuple(int(v) for v in c) for c, _ in sim.posts])
        runs.append(seen)
    assert runs[0] == runs[1]
    assert len({tuple(s[0]) for s in runs[0]}) > 1              # it really moves day after day


@pytest.mark.parametrize("engine", ENGINES)
def test_moved_post_takes_everything_with_it(engine):
    """The outhouse (quiet cell), the area and the direction-to-post sense follow the new cell."""
    sim = engine(Config(**{**BASE, "post_moves": True, "outhouses": True}))
    npc = sim.npcs[0]
    stay(sim, npc, 15)                                          # tick 15: moved
    cell = sim.posts[0][0]
    toilet = work.outhouse_cell(cell, sim.cfg.size, sim.world.wall)
    assert sim.world.quiet[toilet] and int(sim.world.quiet.sum()) == 1
    npc = sim.npcs[0]
    obs = sim.sense_at(npc, npc.pos)
    start = len(obs) - work.work_inputs(sim.cfg)
    delta = obs[start + 5:start + 5 + sim.cfg.dims] * (sim.cfg.size / 2)
    assert np.allclose(delta, work.wrapped_delta(npc.pos, cell, sim.cfg.size))
    assert obs[start + 3] == float(work.at_post(sim.cfg, npc.pos, cell))


@pytest.mark.parametrize("walls", ["border", "rooms"])
def test_moves_land_off_walls(walls):
    sim = Simulation(Config(**{**BASE, "post_moves": True, "walls": walls, "n_posts": 3, "day_length": 30,
                               "shift_length": 3}))
    npc = sim.npcs[0]
    for _ in range(30):
        stay(sim, npc, 10)
        assert not any(sim.world.wall[c] for c, _ in sim.posts)


def test_moved_posts_survive_a_snapshot(tmp_path):
    from sim.snapshot import load_snapshot, save_snapshot
    cfg = Config(**{**BASE, "post_moves": True, "outhouses": True, "n_posts": 2, "initial_npcs": 6})
    a = Simulation(cfg)
    a.run(55)
    save_snapshot(a, tmp_path / "s")
    b = load_snapshot(tmp_path / "s")
    assert b.posts == a.posts and (b.world.quiet == a.world.quiet).all()
    a.run(80)
    b.run(80)
    assert b.posts == a.posts
    assert [n.pos for n in b.npcs] == [n.pos for n in a.npcs]


def test_saved_posts_are_checked(tmp_path):
    import json
    from sim.snapshot import load_snapshot, save_snapshot
    a = Simulation(Config(**{**BASE, "post_moves": True}))
    a.run(20)
    path = save_snapshot(a, tmp_path / "s")
    state = json.loads((path / "state.json").read_text())
    for bad in ([[99, 0]], [[0, 0], [1, 1]], [["x", 0]]):
        state["posts"] = bad
        (path / "state.json").write_text(json.dumps(state))
        with pytest.raises(ValueError, match="post cells"):
            load_snapshot(path)


# ------------------------------------------------------------------ LW3: the too-far pain
@pytest.mark.parametrize("bad, match", [(dict(post_far_pain=-0.1), "post_far_pain"),
                                        (dict(post_far_pain=float("nan")), "post_far_pain"),
                                        (dict(post_far_distance=-1), "post_far_distance"),
                                        (dict(post_far_distance=2.5), "post_far_distance")])
def test_far_settings_are_checked(bad, match):
    with pytest.raises(ValueError, match=match):
        Simulation(Config(**{**BASE, **bad}))


def test_far_pain_needs_posts():
    with pytest.raises(ValueError, match="post_far_pain needs n_posts"):
        Simulation(Config(size=8, initial_npcs=1, post_far_pain=0.01))


def far_world(engine, steps, **extra):
    """A worker `steps` cells from its post along axis 0, standing still, the far rule at distance 3."""
    sim = engine(Config(**{**BASE, "post_far_pain": 0.05, "post_far_distance": 3, "sandbox": False,
                           "wage_rule": "meal", **extra}))
    npc = sim.npcs[0]
    npc.pos = offset_cell(sim, steps, 0)
    return sim, npc


@pytest.mark.parametrize("engine", ENGINES)
def test_far_hurts_only_off_shift_and_past_the_distance(engine):
    sim, npc = far_world(engine, 4)
    stay(sim, npc, 15)                                          # ticks 1-14 on shift, 15 off
    assert counted(sim, "work_far_ticks") == 1
    assert sim.npcs[0].damage == {"far": pytest.approx(0.05)}
    near, npc = far_world(engine, 3)                            # at the distance: not too far
    stay(near, npc, 20)
    assert counted(near, "work_far_ticks") == 0


@pytest.mark.parametrize("engine", ENGINES)
def test_far_spares_the_way_to_the_outhouse(engine):
    sim, npc = far_world(engine, 6, outhouses=True)
    stay(sim, npc, 14)
    npc = sim.npcs[0]
    npc.to_outhouse = True                                      # as if its bowel were urgent
    npc.bowel = 0.5 * sim.cfg.bowel_capacity
    sim.overrides = {}
    sim.step()                                                  # tick 15: off shift, walking to the outhouse
    assert counted(sim, "work_far_ticks") == 0


@pytest.mark.parametrize("engine", ENGINES)
def test_far_is_a_cause_of_collapse(engine):
    sim, npc = far_world(engine, 5, post_far_pain=0.6)
    stay(sim, npc, 16)                                          # two far ticks: 1.2 damage
    assert counted(sim, "collapse_far") == 1


def test_post_moves_cant_be_switched_mid_run():
    """Moved cells are saved only with the rule on (fresh review 2026-12-06, F1: switching it off lost them)."""
    sim = Simulation(Config(**{**BASE, "post_moves": True}))
    with pytest.raises(ValueError, match="post_moves can't change mid-run"):
        sim.set_rule("post_moves", False)


def test_saved_posts_need_the_rule_and_whole_numbers(tmp_path):
    import json
    from sim.snapshot import load_snapshot, save_snapshot
    a = Simulation(Config(**{**BASE, "post_moves": True}))
    a.run(20)
    path = save_snapshot(a, tmp_path / "s")
    state = json.loads((path / "state.json").read_text())
    for bad in ([[2.7, 0]], [[True, 0]]):
        state["posts"] = bad
        (path / "state.json").write_text(json.dumps(state))
        with pytest.raises(ValueError, match="post cells"):
            load_snapshot(path)
    state["posts"] = [[1, 1]]
    state["config"]["post_moves"] = False
    (path / "state.json").write_text(json.dumps(state))
    with pytest.raises(ValueError, match="without post_moves"):
        load_snapshot(path)


# ------------------------------------------------------------------ LW8: owners loiter, everyone else is pushed out
def holder(id_, post, pos, to_outhouse=False, alive=True):
    from types import SimpleNamespace
    return SimpleNamespace(id=id_, post=post, pos=pos, to_outhouse=to_outhouse, alive=alive)


@pytest.mark.parametrize("bad, match", [(dict(post_owners=-1), "post_owners"), (dict(post_owners=1.5), "post_owners"),
                                        (dict(post_owners=True), "post_owners")])
def test_owner_settings_are_checked(bad, match):
    with pytest.raises(ValueError, match=match):
        Simulation(Config(**{**BASE, **bad}))


@pytest.mark.parametrize("name, value", [("post_owners", 1), ("post_pain_others", True)])
def test_owners_and_others_need_posts_and_post_pain(name, value):
    with pytest.raises(ValueError, match=f"{name} needs n_posts"):
        Simulation(Config(size=8, initial_npcs=1, post_pain=0.02, **{name: value}))
    with pytest.raises(ValueError, match=f"{name} needs post_pain > 0"):
        Simulation(Config(**{**BASE, name: value}))           # BASE has post_pain 0: the switch would do nothing


def test_owners_are_each_posts_lowest_living_ids_whatever_the_order():
    cfg = Config(**{**BASE, "n_posts": 2, "post_owners": 2})
    npcs = [holder(9, 0, (0, 0)), holder(3, 1, (0, 0)), holder(4, 0, (0, 0)), holder(1, 0, (0, 0), alive=False),
            holder(7, 1, (0, 0)), holder(8, 1, (0, 0)), holder(2, -1, (0, 0)), holder(5, 0, (0, 0))]
    assert work.owner_ids(cfg, npcs) == {4, 5, 3, 7}
    assert work.owner_ids(cfg, npcs[::-1]) == {4, 5, 3, 7}
    assert work.owner_ids(Config(**{**BASE, "n_posts": 2}), npcs) == frozenset()     # 0 = no owners


def test_in_pain_spares_owners_and_hurts_everyone_else_in_an_area():
    cfg = Config(**{**BASE, "n_posts": 2, "post_pain": 0.02, "post_pain_others": True})
    posts = [((2, 2), 0), ((8, 8), 20)]                         # post 0 on at ticks 0-14, post 1 at 20-34
    off0 = 16                                                   # post 0 off, post 1 off
    assert work.in_pain(cfg, off0, holder(1, 0, (2, 3)), posts, set(), frozenset())                 # today's rule
    assert not work.in_pain(cfg, off0, holder(1, 0, (2, 3)), posts, set(), {1})       # an owner is spared
    assert not work.in_pain(cfg, 5, holder(1, 0, (2, 3)), posts, set(), frozenset())               # on shift: working
    assert work.in_pain(cfg, 5, holder(1, 1, (2, 3)), posts, set(), frozenset())                   # another post's worker
    assert work.in_pain(cfg, 5, holder(1, 1, (2, 3)), posts, set(), {1})              # owning post 1 doesn't help
    assert work.in_pain(cfg, 5, holder(1, -1, (3, 4)), posts, set(), frozenset())                  # a child, in the area
    assert not work.in_pain(cfg, 5, holder(1, -1, (5, 5)), posts, set(), frozenset())              # outside every area
    assert not work.in_pain(cfg, 5, holder(1, -1, (2, 3), to_outhouse=True), posts, set(), frozenset())
    assert not work.in_pain(cfg, 5, holder(1, -1, (2, 3)), posts, {1}, frozenset())                # just relieved
    plain = Config(**{**BASE, "n_posts": 2, "post_pain": 0.02})
    assert not work.in_pain(plain, 5, holder(1, -1, (2, 3)), posts, set(), frozenset())            # off: as before


def stay_all(sim, ticks=1):
    for _ in range(ticks):
        sim.overrides = {n.id: Do("stay") for n in sim.npcs}
        sim.step()


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("owners, hurt", [(0, 3), (1, 2), (3, 0)])
def test_owners_stay_in_their_area_unhurt(engine, owners, hurt):
    sim = engine(Config(**{**BASE, "initial_npcs": 3, "post_pain": 0.02, "post_owners": owners}))
    for npc, (d0, d1) in zip(sim.npcs, [(0, 0), (1, 0), (0, 1)]):
        npc.pos = offset_cell(sim, d0, d1)                      # all in the area, at no station's mercy
    stay_all(sim, 14)                                           # ticks 1-14: on shift
    assert counted(sim, "work_pain_ticks") == 0
    stay_all(sim)                                               # tick 15: off shift
    assert counted(sim, "work_pain_ticks") == hurt


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("dims", [2, 4])
@pytest.mark.parametrize("others", [False, True])
def test_others_are_hurt_in_another_posts_area(engine, dims, others):
    extra = dict(dims=4, size=6, sandbox=False) if dims == 4 else {}
    sim = engine(Config(**{**BASE, "initial_npcs": 2, "n_posts": 2, "post_pain": 0.02, "post_pain_others": others,
                           "post_layout": "ring", **extra}))
    stay_all(sim)                                               # tick 1: posts handed out, post 0 on shift
    a = min(sim.npcs, key=lambda n: n.id)
    b = max(sim.npcs, key=lambda n: n.id)
    assert (a.post, b.post) == (0, 1)
    a.pos = tuple(int(v) for v in sim.posts[1][0])              # a, post 0's worker, at post 1
    far = tuple((int(v) + sim.cfg.size // 2) % sim.cfg.size for v in sim.posts[0][0])
    assert not any(work.at_post(sim.cfg, far, c) for c, _ in sim.posts)
    b.pos = far
    assert not work.at_post(sim.cfg, a.pos, sim.posts[0][0])
    stay_all(sim)                                               # tick 2: post 0 on shift, post 1 off
    assert counted(sim, "work_pain_ticks") == int(others)


def test_a_batch_mixes_worlds_with_and_without_the_owners_rule():
    """Batch._pain and _owners read post_owners and post_pain_others per world (review F2, 2026-12-11)."""
    from sim.simulation import Batch
    base = dict(BASE, initial_npcs=8, min_population=4, n_posts=2, post_pain=0.03, post_moves=True, sandbox_margin=1)
    variants = [dict(seed=1, post_owners=2, post_pain_others=True), dict(seed=2), dict(seed=3, post_owners=1),
                dict(seed=4, post_pain_others=True)]
    alone = [Simulation(Config(**{**base, **v})) for v in variants]
    together = [Simulation(Config(**{**base, **v})) for v in variants]
    batch = Batch(together)
    for _ in range(200):
        for sim in alone:
            sim.step()
        batch.step()
    for a, b in zip(alone, together):
        assert [(n.id, n.pos, n.health) for n in a.npcs] == [(n.id, n.pos, n.health) for n in b.npcs]
        assert counted(a, "work_pain_ticks") == counted(b, "work_pain_ticks")
    assert all(counted(s, "work_pain_ticks") > 0 for s in alone)
