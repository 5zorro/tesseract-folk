"""The potty gym (relay item PG; scripts/pg_gym.py) and its race check: only the potty weights change,
and the scores count accidents as failures. No snapshots needed (they're local only)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import pg_gym  # noqa: E402
import pg_race_check  # noqa: E402
from sim import Config, Simulation  # noqa: E402


def test_vary_changes_only_the_potty_weights():
    sim = Simulation(Config(size=8, initial_npcs=1, compost_holes=True, hole_sense=True))
    parts = pg_gym.potty_parts(sim)
    dig, poop, col = parts
    base = sim.npcs[0].brain
    new = pg_gym.vary(base, parts, np.random.default_rng(1), rate=1.0, scale=0.5)
    changed2 = np.zeros(base.w2.shape, bool)
    changed2[[dig, poop], :] = True
    assert np.array_equal(new.w2[~changed2], base.w2[~changed2]) and (new.w2[changed2] != base.w2[changed2]).all()
    keep_b2 = np.ones(base.b2.shape, bool)
    keep_b2[[dig, poop]] = False
    assert np.array_equal(new.b2[keep_b2], base.b2[keep_b2]) and (new.b2[~keep_b2] != base.b2[~keep_b2]).all()
    others = np.delete(np.arange(base.n_in), col)
    assert np.array_equal(new.w1[:, others], base.w1[:, others]) and (new.w1[:, col] != base.w1[:, col]).all()
    assert np.array_equal(new.b1, base.b1)
    assert col == sim.n_inputs - 1                  # the hole sense is the last input


def test_scores_count_accidents_as_failures_and_cap_digs():
    rows = [{"poops": 6, "accidents": 4, "hole_poops": 5, "holes_dug": 30, "holes_refused": 0}]
    t = pg_gym.totals(rows)
    assert t["events"] == 10 and t["buried"] == 0.5 and t["accident"] == 0.4 and t["dig"] == 1.0
    assert pg_gym.score(rows, 1) == 1.0 and pg_gym.score(rows, 2) == 0.5
    assert pg_gym.totals([{c: 0 for c in pg_gym.COUNTS}])["buried"] == 0.0


def test_stage3_cost_counts_unburied_events_and_refused_digs_per_npc_tick():
    rows = [{"poops": 6, "accidents": 4, "hole_poops": 5, "holes_dug": 7, "holes_refused": 15, "npc_ticks": 2000}]
    w = pg_gym.UNBURIED_WEIGHT
    assert pg_gym.totals(rows)["cost"] == 1000.0 * (w * (10 - 5) + 15) / 2000
    assert pg_gym.totals(rows)["refused_k"] == 7.5
    assert pg_gym.score(rows, 3) == -pg_gym.totals(rows)["cost"]      # lower cost scores higher
    never = [{"poops": 10, "accidents": 0, "hole_poops": 0, "holes_dug": 0, "holes_refused": 0, "npc_ticks": 2000}]
    spam = [{"poops": 10, "accidents": 0, "hole_poops": 9, "holes_dug": 9, "holes_refused": 800, "npc_ticks": 2000}]
    clean = [{"poops": 10, "accidents": 0, "hole_poops": 9, "holes_dug": 9, "holes_refused": 10, "npc_ticks": 2000}]
    assert pg_gym.score(clean, 3) > pg_gym.score(never, 3) and pg_gym.score(clean, 3) > pg_gym.score(spam, 3)
    assert np.isnan(pg_gym.totals([{c: 1 for c in pg_gym.COUNTS}])["cost"])   # rows from before npc_ticks


def test_gym_and_race_worlds():
    gym = pg_gym.gym_rules(2, 0.6, {})
    assert gym["compost_holes"] and gym["hole_sense"] and gym["compost_city_radius"] == 0.0 and gym["potty_pain"] == 0
    race = pg_race_check.race_rules(2, 0.6)
    assert "compost_city_radius" not in race and (race["potty_pain"], race["potty_pain_ticks"]) == pg_race_check.PAIN[2]
    assert Config(**race).compost_city_radius == Config().compost_city_radius
