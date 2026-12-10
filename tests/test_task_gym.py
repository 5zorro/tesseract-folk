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
