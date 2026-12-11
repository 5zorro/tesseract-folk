"""The hunter gym (relay item HU4; scripts/hu4_gym.py): the steps' worlds (kind A only, thinned by density, no food,
no births or top-ups), every weight may mutate, the score is net food (eaten minus strike effort) per 1,000 NPC-ticks,
and a step ends when it passes the upkeep. No snapshots needed."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import hu4_gym  # noqa: E402
import task_gym  # noqa: E402
from sim import Config, Simulation  # noqa: E402


@pytest.mark.parametrize("dims", [2, 4])
def test_the_steps_thin_kind_a_and_keep_the_brains_shape(dims):
    sizes, counts, cells = set(), [], hu4_gym.stage_rules(dims, 1.0, 1, {})["size"] ** dims
    for s in hu4_gym.STAGES:
        r = hu4_gym.stage_rules(dims, 1.0, s, {})
        assert r["hunting"] and r["eat_pack_action"] and r["initial_food_fraction"] == 0.0
        assert r["food_growth_rate"] == 0.0 and r["min_population"] == 0 and r["reproduce_min_mass"] == 1e9
        a, b = (int(x) for x in r["creature_counts"].split("+"))
        assert b == 0
        counts.append(a)
        sizes.add(Simulation(Config(**{**r, "initial_npcs": 1})).n_inputs)
    assert len(sizes) == 1
    assert counts == sorted(counts, reverse=True)
    for (_, in_reach, _, _), n in zip(hu4_gym.STAGES.values(), counts):     # thinned by prey within a strike's reach
        assert n * (1 + 2 * dims) / cells == pytest.approx(in_reach, rel=0.05)


def test_a_strike_reaches_the_cells_reach_cells_counts():
    """hu4_gym.reach_cells is creatures.strike's reach: a creature on any of those cells, and none outside, is struck."""
    from sim import creatures
    for dims in (2, 4):
        rules = {**hu4_gym.stage_rules(dims, 1.0, 4, {}), "initial_npcs": 1, "creature_counts": "1+0"}
        sim = Simulation(Config(**rules))
        npc = sim.npcs[0]
        p = tuple(int(v) for v in npc.pos)
        cells = {p, *sim.world.adjacent(p)}
        assert len(cells) == hu4_gym.reach_cells(dims)
        sim.creatures = [creatures.Creature(0, 0, p, 1.0, 10.0)]      # none exist before the first top-up
        landed = 0
        for cell in [p, *sim.world.adjacent(p), sim.world.neighbor(sim.world.neighbor(p, 0, 1), 1, 1)]:
            sim.creatures[0].cell, sim.creatures[0].health = cell, 10.0
            landed += creatures.strike(sim, npc)
        assert landed == hu4_gym.reach_cells(dims)        # the diagonal cell, last, is out of reach


def test_2d_steps_are_the_first_builds_one_creature_per_1_4_16_64_cells():
    assert [hu4_gym.stage_rules(2, 1.0, s, {})["creature_counts"] for s in hu4_gym.STAGES] == \
        ["1024+0", "256+0", "64+0", "16+0"]


def test_every_weight_may_mutate_but_the_hidden_biases():
    sim = Simulation(Config(**{**hu4_gym.stage_rules(2, 1.0, 1, {}), "initial_npcs": 1}))
    rows, cols = hu4_gym.all_parts(sim)
    base = sim.npcs[0].brain
    new = hu4_gym.vary_weights(base, rows, cols, np.random.default_rng(1), rate=1.0, scale=0.5)
    assert (new.w1 != base.w1).all() and (new.w2 != base.w2).all() and (new.b2 != base.b2).all()
    assert np.array_equal(new.b1, base.b1)


def test_no_npc_is_added_and_the_score_is_food_eaten_minus_strike_effort_per_npc_tick():
    rules = hu4_gym.stage_rules(2, 1.0, 1, {})
    brain = Simulation(Config(**{**rules, "initial_npcs": 1})).npcs[0].brain
    [row] = hu4_gym.measure((0, brain, rules, [4], 80, 10))
    assert row["spawns"] == 0 and 0 < row["npc_ticks"] <= 80 * 10
    sim = Simulation(Config(**{**rules, "initial_npcs": 1}))
    assert row["strikes"] + row["strikes_refused"] > 0
    assert row["effort"] == pytest.approx((row["strikes"] + row["strikes_refused"]) * sim.cfg.attack_effort
                                          * task_gym.food_per_tick(sim))
    t = hu4_gym.totals([row])
    assert t["eaten_k"] == pytest.approx(1000 * row["eaten"] / row["npc_ticks"])
    assert t["score"] == pytest.approx(1000 * (row["eaten"] - row["effort"]) / row["npc_ticks"])
    assert t["kills_k"] == pytest.approx(1000 * row["kills"] / row["npc_ticks"])


def test_the_upkeep_is_one_ticks_hunger_in_food():
    sim = Simulation(Config(**{**hu4_gym.stage_rules(2, 1.0, 1, {}), "initial_npcs": 1}))
    assert task_gym.press_price(sim) == pytest.approx(sim.cfg.sandbox_effort * task_gym.food_per_tick(sim))
    assert task_gym.food_per_tick(sim) > 0


class _Inline:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def map(self, f, tasks):
        return map(f, tasks)


def _fake(eaten: float):
    def measure(task):
        key, _, _, seeds, _, _ = task
        return [{"key": key, "seed": s, "eaten": eaten, "effort": 0.0, "npc_ticks": 1000,
                 **{c: 0 for c in hu4_gym.COUNTS}}
                for s in seeds]
    return measure


@pytest.mark.parametrize("eaten, per_step", [(1.0, 3), (100.0, 1)])
def test_a_step_ends_when_its_hunters_feed_themselves(eaten, per_step):
    """Score 1 (under the upkeep, ~11) runs every generation with flat scores and patience 9; score 100 passes at once."""
    a = hu4_gym.parser().parse_args([])
    a.extra, a.size, a.keep, a.scenarios, a.gens, a.patience = {}, 4, 2, 1, [3, 3, 0, 0], 9
    out = hu4_gym.run(a, measure=_fake(eaten), executor=_Inline())
    assert [g["stage"] for g in out["generations"]] == [1] * per_step + [2] * per_step
    assert all(g["passed"] == (eaten > g["upkeep"]) for g in out["generations"])
    assert out["floor"]["score"] == pytest.approx(eaten)


def test_the_probes_oracle_strikes_in_reach_and_walks_to_the_nearest_creature():
    """scripts/hu4_probe.py: with a creature on a face neighbour the oracle strikes; with the nearest two cells away
    along axis 1 it steps that way; with none it stays."""
    import hu4_probe
    from sim import creatures
    sim = Simulation(Config(**{**hu4_gym.stage_rules(2, 1.0, 4, {}), "initial_npcs": 1}))
    npc, A = sim.npcs[0], {n: i for i, n in enumerate(sim.actions)}
    npc.inventory[:] = 0.0
    p = tuple(int(v) for v in npc.pos)
    obs = np.zeros(sim.n_inputs)
    oracle = hu4_probe.Hunter("oracle")
    sim.creatures = [creatures.Creature(0, 0, sim.world.neighbor(p, 0, 1), 1.0, 1.0)]
    assert oracle.decide(sim, npc, obs) == A["strike"]
    sim.creatures[0].cell = sim.world.neighbor(sim.world.neighbor(p, 1, -1), 1, -1)
    sim.tick += 1                                   # the oracle reads the creatures' cells once a tick
    assert oracle.decide(sim, npc, obs) == A["move-1"]
    sim.creatures, sim.tick = [], sim.tick + 1
    assert oracle.decide(sim, npc, obs) == A["stay"]


def test_the_mate_probe_counts_a_ready_partner_in_reach_only():
    """scripts/hu4_mate_probe.py: `near` counts a ready NPC with another ready NPC on its cell or a face neighbour;
    an NPC that isn't ready neither counts nor is a partner; took-and-near needs both."""
    import hu4_mate_probe
    sim = Simulation(Config(**hu4_gym.stage_rules(4, 1.0, 4, {})))
    a = (1, 1, 1, 1)
    b = sim.world.neighbor(a, 3, 1)                         # a face neighbour of a
    c = sim.world.neighbor(sim.world.neighbor(a, 0, 1), 1, 1)   # a diagonal: out of a strike's and a mate's reach
    cells = [a, b, c, a]
    ready = np.array([True, True, True, False])
    reach = [{x, *sim.world.adjacent(x)} for x in cells]
    got = hu4_mate_probe.links(ready, np.array([True, False, True, True]), np.array([True, False, False, True]),
                               cells, reach)
    assert got == {"ready": 3, "chose": 2, "took": 1, "near": 2, "took_near": 1}
