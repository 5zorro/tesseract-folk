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


class _Serial:
    """ProcessPoolExecutor's stand-in: map in this process."""
    def __init__(self, max_workers=None):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def map(self, f, items):
        return map(f, items)


def _gym(monkeypatch, **over):
    """pg_gym.run on a tiny world with a fake measure (buried share rises with the dig bias), so the
    selection loop and the saved pool can be checked without snapshots or simulations (review F1, F2, F4)."""
    import argparse
    rules = dict(size=8, initial_npcs=1, compost_holes=True, hole_sense=True)
    sim = Simulation(Config(**rules))
    dig = sim.actions.index("dig")
    hall = [{"brain": Simulation(Config(**{**rules, "seed": k})).npcs[0].brain} for k in range(3)]
    saved = {}

    def measure(task):
        key, brain, _rules, seeds, _ticks, _founders = task
        buried = int(np.clip(50 + 10 * brain.b2[dig], 0, 100))
        return [{"key": key, "seed": s, "npc_ticks": 1000, "poops": 100, "accidents": 0, "hole_poops": buried,
                 "holes_dug": buried, "holes_refused": 0} for s in seeds]

    monkeypatch.setattr(pg_gym, "ProcessPoolExecutor", _Serial)
    monkeypatch.setattr(pg_gym, "gym_rules", lambda dims, scale, extra: rules)
    monkeypatch.setattr(pg_gym, "load_brain_pool", lambda path: hall)
    monkeypatch.setattr(pg_gym, "measure", measure)
    monkeypatch.setattr(pg_gym, "save_pool", lambda brains, r, path: saved.setdefault("brains", brains))
    a = dict(dims=2, scale=0.6, extra={}, pool="p", start=None, entries=0, size=8, keep=3, stage1=0, stage2=2,
             stage3=0, pass_mark=2.0, clean_mark=20.0, rate=1.0, mut_scale=1.0, scenarios=2, ticks=10, founders=2,
             jobs=None, save="out")
    out = pg_gym.run(argparse.Namespace(**{**a, **over}))
    return out, saved.get("brains", []), dig, measure


def test_run_saves_the_last_kept_group_even_without_a_pass(monkeypatch):
    out, brains, dig, measure = _gym(monkeypatch)                      # pass mark 2.0: never passes
    assert len(out["generations"]) == 2 and len(brains) == 3
    last = out["generations"][-1]
    want = sorted(round(last["all"][i]["buried"], 6) for i in last["kept"])
    got = sorted(round(pg_gym.totals(measure((0, b, None, [1], 0, 0)))["buried"], 6) for b in brains)
    assert got == want


def test_stage3_stops_at_its_own_generation_limit(monkeypatch):
    out, _, _, _ = _gym(monkeypatch, pass_mark=0.0, stage3=1, clean_mark=-1.0)   # stage 2 passes at once
    assert [g["stage"] for g in out["generations"]] == [2, 3]
