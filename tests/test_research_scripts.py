"""Research scripts: reruns reuse finished runs by file name, and a rerun with
other settings must not silently reuse them (review 2026-11-08); the hunger
search's bisection."""
from types import SimpleNamespace

import pytest

import scripts.hunger_search as hunger_search
import scripts.variation_ladder as variation_ladder


def test_hunger_search_names_runs_by_brain_size(monkeypatch):
    monkeypatch.setattr(hunger_search, "HIDDEN", 16)
    default = hunger_search.csv_path(4, 0.5).name
    monkeypatch.setattr(hunger_search, "HIDDEN", 32)
    assert default == "hdist-4d-soil0.1-h0.5.csv"          # 16 units: no size tag; soil since 2026-11-08
    assert hunger_search.csv_path(4, 0.5).name == "hdist-4d-u32-soil0.1-h0.5.csv"
    monkeypatch.setattr(hunger_search, "KEYS", ("metabolism_rate",))
    assert hunger_search.csv_path(4, 0.5).name == "hdist-4d-body-u32-soil0.1-h0.5.csv"


def args(**kw):
    return SimpleNamespace(**{"rounds": 6, "round_ticks": 50_000, "play_every": 2,
                              "nursery_seeds": [100, 101], **kw})


def rows(rounds, seeds, round_ticks=50_000):
    return [{"arm": "plain", "round": r, "nursery": n, "ticks": r * round_ticks} for r in rounds for n in seeds]


def test_variation_cells_refuse_other_settings(tmp_path):
    path = tmp_path / "var-4d-m1.0-h16.csv"
    variation_ladder.check_settings(path, rows([2, 4, 6], [100, 101]), args())
    cases = [(rows([2, 4, 6], [100, 101]), args(rounds=8)),                 # asked for more rounds
             (rows([2, 4, 6], [100]), args()),                              # other nursery seeds
             (rows([2, 4, 6], [100, 101], 20_000), args()),                 # other round length
             (rows([1, 2, 3, 4, 5, 6], [100, 101]), args())]                # other --play-every
    for found, wanted in cases:
        with pytest.raises(SystemExit, match="other settings"):
            variation_ladder.check_settings(path, found, wanted)


def test_variation_cells_name_a_non_default_hunger():
    assert variation_ladder.cell_name(4, 1.0, 16) == "var-4d-m1.0-h16-soil0.1"   # runs before 2026-11-08: no tag
    other = variation_ladder.cell_name(4, 1.0, 16, "nutrient_decay=0.003")
    assert other.startswith("var-4d-m1.0-h16-") and other != variation_ladder.cell_name(4, 1.0, 16)


def test_hunger_search_bisects_between_the_lowest_pass_and_the_fail_below():
    rows = lambda *ls: [{"level": lv, "passes": ok} for lv, ok in ls]  # noqa: E731
    assert hunger_search.next_level(rows((0.5, False), (0.75, True), (1.0, True)), 0.02) == 0.625
    assert hunger_search.next_level(rows((0.5, False), (0.75, False), (1.0, True)), 0.02) == 0.875
    assert hunger_search.next_level(rows((0.5, False), (1.0, False)), 0.02) is None        # nothing passes
    assert hunger_search.next_level(rows((0.75, True), (1.0, True)), 0.02) is None         # no fail below
    assert hunger_search.next_level(rows((0.74, False), (0.75, True)), 0.02) is None       # gap under min_gap


def test_late_population_judges_only_the_late_samples():
    import math
    from scripts.sweep import late_population
    from sim import Config
    cfg = Config(min_population=30, max_population=250)
    hist = [{"tick": t, "population": p, "births": b, "spawns": s}
            for t, p, b, s in [(250, 30, 0, 9), (500, 30, 1, 5), (750, 40, 4, 0), (1000, 250, 6, 0)]]
    out = late_population(hist, 500, cfg)
    assert (out["late_births"], out["late_spawns"]) == (10, 0)
    assert out["pop_mean"] == 145.0 and (out["at_floor"], out["at_cap"]) == (0.0, 0.5)
    assert math.isnan(late_population(hist, 1000, cfg)["pop_mean"])


def test_m3_verdict_needs_births_off_rails_and_steady():
    import scripts.m3_ladder as m3
    a = SimpleNamespace(max_spawn_fraction=0.1, rail_share=0.05, max_cv=0.15)
    good = {"late_births": 100, "late_spawns": 10, "at_floor": 0.0, "at_cap": 0.05, "pop_cv": 0.1}
    assert all(m3.verdict(good, a).values())
    assert not m3.verdict({**good, "late_spawns": 11}, a)["births"]
    assert not m3.verdict({**good, "late_births": 0, "late_spawns": 0}, a)["births"]
    assert not m3.verdict({**good, "at_cap": 0.2}, a)["off rails"]
    assert not m3.verdict({**good, "pop_cv": 0.15}, a)["steady"]


def test_m3_settings_record_overrides_only_when_given():
    import scripts.m3_ladder as m3
    a = SimpleNamespace(seeds=2, ticks=2000, dims=[4], set="", hunger=None)
    assert "set" not in m3.settings(a)                    # older sidecars still match
    assert m3.settings(a)["hunger"] == {"4": 0.36}
    assert m3.settings(a)["physics"] == {"soil_diffusion": 0.1}    # files from before 0.1 don't match
    a.set = "poop_diffusion=0.1"
    assert m3.settings(a)["set"] == {"poop_diffusion": 0.1}
    a.hunger = [0.5, 0.75]
    assert m3.settings(a)["hunger"] == {"4": [0.5, 0.75]} and m3.levels(a, 4) == [0.5, 0.75]


def test_m3_short_labels_keep_nursery_and_round():
    import scripts.m3_ladder as m3
    assert m3.short("snapshots-x") == "snapshots-x"
    assert m3.short("births-cross-n100-r35") == "bc-n100-r35"
    assert m3.short("persist-n100-r35") == "persist-n100-r35"
    assert m3.short("d2-s32-r4-h16-metabolism_rate0.01-nutrient_decay0.003-n100") == "n100"


def test_trace_soil_steps_to_the_nearest_core_wrap_and_cap():
    import numpy as np
    import scripts.trace_soil as tr
    core = np.zeros((10, 10), dtype=bool)
    core[0, 0] = True
    d = tr.steps_to(core)
    assert d[0, 0] == 0 and d[0, 1] == 1 and d[9, 9] == 2          # around the wrap
    assert d.max() == tr.BINS - 1 and d[5, 5] == tr.BINS - 1        # capped


def test_result_names_carry_physics_changed_since_older_runs(monkeypatch):
    """Review 2026-11-09: results made under soil mining were reused by name."""
    import scripts.ladder as ladder
    assert ladder.physics_tag() == "-soil0.1"
    assert hunger_search.csv_path(4, 0.36).name == "hdist-4d-soil0.1-h0.36.csv"
    monkeypatch.setattr(ladder, "PHYSICS", {"soil_diffusion": 0.1})      # as if nothing changed
    assert ladder.physics_tag() == "" and ladder.physics_changes() == {}


def test_probe_memory_holds_memory_at_zero_and_restores():
    import numpy as np
    import scripts.probe_memory as probe
    from sim import Config, Simulation
    from sim.simulation import Batch
    original = Batch.decide_all
    sim = Simulation(Config(dims=2, size=12, seed=3, initial_npcs=6))
    with probe.memory_held_at_zero():
        for _ in range(3):
            sim.step()
        assert sim.npcs and np.all(sim.pop.memory[sim.pop.live()] == 0)
    assert Batch.decide_all is original
    sim.step()
    assert np.any(sim.pop.memory[sim.pop.live()] != 0)          # trained feedback is back


def test_probe_memory_sensitivity_is_zero_for_an_ignored_sense():
    import numpy as np
    import scripts.probe_memory as probe
    from sim import Config, Simulation
    sim = Simulation(Config(dims=2, size=12, seed=4, initial_npcs=8))
    layout, P = sim.sense_layout(), sim.pop
    live = P.live()
    P.w1[live, :, layout["memory"]] = 0.0                     # nobody reads memory
    obs = sim.batch.sense_slots(live)
    got = probe.sensitivity(sim.batch, live, obs, layout, np.random.default_rng(0))
    assert got["memory"] == 0.0 and "bias" not in got
    assert max(got.values()) > 0
    assert np.allclose(probe.action_probs(sim.batch, live, obs).sum(axis=1), 1.0)


def test_probe_memory_lag_correlation():
    import math
    import numpy as np
    import scripts.probe_memory as probe
    a = np.arange(10.0)
    assert probe.lag_correlation([(a, a * 2)]) == pytest.approx(1.0)
    assert math.isnan(probe.lag_correlation([]))


def test_probe_memory_state_tells_a_fixed_bias_from_a_held_state():
    import numpy as np
    import scripts.probe_memory as probe
    fixed = [np.full((40, 2), v) for v in (-0.9, 0.1, 0.8)]   # one value per NPC
    got = probe.memory_state(fixed)
    assert got["within"] < 1e-9 and got["between"] > 0.5
    walk = [np.cumsum(np.random.default_rng(s).normal(0, 0.1, (40, 2)), axis=0) for s in range(5)]
    held = probe.memory_state(walk)
    assert held["within"] > 0 and held["lag1"] > 0.5


def test_probe_memory_follows_npcs_by_world_and_id():
    """Ids repeat across a batch's worlds; following by id alone interleaved
    worlds and faked a 2-tick clock (MR0, 2026-11-10)."""
    import scripts.probe_memory as probe
    from sim import Config, Simulation
    from sim.simulation import Batch
    sims = [Simulation(Config(dims=2, size=12, seed=s, initial_npcs=5)) for s in (1, 2)]
    batch = Batch(sims)
    P, live = batch.pop, batch.pop.live()
    keys = probe.npc_keys(P, live)
    assert len(set(keys)) == len(keys) == 10 and len({k[1] for k in keys}) == 5   # ids repeat
    follow = {k: [] for k in keys}
    for _ in range(4):
        batch.step()
        probe.record(follow, batch.pop, batch.pop.live())
    assert all(len(v) <= 4 for v in follow.values()) and max(len(v) for v in follow.values()) == 4


def test_mr1_ladder_trains_under_nursery_rules_and_refuses_other_runs(tmp_path):
    import json
    import scripts.mr1_ladder as mr1
    from scripts.ladder import NURSERY_RULES
    rules = mr1.nursery_rules(4, 3, 101, {})
    assert rules["reaction_queue"] == 3 and rules["seed"] == 101
    assert all(rules[k] == v for k, v in NURSERY_RULES.items())
    path = mr1.trained_path(tmp_path, "snapshots/x/persist-n101-r35", 3, 500)
    assert path.name.startswith("persist-n101-r35-q3-t500")
    assert not mr1.reusable(path, rules, "src", 500)               # nothing there yet
    path.mkdir()
    from sim import Config
    (path / "state.json").write_text(json.dumps({"config": Config(**rules).to_dict(), "tick": 500}))
    (path / "mr1.json").write_text(json.dumps({"source": "src"}))       # an old run's name
    assert mr1.reusable(path, rules, "src", 500)
    (path / "mr1.json").unlink()
    (path / mr1.META).write_text(json.dumps({"source": "src"}))
    assert mr1.reusable(path, rules, "src", 500)
    with pytest.raises(ValueError):
        mr1.reusable(path, rules, "other source", 500)
    with pytest.raises(ValueError):
        mr1.reusable(path, {**rules, "reaction_queue": 1}, "src", 500)


def test_mr2_follow_measure_counts_closer_moves_against_chance():
    import numpy as np
    import scripts.mr2_experiment as mr2
    before = np.array([[0, 0], [0, 0], [5, 5]])
    after = np.array([[1, 0], [0, 11], [5, 6]])
    target = np.array([[3, 0], [0, 2], [5, 5]])
    closer, chance = mr2.closer_and_chance(before, after, target, 12)
    assert list(closer) == [True, False, False]
    assert list(chance) == [0.25, 0.25, 0.0]                  # one axis to travel of 2 dims; already there


def test_mr2_targets_the_slot_remembering_the_most_needed_food():
    import numpy as np
    import scripts.mr2_experiment as mr2
    from sim import Config, Simulation
    sim = Simulation(Config(size=12, initial_npcs=3, min_population=0, seed=5, memory_slots=3))
    b, P = sim.batch, sim.pop
    live = P.live()
    slot = live[0]
    P.nutrients[slot] = [0.9, 0.1, 0.9]                       # needs nutrient 1
    rich = b._rich[0]
    food = np.where(rich == 1, 0.8, 0.0)
    for k, (pos, f) in enumerate([((1, 1), food * 0.5), ((2, 2), food), ((3, 3), 1 - food)]):
        sim.write_memory(sim.npcs[0] if sim.npcs[0].id == P.id[slot] else [n for n in sim.npcs if n.id == P.id[slot]][0],
                         k, pos, f)
    has, target = mr2.follow_targets(b, live)
    assert has[0] and tuple(target[0]) == (2, 2)
    assert not has[1:].any()


def test_mr2_blind_zeroes_slot_senses_and_restores():
    import numpy as np
    import scripts.mr2_experiment as mr2
    from sim import Config, Simulation
    from sim.simulation import Batch
    original = Batch.sense_slots
    sim = Simulation(Config(size=12, initial_npcs=6, min_population=0, seed=5, memory_slots=3,
                            memory_write_start=0.5))
    part = sim.sense_layout()["slots"]
    with mr2.slots_blind():
        sim.run(20)
        live = sim.pop.live()
        assert sim.pop.mem_filled[live].any()                 # still written
        assert not sim.batch.sense_slots(live)[:, part].any()
    assert Batch.sense_slots is original
    assert sim.batch.sense_slots(sim.pop.live())[:, part].any()


def test_scent_probe_zeroes_both_scent_senses_and_restores():
    import scripts.scent_floor_probe as probe
    from sim import Config, Simulation
    from sim.simulation import Batch
    original = Batch.sense_slots
    sim = Simulation(Config(size=12, initial_npcs=6, min_population=0, seed=5))
    sim.run(20)                                              # let the scent spread
    layout = sim.sense_layout()
    live = sim.pop.live()
    with probe.scent_blind():
        obs = sim.batch.sense_slots(live)
        assert not obs[:, layout["scent_here"]].any() and not obs[:, layout["scent_grad"]].any()
    assert Batch.sense_slots is original
    obs = sim.batch.sense_slots(live)
    assert obs[:, layout["scent_here"]].any() and obs[:, layout["scent_grad"]].any()


def test_sparse_layout_measure_finds_meals_and_walk_times():
    import numpy as np
    import scripts.sparse_food_layouts as layouts
    sim = layouts.world(2, 2.0, 1, 8.0, 1)
    sim.run(30)
    share, d50, d90, w50, wmean, total = layouts.measure(sim, np.random.default_rng(0))
    assert 0 < share < 1 and 0 <= d50 <= d90 and 0 <= w50 <= wmean and total > 0


def test_o1_work_measures_are_per_shift_start():
    import scripts.o1_occupations as o1
    rows = [{"tick": 100, "work_on_time": 9, "work_late": 9},
            {"tick": 600, "work_on_time": 1, "work_late": 3, "work_left": 2, "work_walk_ticks": 40, "work_paid": 1}]
    m = o1.work_measures(rows, since=500)
    assert m == {"shifts": 4, "on_time_share": 0.25, "left_per_shift": 0.5, "walk_per_shift": 10.0,
                 "paid_share": 0.25}
    assert o1.work_measures(rows[:1], since=500)["shifts"] == 0


def test_o2_intake_counts_food_eaten_per_npc_tick():
    import numpy as np
    import scripts.o2_step0 as step0
    from sim import Config, Simulation
    sim = Simulation(Config(size=12, initial_npcs=6, seed=3), log_every=10_000)
    intake = step0.Intake(sim, since=0)
    eaten = npc_ticks = 0.0
    for _ in range(40):
        before = {n.id: n.eaten.sum() for n in sim.npcs}
        sim.step()
        intake.after_tick()
        eaten += sum(n.eaten.sum() - before.get(n.id, 0.0) for n in sim.npcs)
        npc_ticks += len(sim.npcs)
    assert eaten > 0 and intake.npc_ticks == npc_ticks
    assert intake.per_tick() == np.float64(eaten / npc_ticks) or abs(intake.per_tick() - eaten / npc_ticks) < 1e-9


def test_o2_rung_a_attendance_splits_forced_and_optional_ticks_at_the_post():
    import scripts.o2_rung_a as rung
    from sim import Config, Simulation, work
    cfg = Config(size=12, initial_npcs=8, seed=4, n_posts=2, workers_per_post=0, adult_age=0,
                 day_length=20, shift_length=10, forced_share=0.5, wage_rule="meal", wage=1.0)
    sim = Simulation(cfg, log_every=10_000)
    attend = rung.Attend(sim, since=0)
    want = {"forced": [0, 0], "optional": [0, 0]}
    for _ in range(60):
        sim.step()
        attend.after_tick()
        for n in sim.npcs:
            if n.post < 0:
                continue
            cell, start = sim.posts[n.post]
            offset = (sim.tick - start) % cfg.day_length
            if offset < cfg.shift_length:
                part = "forced" if offset < work.forced_ticks(cfg) else "optional"
                want[part][0] += 1
                want[part][1] += work.within_reach(n.pos, cell, cfg.size)
    for part in ("forced", "optional"):
        assert attend.ticks[part] == want[part][0] > 0 and attend.near[part] == want[part][1]
        assert attend.share(part) == want[part][1] / want[part][0]


def test_o2_rung_a_compares_nurseries_with_their_pool():
    import scripts.o2_rung_a as rung
    a = {("p1", 200): 0.5, ("p1", 201): 0.2, ("p2", 200): 0.4}
    mean, down, up = rung.compare(a, {"p1": 0.3, "p2": 0.4}, pooled=True)   # 0.2, -0.1, 0.0
    assert (round(mean, 9), down, up) == (round(0.1 / 3, 9), 1, 1)
    mean, down, up = rung.compare(a, {("p1", 200): 0.1, ("p2", 200): 0.5}, pooled=False)
    assert (round(mean, 9), down, up) == (0.15, 1, 1)


def test_o2_floor_spearman_and_selection_differential():
    import numpy as np
    import scripts.o2_floor as floor
    assert floor.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == 1.0
    assert floor.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == -1.0
    assert list(floor.rank(np.array([5.0, 1.0, 5.0]))) == [1.5, 0.0, 1.5]
    lives = [dict(id=i, attendance=a, rate=r, offspring=o, hall=h, copies=c, lifetime=100, stink=0.1, low_nutrient=0.5)
             for i, (a, r, o, h, c) in enumerate([(0.1, 2.0, 0, 0.0, 0), (0.3, 1.0, 0, 1.0, 1),
                                                   (0.5, 1.0, 1, 0.0, 0), (0.9, 0.5, 3, 1.0, 2)])]
    s = floor.summarize([{"lives": lives, "new": {"birth": 4, "hall copy": 3, "living copy": 1, "other": 0}}])
    assert s["lives"] == 4 and s["rho_offspring"] > 0.9 and s["rho_rate"] < -0.9
    plain = np.mean([0.1, 0.3, 0.5, 0.9])
    assert s["diff_births"] == (0.5 * 1 + 0.9 * 3) / 4 - plain
    assert s["diff_both"] == (0.3 * 1 + 0.5 * 1 + 0.9 * 5) / 7 - plain


def test_o2_calibrate_shortfall_counts_starving_and_thin_ticks():
    import numpy as np
    import scripts.o2_calibrate as cal
    from sim import Config, Simulation
    sim = Simulation(Config(size=12, initial_npcs=6, seed=5, nutrient_decay=0.02), log_every=10_000)
    short = cal.Shortfall(sim, since=0, min_ticks=1)
    ticks = starving = thin = 0
    for _ in range(60):
        sim.step()
        short.after_tick()
        for n in sim.npcs:
            ticks += 1
            starving += float(np.min(n.nutrients)) < sim.cfg.starving_threshold
            thin += n.body < sim.cfg.min_body_mass
    r = short.result()
    assert r["npc_ticks"] == ticks and r["starving"] == starving / ticks > 0 and r["thin"] == thin / ticks


def test_o2_calibrate_counts_lives_ended_and_splits_them_by_beginning():
    import scripts.o2_calibrate as cal
    from sim import Config, Simulation
    assert [cal.beginning(o, s) for o, s in ((cal.BIRTH, -1), (cal.COPY, 7), (cal.CROSS, -1), (0, -1))] ==         ["born", "hall", "living", "start"]
    sim = Simulation(Config(size=10, initial_npcs=8, seed=3, nutrient_decay=0.05, old_age=60, min_population=4),
                     log_every=10_000)
    short = cal.Shortfall(sim, since=0, min_ticks=1)
    ended, before = 0, set()
    for _ in range(300):
        sim.step()
        short.after_tick()
        now = {n.id for n in sim.npcs}
        ended += len(before - now)
        before = now
    r = short.result()
    assert ended > 0 and short.ended == ended and r["turnover"] == 1000 * ended / r["npc_ticks"]
    assert sum(r[f"lives_{b}"] for b in cal.BEGINNINGS) == r["lives"] == ended


def test_o2_calibrate_never_eater_ceiling():
    import scripts.o2_calibrate as cal
    from sim import Config
    assert abs(cal.ceiling(Config(nutrient_decay=0.003)) - 25 / 125) < 1e-12        # 2D: 100 ticks fed, 25 starving
    assert abs(cal.ceiling(Config(nutrient_decay=0.00108)) - 25 / (25 + 0.3 / 0.00108)) < 1e-12
    assert cal.ceiling(Config(collapse_nutrient_floor=0.05)) == 1.0                  # wakes up starving
    # floor 0.55: heals for 50 ticks (to full health), then 50 ticks starving after 150 fed
    assert abs(cal.ceiling(Config(nutrient_decay=0.003, collapse_nutrient_floor=0.55)) - 50 / 200) < 1e-12


def test_o2_target_bilinear_and_solve_recover_a_known_setting():
    import numpy as np
    import scripts.o2_target as tg
    xs, ys = np.array([-9.0, -7.0, -5.6]), np.array([0.0, 1.0, 2.5])
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    z = {"norm": 0.5 + 0.02 * gx - 0.05 * gy, "fed": 0.9 + 0.1 * gx + 0.2 * gy}   # linear: exact
    x, y = np.array([-8.0, -6.1]), np.array([0.4, 2.0])
    assert np.allclose(tg.bilinear(xs, ys, z["norm"], x, y), 0.5 + 0.02 * x - 0.05 * y)
    want = (-6.5, 1.2)
    target = (0.5 + 0.02 * want[0] - 0.05 * want[1], 0.9 + 0.1 * want[0] + 0.2 * want[1])
    s = tg.solve(xs, ys, z, target, (0.01, 0.01), steps=601)
    assert abs(np.log2(s["food"]) - want[0]) < 0.02 and abs(s["wage"] - want[1]) < 0.02 and s["error"] < 0.1


def test_o2_race_grid_lines_up_brains_and_scenarios():
    import numpy as np
    import scripts.o2_race as race
    rows = [{"nursery": n, "entry": e, "seed": s, "optional": 10 * e + s}
            for n in ("b", "a") for e in (1, 0) for s in (7, 5)]
    g, brains = race.grid(rows, "optional")
    assert brains == [("a", 0), ("a", 1), ("b", 0), ("b", 1)]
    assert np.array_equal(g, [[5, 7], [15, 17], [5, 7], [15, 17]])


def test_m2_verdict_applies_the_ladder_goals_per_source():
    import scripts.m2_verdict as mv

    def row(source, seed, **kw):
        base = {"dims": 4, "source": source, "seed": seed, "collapse_rate": 0.01, "min_nutrient": 0.9,
                "diet_diversity": 0.85, "zone_types_per_life": 2.7, "approach_excess": 0.03}
        return {**base, **kw}

    rows = [row("scratch", s, collapse_rate=0.2, approach_excess=0.0) for s in (0, 1)]
    rows += [row("good", s) for s in (0, 1)]
    rows += [row("thin", 0, diet_diversity=0.79), row("thin", 1, diet_diversity=0.79)]       # 4D diet goal 0.8
    rows += [row("stray", 0), row("stray", 1, approach_excess=-0.01)]                        # one world off
    got = {v["source"]: [k for k, ok in v["goals"].items() if not ok] for v in mv.verdicts(rows)}
    assert got == {"good": [], "thin": ["diet"], "stray": ["seeks diet"]}


def _raced(scores):
    """Brain means as o2_race_loop.brain_means gives them: {(nursery, entry): (fed, merit)}."""
    return [{"nursery": n, "entry": e, "fed": f, "merit": m, "optional": 0.1, "collapses": 1.0, "eat_pack": 0.0}
            for (n, e), (f, m) in scores.items()]


def test_race_loop_selects_by_arm():
    import scripts.o2_race_loop as loop
    brains = _raced({("a", 0): (0.9, 5.0), ("a", 1): (0.1, 0.1), ("b", 0): (0.5, 1.0), ("b", 1): (0.6, 2.0)})
    assert [(n, e) for n, e, _ in loop.select("brains", brains, 3)] == [("a", 0), ("b", 1), ("b", 0)]
    assert [(n, e) for n, e, _ in loop.select("halls", brains, 3)] == [("b", 1), ("b", 0)]  # b's mean 0.55 > a's 0.5
    assert [(n, e) for n, e, _ in loop.select("control", brains, 2)] == [("a", 1), ("b", 0)]  # lowest merit first


def test_race_loop_never_scores_attendance():
    import random
    import scripts.o2_race_loop as loop
    brains = _raced({(n, e): (0.1 * e + (0.05 if n == "b" else 0), float(e)) for n in "ab" for e in range(5)})
    before = {arm: loop.select(arm, brains, 4) for arm in loop.ARMS}
    for b in brains:
        b["optional"], b["collapses"], b["eat_pack"] = random.random(), random.random(), random.random()
    assert {arm: loop.select(arm, brains, 4) for arm in loop.ARMS} == before


def test_race_loop_scenarios_and_crossover_pairs():
    import numpy as np
    import scripts.o2_race_loop as loop
    assert loop.scenario_seeds(1, 3) == loop.scenario_seeds(1, 3) != loop.scenario_seeds(2, 3)
    assert not set(loop.scenario_seeds(0, 8)) & set(loop.scenario_seeds(1, 8))
    brains = _raced({(n, e): (0.1 * i, 0.0) for i, n in enumerate("abcd") for e in range(4)})
    pairs = loop.cross_pairs(brains, 6, np.random.default_rng(0))
    tops = {"d", "c", "b"}                                           # the 3 best-racing halls
    within = [p for p in pairs if p[0] == "within"]
    across = [p for p in pairs if p[0] == "across"]
    assert len(within) == len(across) == 6
    assert all(p[0] == q[0] and p[1] != q[1] and p[0] in tops for _, p, q in within)
    assert all(p[0] != q[0] and {p[0], q[0]} <= tops for _, p, q in across)


def test_race_loop_distance():
    from sim.brain import Brain
    import numpy as np
    import scripts.o2_race_loop as loop
    a = Brain.random(5, 3, 2, np.random.default_rng(1))
    assert loop.distance(a, a) == 0.0
    b = Brain.random(5, 3, 2, np.random.default_rng(2))
    assert loop.distance(a, b) > 0.5


def test_race_loop_fed_and_collapses_score():
    import numpy as np
    import scripts.o2_race_loop as loop
    assert list(loop.ranks(np.array([3.0, 1.0, np.nan, 1.0]), True)) == [1.0, 0.5, 0.0, 0.5]
    brains = _raced({("a", 0): (0.9, 0.0), ("a", 1): (0.8, 0.0), ("b", 0): (0.7, 0.0)})
    for b, c in zip(brains, (3.0, 1.0, 0.5)):          # the best-fed collapses most
        b["collapses"] = c
    assert loop.race_scores(brains, "fed+collapses") == [0.5, 0.5, 0.5]
    brains[2]["collapses"] = 2.0                           # now a1 is best fed-and-safe
    assert [(n, e) for n, e, _ in loop.select("brains", brains, 1, "fed+collapses")] == [("a", 1)]
    assert [(n, e) for n, e, _ in loop.select("brains", brains, 1, "fed")] == [("a", 0)]


def test_race_loop_cause_shares():
    """brain_means: potty and stink shares of the race worlds' collapses (relay item D3);
    rows from before the per-cause counts give nan, not 0."""
    import math
    import scripts.o2_race_loop as loop
    from sim.stats import CAUSES
    base = {"nursery": "a", "entry": 0, "merit": 0.0, "optional": 0.1, "fed": 0.5, "collapses": 1.0}
    causes = {f"collapse_{c}": 0 for c in CAUSES}
    rows = [{**base, **causes, "collapse_potty": 3, "collapse_stink": 1},
            {**base, **causes, "collapse_potty": 1, "collapse_body_starve": 3}]
    b, = loop.brain_means(rows)
    assert (b["potty_share"], b["stink_share"]) == (0.5, 0.125)
    old, = loop.brain_means([base])
    assert math.isnan(old["potty_share"]) and math.isnan(loop.summary([old])["stink_share"])


def test_the_worker_steps_off_its_post_off_shift():
    """o2_check.StayAtWork(leave=True), for the zero-food world's post pain."""
    import scripts.o2_check as o2_check
    from sim import Config, Simulation, work
    for dims in (2, 4):
        sim = Simulation(Config(dims=dims, size=8, initial_npcs=1, min_population=0, seed=3, adult_age=0,
                                n_posts=1, day_length=20, shift_length=6, frazzled_ticks=0))
        worker = o2_check.StayAtWork(leave=True)
        sim.overrides = {n.id: worker for n in sim.npcs}
        npc = sim.npcs[0]
        npc.pos = sim.posts[0][0]
        sim.run(8)                                   # into the off shift: two steps away
        cell = sim.posts[0][0]
        assert not work.within_reach(sim.npcs[0].pos, cell, sim.cfg.size)
        assert int(abs(work.wrapped_delta(sim.npcs[0].pos, cell, sim.cfg.size)).sum()) == 2


def test_zero_food_rules_turn_off_wild_food_and_keep_rung_b():
    import scripts.o2_zero_food as zf
    rules = zf.zero_food(3.0, 0.01, {"carry_capacity": 2})
    assert rules["initial_food_fraction"] == 0 and rules["forced_share"] == 0 and rules["wage_rule"] == "pack"
    assert rules["carry_body_ratio"] == 3.0 and rules["post_pain"] == 0.01 and rules["carry_capacity"] == 2
    assert rules["unemployment_dole"] and not zf.zero_food(3.0, 0.01, {}, dole=False)["unemployment_dole"]


def test_head_to_head_parses_pools_and_averages_per_brain():
    import scripts.o2_head_to_head as h2h
    assert h2h.pairs(["a=x/y", "b c=z"]) == {"a": "x/y", "b c": "z"}
    with pytest.raises(SystemExit):
        h2h.pairs(["nopath"])
    worlds, pools = h2h.defaults(4)
    assert set(worlds) == {"rung B", "zero food"} and "zero-food best" in pools
    rows = [{"world": "w", "pool": "p", "entry": 0, "optional": o, "fed": f, "collapses": 1.0, "eats": 10,
             "eats_pack": 1} for o, f in ((0.2, 0.4), (0.4, 0.6))]
    (m,) = h2h.brain_means(rows)
    assert m["optional"] == pytest.approx(0.3) and m["fed"] == pytest.approx(0.5) and m["eat_pack"] == 0.1


def test_race_fit_splits_a_worker_net_off_one_net_brains():
    """o2_race.fit in a worker-net world (O3b): a one-net brain gets a worker that is an
    exact copy of its forager, as seed_brains splits a pool, and the race can set it;
    a brain that has a worker keeps it; a one-net world leaves brains alone."""
    import numpy as np
    import scripts.o2_race as race
    from sim import Config, Simulation
    for dims in (2, 4):
        sim = Simulation(Config(dims=dims, size=6, initial_npcs=2, n_posts=1, worker_net=True,
                                freeze_forager=True, seed=5))
        plain = Simulation(Config(dims=dims, size=6, initial_npcs=2, n_posts=1, seed=5))
        old = plain.npcs[0].brain
        assert old.worker is None and race.fit(old, plain) is old
        fitted = race.fit(old, sim)
        fitted.check(*sim.brain_spec())
        for name in ("w1", "b1", "w2", "b2"):
            assert np.array_equal(getattr(fitted.worker, name), getattr(old, name))
        sim.npcs[0].brain = fitted                     # a one-net brain here would raise
        mine = sim.npcs[1].brain
        assert race.fit(mine, sim).worker is mine.worker


def test_race_loop_worker_ticks_means():
    """brain_means: worker_ticks is the mean over scenarios; rows from before O3 give nan."""
    import math
    import scripts.o2_race_loop as loop
    base = {"nursery": "a", "entry": 0, "merit": 0.0, "optional": 0.1, "fed": 0.5, "collapses": 1.0}
    b, = loop.brain_means([{**base, "worker_ticks": 100}, {**base, "worker_ticks": 300}])
    assert b["worker_ticks"] == 200.0
    old, = loop.brain_means([base])
    assert math.isnan(old["worker_ticks"])


def test_race_loop_sandbox_jobs():
    """brain_means keeps sandbox task counts as means per race world (G2a); rows from before
    give nan, and jobs_share is done / opened over the brains (nan with nothing opened)."""
    import math
    import scripts.o2_race_loop as loop
    base = {"nursery": "a", "entry": 0, "merit": 0.0, "optional": 0.1, "fed": 0.5, "collapses": 1.0}
    rows = [{**base, "sandbox_opened": 40, "sandbox_done": 2, "sandbox_refused": 5},
            {**base, "sandbox_opened": 60, "sandbox_done": 8, "sandbox_refused": 1}]
    b, = loop.brain_means(rows)
    assert (b["sandbox_opened"], b["sandbox_done"], b["sandbox_refused"]) == (50.0, 5.0, 3.0)
    assert loop.jobs_share([b]) == 0.1
    old, = loop.brain_means([base])
    assert math.isnan(old["sandbox_done"]) and math.isnan(loop.jobs_share([old]))


def test_race_loop_round_schedules():
    """Relay item Z: --hunger scales both hunger keys of the world's own values, --mutations
    sets mutations_per_birth, one value per round with the last holding; none, no overrides."""
    import scripts.o2_race_loop as loop
    rules = {"nutrient_decay": 0.002, "metabolism_rate": 0.01, "seed": 1}
    s = {"hunger": [0.5, 2.0], "mutations": [120, 60, 30]}
    assert loop.round_overrides(rules, 0, s) == {"nutrient_decay": 0.001, "metabolism_rate": 0.005,
                                                 "mutations_per_birth": 120.0}
    assert loop.round_overrides(rules, 5, s) == {"nutrient_decay": 0.004, "metabolism_rate": 0.02,
                                                 "mutations_per_birth": 30.0}
    assert loop.round_overrides(rules, 2, {"hunger": None, "mutations": None}) == {}
    assert loop.round_overrides(rules, 3, {"cue": [1.0, 0.5, 0.25, 0.0]}) == {"sandbox_chime_cue": 0.0}   # G2b
    assert loop.at_round([1, 2], 1) == 2 and loop.at_round(None, 3) is None
    assert loop.round_overrides(rules, 4, {"door": 9}) == {"wall_door_width": 9}              # WL


def test_race_loop_door_step_rule():
    """Relay item WL: the door narrows one step when the kept pool passes (collapses on the width at
    most DOOR_RATIO x the comparison world's), stays otherwise, and the ladder stops when the last
    width passes or after DOOR_STUCK rounds stuck at one width."""
    import scripts.o2_race_loop as loop
    r = loop.DOOR_RATIO
    assert loop.door_passes(1.0 * r, 1.0) and not loop.door_passes(1.01 * r, 1.0)
    assert loop.door_passes(0.0, 0.0) and not loop.door_passes(0.1, 0.0)
    assert not loop.door_passes(float("nan"), 1.0) and not loop.door_passes(1.0, float("nan"))
    widths = [15, 9, 5, 3, 1]

    def check(w, ok):
        return {"width": w, "passed": ok}
    assert loop.door_next(widths, []) == (15, None)
    assert loop.door_next(widths, [check(15, True)]) == (9, None)
    assert loop.door_next(widths, [check(15, True), check(9, False)]) == (9, None)
    assert loop.door_next(widths, [check(15, True), check(9, False), check(9, True)]) == (5, None)
    stuck = [check(15, True)] + [check(9, False)] * loop.DOOR_STUCK
    w, why = loop.door_next(widths, stuck)
    assert w == 9 and "stuck at width 9" in why
    # a pass resets the count: failures before it at another width don't add up
    assert loop.door_next(widths, [check(15, False), check(15, True), check(9, False), check(9, False)]) == (9, None)
    w, why = loop.door_next(widths, [check(x, True) for x in widths])
    assert w == 1 and "last width" in why
    assert loop.door_widths(None) is None and loop.door_widths([15, 9.0, 1]) == [15, 9, 1]
    for bad in ([9, 15], [5, 5], [3, 0], [2.5, 1]):
        with pytest.raises(SystemExit):
            loop.door_widths(bad)
    # the door check races fresh scenarios, never the round's own race scenarios
    with pytest.raises(ValueError):
        loop.door_seeds(0, loop.DOOR_SEED_OFFSET + 1)
    for rnd in range(12):
        assert not set(loop.door_seeds(rnd, 8)) & {s for k in range(12) for s in loop.scenario_seeds(k, 8)}


def test_race_loop_door_needs_rooms(monkeypatch, tmp_path):
    """--door refuses a world without the rooms pattern before any training starts."""
    import sys
    import scripts.o2_race_loop as loop
    monkeypatch.setattr(sys, "argv", ["o2_race_loop.py", "--door", "5", "3", "--set", "walls=border",
                                      "--csv", str(tmp_path / "x.json"), "--out", str(tmp_path / "out")])
    with pytest.raises(SystemExit, match="walls=rooms"):
        loop.main()


def test_z_calibrate_ends():
    """z_calibrate.ends: the easy end is the highest scale whose least-attending quarter barely
    collapses; the hard end the lowest where it collapses a lot and the most-attending doesn't."""
    import scripts.z_calibrate as z
    q = {0.1: {"low_collapses": 0.2, "high_collapses": 0.1}, 0.2: {"low_collapses": 0.5, "high_collapses": 0.2},
         0.4: {"low_collapses": 6.0, "high_collapses": 2.0}, 0.7: {"low_collapses": 9.0, "high_collapses": 1.5},
         1.0: {"low_collapses": 12.0, "high_collapses": 1.0}}
    assert z.ends(q) == (0.2, 0.7)
    assert z.ends({1.0: {"low_collapses": 3.0, "high_collapses": 3.0}}) == (None, None)


def test_hu2_ladder_arms_and_rules():
    """Relay item HU2L: every hunger x creature count with wild food off, then the anchor (wild
    food on, hunger x1, the first count); hunting worlds have no food and hunger scaled."""
    import scripts.hu2_ladder as hu
    a = hu.arms([1.0, 2.0], ["6+6", "12+12"])
    assert len(a) == 5 and a[-1] == {"dims": 2, "hunger": 1.0, "creatures": "6+6", "food": 1.0}
    assert all(x["food"] == 0.0 for x in a[:-1]) and {x["creatures"] for x in a[:-1]} == {"6+6", "12+12"}
    assert len(hu.arms([1.0], ["6+6"], anchor=False)) == 1
    assert len({hu.label(x) for x in a}) == 5
    base = hu.world_rules({"hunger": 1.0, "creatures": "6+6", "food": 1.0})
    hunt = hu.world_rules({"hunger": 2.0, "creatures": "12+12", "food": 0.0})
    assert hunt["food_growth_rate"] == 0 and hunt["initial_food_fraction"] == 0
    assert base["food_growth_rate"] > 0 and "initial_food_fraction" not in base
    assert hunt["nutrient_decay"] == pytest.approx(2 * base["nutrient_decay"])
    assert hunt["hunting"] and hunt["eat_pack_action"] and hunt["creature_counts"] == "12+12"
    assert not hunt.get("n_posts")


def test_hu2_ladder_any_dimension_and_a_random_pool():
    """Widened for relay item HU4d: arms at any dimension (HU2L's arms, without one, stay 2D), and `random` as a pool
    (the world's own brains), reported a row per arm and pool."""
    import scripts.hu2_ladder as hu
    for dims in (2, 4):
        [arm] = hu.arms([1.0], ["16+0"], anchor=False, dims=dims)
        r = hu.world_rules(arm)
        assert arm["dims"] == dims and r["dims"] == dims and r["hunting"] and r["initial_food_fraction"] == 0.0
    assert hu.world_rules({"hunger": 1.0, "creatures": "6+6", "food": 0.0})["dims"] == 2
    [arm] = hu.arms([1.0], ["16+0"], anchor=False)
    rows = hu.run_arm((arm, hu.RANDOM, [0], 40))
    assert rows[0]["source"] == "random" and rows[0]["npc_ticks"] > 0
    assert "x1 c16+0 random" in hu.report(rows, by_pool=True)


def test_hu4_nursery_thins_step_4_and_counts_quarters():
    """Relay item HU4d's nursery: 3/4 of the gym's step-4 creatures by default; per-quarter rates from the history."""
    import scripts.hu4_nursery as nu
    assert (nu.default_creatures(2), nu.default_creatures(4)) == (12, 65)
    hist = [{"tick": t, "population": 10, "births": 1, "collapses": 2, "kills": 0, "spawns": 0}
            for t in range(nu.LOG_EVERY, 4 * nu.LOG_EVERY + 1, nu.LOG_EVERY)]
    q = nu.quarters(hist, 4 * nu.LOG_EVERY)
    assert [x["pop"] for x in q] == [10.0] * 4
    assert q[0]["births"] == pytest.approx(1000 * 1 / (10 * nu.LOG_EVERY))


def test_hu2_ladder_tiny_run(tmp_path):
    """One tiny ladder run end to end: rows for every arm and pool, the measures present."""
    import json
    import scripts.hu2_ladder as hu
    out = tmp_path / "l.json"
    # 300 ticks: past LOG_EVERY, so the late half has a stats window and the summing code runs
    hu.main(["--hunger", "1", "--creatures", "2+2", "--seeds", "1", "--ticks", "300", "--jobs", "1", "--out", str(out)])
    rows = json.loads(out.read_text())["rows"]
    assert len(rows) == 2 * len(hu.NURSERIES[2])
    for r in rows:
        assert {"starving", "fed", "collapses", "strikes", "refused_share", "kills", "kills_A", "kills_B",
                "pop_mean"} <= set(r)
        assert r["npc_ticks"] > 0 and r["collapses"] >= 0 and r["kills"] == pytest.approx(r["kills_A"] + r["kills_B"])


def test_o5s_test_world_takes_extra_rules_dims_and_wage():
    """Relay item TL: o5s_test measures the three task kinds in other worlds (the loiter rules, 4D, another wage);
    the extra rules come after WORLD_SET, so they win where both name a key."""
    import scripts.o5s_test as o5s_test
    base = o5s_test.world(0.3)
    assert base["sandbox_countup"] and not base.get("post_moves")
    tl = o5s_test.world(0.3, 4, 4.0, "post_moves=true,sandbox_task_ticks=4,sandbox_effort=0.25")
    assert tl["dims"] == 4 and tl["post_moves"] and tl["sandbox_task_ticks"] == 4
    assert tl["sandbox_effort"] == 0.25                    # a later key wins over WORLD_SET's 0.5
    assert tl["sandbox_per_npc"] and tl["sandbox_filler"] and tl["sandbox_countup"]
    assert o5s_test.world_set("") == o5s_test.WORLD_SET
