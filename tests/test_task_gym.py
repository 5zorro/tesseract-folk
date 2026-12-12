"""The task gym (relay item TL step TL3; scripts/task_gym.py): only the sandbox weights change, every stage keeps the
brain's shape, founders hold a post from tick 1, and the score is the stage's pay minus the presses' effort.
No snapshots needed (they're local only)."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import task_gym  # noqa: E402
import tl_world  # noqa: E402
from sim import Config, Simulation  # noqa: E402


def probe(dims=2, stage=1):
    scale, wage = task_gym.WORLD[dims]
    rules = task_gym.stage_rules(dims, scale, wage, stage, {})
    return rules, Simulation(Config(**{**rules, "initial_npcs": 1}))


def test_vary_changes_only_the_sandbox_weights():
    _, sim = probe()
    rows, cols = task_gym.task_parts(sim)
    assert sim.actions[rows[0]] == "sandbox"
    work = sim.sense_layout()["work"]
    assert cols[-1] == work.stop - 1 and len(cols) == 3 * (2 + sim.cfg.dims)   # task, filler, count-up groups
    base = sim.npcs[0].brain
    new = task_gym.vary_weights(base, rows, cols, np.random.default_rng(1), rate=1.0, scale=0.5)
    keep_w2 = np.ones(base.w2.shape, bool)
    keep_w2[rows, :] = False
    assert np.array_equal(new.w2[keep_w2], base.w2[keep_w2]) and (new.w2[~keep_w2] != base.w2[~keep_w2]).all()
    keep_b2 = np.ones(base.b2.shape, bool)
    keep_b2[rows] = False
    assert np.array_equal(new.b2[keep_b2], base.b2[keep_b2]) and (new.b2[rows] != base.b2[rows]).all()
    others = np.setdiff1d(np.arange(base.n_in), cols)
    assert np.array_equal(new.w1[:, others], base.w1[:, others]) and (new.w1[:, cols] != base.w1[:, cols]).all()
    assert np.array_equal(new.b1, base.b1)


@pytest.mark.parametrize("dims", [2, 4])
def test_every_stage_keeps_the_brains_shape(dims):
    sizes = {s: probe(dims, s)[1].n_inputs for s in task_gym.STAGES}
    assert len(set(sizes.values())) == 1
    assert probe(dims, 1)[0]["sandbox_task_ticks"] == 20 and probe(dims, 2)[0]["sandbox_task_ticks"] == 4
    assert probe(dims, 1)[0]["reproduce_min_mass"] == task_gym.GYM_ONLY["reproduce_min_mass"]


def test_the_tl_stages_are_the_tl_world_plus_the_gym_only_rules():
    scale, wage = task_gym.WORLD[2]
    tl = tl_world.world(scale, 2, wage, tl_world.TL_SET)
    for s in (2, 3, 4):
        assert task_gym.stage_rules(2, scale, wage, s, {}) == {**tl, **task_gym.GYM_ONLY}


def test_founders_hold_a_post_from_the_first_tick():
    rules, sim = probe()
    floor = sim.cfg.min_population            # fewer founders would be topped up with newborns (age 0)
    w = task_gym.world_at(rules, 1, floor, sim.npcs[0].brain)
    w.step()
    assert len(w.npcs) == floor and all(n.post >= 0 for n in w.npcs)


def test_the_score_is_the_stages_pay_minus_every_press_per_shift_tick():
    _, sim = probe()
    cfg = sim.cfg
    price = task_gym.press_price(sim)
    lost = cfg.sandbox_effort * cfg.nutrient_decay * cfg.n_nutrients
    assert price == pytest.approx(lost / (cfg.nutrition_per_bite / cfg.bite_size
                                          * float(np.asarray(sim.world.profiles).sum(axis=1).mean())))
    row = {c: 0 for c in task_gym.COUNTS}
    row.update(sandbox_opened=10, sandbox_done=4, sandbox_refused=50, sandbox_filler_done=6, sandbox_countup_opened=5,
               sandbox_countup_done=2, sandbox_countup_spoiled=1, collapses=3, shift_ticks=2000, npc_ticks=6000)
    presses = 4 + 50 + 6 + 2 + 1
    cd = task_gym.totals([row], ("countdown",), cfg, price)
    assert cd["presses"] == presses
    assert cd["score"] == pytest.approx(1000 * (cfg.sandbox_wage * 4 - price * presses) / 2000)
    every = task_gym.totals([row], ("countdown", "countup", "filler"), cfg, price)
    assert every["score"] == pytest.approx(
        1000 * (cfg.sandbox_wage * 6 + cfg.sandbox_filler_wage * 6 - price * presses) / 2000)
    assert cd["countdown"] == 0.4 and cd["countup"] == 0.4 and cd["spoiled"] == 0.2
    assert cd["refused_k"] == 25.0 and cd["filler_k"] == 3.0 and cd["collapses_k"] == 0.5


def test_distinct_drops_clones_in_order():
    _, sim = probe()
    a = sim.npcs[0].brain
    rows, cols = task_gym.task_parts(sim)
    b = task_gym.vary_weights(a, rows, cols, np.random.default_rng(2), rate=1.0, scale=0.5)
    assert task_gym.distinct([a, b, a, b]) == [a, b]


def test_moves_parts_add_the_move_rows():
    _, sim = probe(dims=4)
    rows, cols = task_gym.task_parts(sim, "moves")
    assert rows[0] == sim.actions.index("sandbox")
    assert [sim.actions[r] for r in rows[1:]] == [a for a in sim.actions if a.startswith("move")]
    assert len(rows) == 1 + 2 * sim.cfg.dims and (rows, cols)[1] == task_gym.task_parts(sim)[1]


def test_measure_counts_the_on_shift_post_holder_ticks():
    rules, sim = probe()
    brain, ticks, founders = sim.npcs[0].brain, 60, sim.cfg.min_population
    [row] = task_gym.measure((0, brain, rules, [3], ticks, founders))
    w = task_gym.world_at(rules, 3, founders, brain)       # the same world, counted one NPC at a time
    count = 0
    for _ in range(ticks):
        w.step()
        count += sum(1 for n in w.npcs if n.post >= 0 and task_gym.sandbox.on_shift(w, n))
    assert row["shift_ticks"] == count > 0


def test_a_brain_without_a_score_ranks_last():
    assert task_gym.ranked([{"score": 1.0}, {"score": float("nan")}, {"score": 3.0}]) == [2, 0, 1]


class _Inline:
    """A stand-in for the process pool: maps in this process."""
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def map(self, f, tasks):
        return map(f, tasks)


def _gym_args(**kw):
    a = task_gym.parser().parse_args(["--dims", "2", "--pool", "unused"])
    a.scale, a.wage = task_gym.WORLD[2]
    a.extra, a.size, a.keep, a.scenarios, a.gens, a.patience = {}, 4, 2, 1, [3, 3, 0, 0], 1
    for k, v in kw.items():
        setattr(a, k, v)
    return a


def _fake_measure(done: int, opened: int):
    def measure(task):
        key, _, _, seeds, _, _ = task
        return [{"key": key, "seed": s, "shift_ticks": 1000, "npc_ticks": 3000,
                 **{c: 0 for c in task_gym.COUNTS}, "sandbox_done": done, "sandbox_opened": opened} for s in seeds]
    return measure


@pytest.mark.parametrize("done, opened, per_stage", [(0, 0, 3), (1, 10, 2)])
def test_patience_waits_until_the_stage_has_started(monkeypatch, done, opened, per_stage):
    """Flat scores and patience 1: a stage with no countdowns (share nan or 0) runs all its generations; one that
    has started ends after one generation without a new best. Generation 0 is capped at --size."""
    _, sim = probe()
    hall = [{"brain": sim.npcs[0].brain}] * 1 + [{"brain": task_gym.vary_weights(
        sim.npcs[0].brain, *task_gym.task_parts(sim), np.random.default_rng(k), 1.0, 0.5)} for k in range(6)]
    monkeypatch.setattr(task_gym, "load_brain_pool", lambda path: hall)
    out = task_gym.run(_gym_args(), measure=_fake_measure(done, opened), executor=_Inline())
    stages = [g["stage"] for g in out["generations"]]
    assert stages == [1] * per_stage + [2] * per_stage
    assert all(len(g["all"]) == 4 for g in out["generations"])


# --- G3's chime stages (relay item G3, plan-memory-reaction MR3 "The chime on task-trained brains") ---------------

def chime_probe(dims, stage):
    scale, wage = task_gym.WORLD[dims]
    rules = task_gym.stage_rules(dims, scale, wage, stage, {}, "chime")
    return Simulation(Config(**{**rules, "initial_npcs": 1}))


@pytest.mark.parametrize("dims", [2, 4])
def test_a_task_pool_brain_gets_the_chime_columns_where_the_layout_puts_them(dims):
    from sim import sandbox
    _, old = probe(dims, 2)                          # TL's world: task, filler, count-up
    new = chime_probe(dims, 1)                       # + chime and buffer, between the task and the filler
    b = old.npcs[0].brain
    b = type(b)(np.arange(b.w1.size, dtype=float).reshape(b.w1.shape) + 1.0, b.b1, b.w2, b.b2, b.memory, b.worker)
    fitted = task_gym.fit_pool(b, new)
    assert fitted.n_in == new.n_inputs
    base_old = old.sense_layout()["work"].stop - sandbox.inputs(old.cfg)
    base_new = new.sense_layout()["work"].stop - sandbox.inputs(new.cfg)
    lo, ln = ({n: (st, sz) for n, st, sz in sandbox.layout(c)} for c in (old.cfg, new.cfg))
    for name in ("task", "filler", "countup"):       # every old group's columns moved with it
        (so, sz), (sn, _) = lo[name], ln[name]
        assert np.array_equal(fitted.w1[:, base_new + sn:base_new + sn + sz], b.w1[:, base_old + so:base_old + so + sz])
    for name in task_gym.CHIME_GROUPS:              # the new groups are silent
        sn, sz = ln[name]
        assert not fitted.w1[:, base_new + sn:base_new + sn + sz].any()
    assert np.array_equal(fitted.w1[:, :base_new], b.w1[:, :base_old])    # the senses before the sandbox's unchanged
    deaf = task_gym.deafen(fitted, new)
    assert np.array_equal(deaf.w1, fitted.w1)       # nothing to zero yet
    wired = type(fitted)(np.ones_like(fitted.w1), fitted.b1, fitted.w2, fitted.b2, fitted.memory, fitted.worker)
    deaf = task_gym.deafen(wired, new)
    zeroed = np.flatnonzero(~deaf.w1.any(axis=0))
    want = [base_new + ln[n][0] + k for n in task_gym.CHIME_GROUPS for k in range(ln[n][1])]
    assert zeroed.tolist() == want


def test_the_chime_stages_keep_the_brains_shape_and_fade_the_cue():
    sims = [chime_probe(2, s) for s in task_gym.CHIME_STAGES]
    assert len({s.n_inputs for s in sims}) == 1
    assert [s.cfg.sandbox_chime_cue for s in sims] == [1.0, 0.5, 0.25, 0.0]
    assert all(s.cfg.sandbox_chime and s.cfg.sandbox_chime_memory == 12 and s.cfg.sandbox_per_npc for s in sims)


def tally_one_task(dims, seed):
    """One worker's first own task, pressed from its station: (the station, the tally)."""
    from sim import sandbox
    from test_sandbox import BASE, Do
    sim = Simulation(Config(**{**BASE, "dims": dims, "seed": seed, "sandbox_per_npc": True, "sandbox_chime": True,
                               "sandbox_chime_delay": 2, "sandbox_chime_cue": 1.0, "sandbox_gap": 50}))
    npc = sim.npcs[0]
    npc.pos = tuple(sim.posts[0][0])
    sim.overrides = {npc.id: Do("stay")}
    tally = task_gym.StationTally(sim)
    for _ in range(5):                              # until its own task is drawn
        tally.before()
        sim.step()
        tally.after()
        if sim.npc_tasks.get(int(npc.id), [-1])[sandbox.STATION] >= 0:
            break
    st = int(sim.npc_tasks[int(npc.id)][sandbox.STATION])
    assert tally.far_opened == int(st == 1)
    npc.pos = sandbox.station_cell(sim.cfg, sim.posts[0][0], st)
    sim.overrides = {npc.id: Do("sandbox")}
    for _ in range(4):
        tally.before()
        sim.step()
        tally.after()
    assert sim.stats.window.get("sandbox_done", 0) == 1
    return st, tally


@pytest.mark.parametrize("dims", [2, 4])
def test_the_station_tally_counts_a_task_done_at_either_station(dims):
    """DG-2: a worker standing on its own named station and pressing does the task; the tally puts it at that
    station (both stations covered, over seeds) and matches the engine's sandbox_done counter."""
    seen = {}
    for seed in range(1, 40):
        st, tally = tally_one_task(dims, seed)
        assert tally.far_done == int(st == 1) and tally.station_miscount == 0
        seen[st] = True
        if len(seen) == 2:
            break
    assert set(seen) == {0, 1}


def test_the_station_tally_agrees_with_the_engine_through_meal_breaks():
    """The fresh review's F1: the meal-break pay clears the owed tally before a press, so the tally reads the
    record's NEXT instead. A short direction-stage world of random brains: every tick's count matches the engine's."""
    scale, wage = task_gym.WORLD[2]
    rules = task_gym.stage_rules(2, scale, wage, 1, {"sandbox_effort": 0.0}, "direction")
    sim = Simulation(Config(**{**rules, "initial_npcs": 1}))
    rows = task_gym.measure((0, sim.npcs[0].brain, rules, [1, 2], 400, 20))
    assert all(r["station_miscount"] == 0 and r["far_done"] <= r["far_opened"] for r in rows)
    assert sum(r["far_opened"] for r in rows) > 0


