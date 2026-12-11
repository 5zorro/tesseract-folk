"""The array engine (simulation.py) against the per-NPC reference engine
(reference.py): same seed, same rules, so every number must match exactly
(plan-gpu-backend (archived; docs/RELATIONSHIPS.md), G2). Worlds are small and lives short, so births,
deaths, collapses, top-ups, prayers and shared secrets all happen."""
import numpy as np
import pytest

from sim import Config, Simulation
from sim.controllers import ScriptedController
from sim.nursery import entry_to_dict
from sim.reference import ReferenceSimulation

BUSY = dict(size=12, initial_npcs=30, min_population=24, max_population=60, seed=11,
            adult_age=60, old_age=250, reproduce_min_mass=1.0, mate_cooldown=30,
            secret_interval=10, worship_piety_gain=0.3, prayer_cooldown=5, hidden_units=6)

CASES = {
    "2d": {},
    "4d": dict(dims=4, size=5, food_growth_rate=0.005),        # deaths need scarcer food since soil diffusion
    "4d, soil mining (before 2026-11-08)": dict(dims=4, size=5, soil_diffusion=0.0),
    "1d": dict(dims=1, size=60),
        "track record": dict(hall_of_fame_track_record=True, hall_of_fame_min_copies=2),
    "smiting": dict(smiting=True, smite_damage=0.2, piety_threshold=0.1),
    "harsh, no scent": dict(food_scent=False, collapse_age_penalty=100, food_growth_rate=0.005),
    "one eat, lineage off": dict(mutation_lineage=False, mutations_per_birth=0.0, two_eat_actions=False),
    "fitness-ranked hall of fame": dict(hall_of_fame_track_record=False),
    "linear brains": dict(hidden_units=0),
    "crossover top-ups": dict(topup_crossover=True, hall_of_fame_min_copies=2),
    "craving sense": dict(craving_sense=True, dims=3, size=6),
    "craving, no scent": dict(craving_sense=True, food_scent=False),
    "mate sense": dict(mate_sense=True),
    "poop and soil diffusion": dict(poop_diffusion=0.4, soil_diffusion=0.2),
    "diffusion, 4d": dict(dims=4, size=5, poop_diffusion=0.4, soil_diffusion=0.05, food_growth_rate=0.005),
    "fewer actions": dict(actions_off="pick_up+give+pray+worship+share"),
    "extra stay actions": dict(extra_stay_actions=5),
    "mate sense, 3d": dict(mate_sense=True, dims=3, size=6),
    "frozen hall of fame": dict(hall_of_fame_frozen=True),
    "birth bonus": dict(hall_of_fame_birth_weight=5.0, hall_of_fame_min_copies=2),
    "child credit": dict(hall_of_fame_child_credit=True, hall_of_fame_birth_weight=5.0,
                         hall_of_fame_min_copies=2, hall_of_fame_size=4),
    "trials": dict(hall_of_fame_trials=2, hall_of_fame_birth_weight=5.0),
    "reaction queue": dict(reaction_queue=3),
    "reaction queue, 4d": dict(dims=4, size=5, food_growth_rate=0.005, reaction_queue=2, old_age=120),   # elders die
    "reaction queue, linear brains": dict(hidden_units=0, reaction_queue=1),
    "memory slots": dict(memory_slots=4, memory_write_start=0.3),
    "memory slots and queue, 4d": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120,
                                       memory_slots=3, reaction_queue=2, memory_write_start=0.3),
    "memory slots, linear memory net": dict(memory_slots=2, memory_net_hidden=0, memory_write_start=0.5),
    "scent floor": dict(scent_floor=1.0, memory_slots=2, memory_write_start=0.3),
    "occupations": dict(n_posts=5, day_length=40, shift_length=15, frazzled_ticks=10),
    "occupations, 4d, queue": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120, n_posts=3,
                                   reaction_queue=2, day_length=30, shift_length=10, wage=0.6),
    "occupations O2": dict(n_posts=2, workers_per_post=0, forced_share=0.5, wage_rule="meal", wage=1.5,
                           post_layout="ring", day_length=40, shift_length=15, frazzled_ticks=0, reaction_queue=2),
    "occupations O2, 4d, no walk": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120, n_posts=1,
                                        workers_per_post=0, walk_to_shift=False, forced_share=0.0,
                                        wage_rule="meal", wage=1.0, day_length=30, shift_length=10),
    "outhouses": dict(n_posts=2, workers_per_post=0, forced_share=0.5, wage_rule="meal", wage=1.5, meal_breaks=4,
                      outhouses=True, metabolism_rate=0.02, day_length=40, shift_length=15, frazzled_ticks=0,
                      reaction_queue=2),
    "outhouses, 4d": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120, n_posts=1, workers_per_post=0,
                          outhouses=True, metabolism_rate=0.02, wage_rule="meal", wage=1.0, day_length=30,
                          shift_length=10),
    "eat pack, pack wage": dict(eat_pack_action=True, n_posts=2, workers_per_post=0, forced_share=0.5,
                                wage_rule="pack", wage=1.5, meal_breaks=3, carry_capacity=2.0, day_length=40,
                                shift_length=15, frazzled_ticks=0, reaction_queue=2),
    "eat pack, pack wage, 4d, memory": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120,
                                            eat_pack_action=True, n_posts=1, workers_per_post=0, wage_rule="pack",
                                            wage=1.0, day_length=30, shift_length=10, memory_slots=2,
                                            memory_write_start=0.3),
    "zero food, pain, body carry": dict(food_growth_rate=0.0, initial_food_fraction=0.0, eat_pack_action=True,
                                        n_posts=2, workers_per_post=0, forced_share=0.0, wage_rule="pack",
                                        wage=2.0, meal_breaks=3, carry_body_ratio=1.5, post_pain=0.05,
                                        day_length=40, shift_length=15, frazzled_ticks=0, reaction_queue=2),
    "compost holes, posts, eat_pack": dict(n_posts=1, compost_holes=True, compost_city_radius=3.0,
                                           compost_hole_ticks=40, eat_pack_action=True, wage_rule="pack"),
    "compost holes, 4d, no posts": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120,   # deaths by age
                                        compost_holes=True, compost_hole_ticks=25),
    "hole sense, potty pain": dict(compost_holes=True, compost_hole_ticks=30, hole_sense=True, potty_pain=0.02,
                                   potty_pain_ticks=10),
    "hole sense, posts, 4d": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120, n_posts=1,
                                  workers_per_post=0, wage_rule="meal", wage=1.0, day_length=30, shift_length=10,
                                  compost_holes=True, compost_hole_ticks=25, hole_sense=True),
    "wall sight, rooms": dict(walls="rooms", wall_sight=4),
    "wall sight, border, 4d": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120, walls="border",
                                   wall_sight=2),
    "potty pain, compost holes": dict(compost_holes=True, compost_hole_ticks=40, potty_pain=0.02,
                                      potty_pain_ticks=15),
    "potty pain, holes, outhouses, 4d": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120, n_posts=1,
                                             workers_per_post=0, outhouses=True, metabolism_rate=0.02,
                                             wage_rule="meal", wage=1.0, day_length=30, shift_length=10,
                                             compost_holes=True, compost_hole_ticks=25, potty_pain=0.03,
                                             potty_pain_ticks=8),
    "worker net (O3)": dict(n_posts=2, workers_per_post=0, forced_share=0.5, wage_rule="pack", wage=1.5,
                            eat_pack_action=True, day_length=40, shift_length=15, worker_net=True,
                            worker_lead_ticks=5, reaction_queue=2),
    "worker net, frozen forager, memory, 4d": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120,
                                                   n_posts=1, workers_per_post=0, wage_rule="meal", wage=1.0,
                                                   day_length=30, shift_length=10, worker_net=True,
                                                   worker_lead_ticks=4, freeze_forager=True, memory_slots=2,
                                                   memory_write_start=0.3),
    "worker net, linear brains": dict(n_posts=1, workers_per_post=0, day_length=30, shift_length=10,
                                      worker_net=True, worker_lead_ticks=3, hidden_units=0),
    "zero food, unemployment dole, 4d": dict(dims=4, size=5, old_age=250, food_growth_rate=0.0,
                                             initial_food_fraction=0.0, n_posts=2, workers_per_post=0,
                                             forced_share=0.0, wage_rule="pack", wage=2.0, meal_breaks=2,
                                             carry_body_ratio=2.0, post_pain=0.02, unemployment_dole=True,
                                             day_length=30, shift_length=10, adult_age=150),
    "pain, outhouses, body carry, 4d": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120, n_posts=1,
                                            workers_per_post=0, outhouses=True, metabolism_rate=0.02,
                                            wage_rule="pack", wage=1.0, carry_body_ratio=0.8, post_pain=0.05,
                                            day_length=30, shift_length=10),
    "sandbox (O5a), pack wage": dict(n_posts=2, workers_per_post=0, forced_share=0.3, wage_rule="pack", wage=1.5,
                                     eat_pack_action=True, meal_breaks=3, day_length=40, shift_length=15,
                                     sandbox=True, sandbox_task_ticks=6, sandbox_gap=1, sandbox_wage=0.5,
                                     post_pain=0.02, reaction_queue=2),
    "sandbox, worker net, 4d": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120, n_posts=1,
                                    workers_per_post=0, wage_rule="meal", wage=1.0, meal_breaks=2, day_length=30,
                                    shift_length=12, sandbox=True, sandbox_width=2, sandbox_depth=2,
                                    sandbox_task_ticks=5, sandbox_gap=0, sandbox_wage=0.4, worker_net=True,
                                    worker_lead_ticks=3, compost_holes=True, compost_hole_ticks=25),
    "sandbox chime (G1), 4d": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120, n_posts=1,
                                   workers_per_post=0, wage_rule="pack", wage=1.0, eat_pack_action=True,
                                   meal_breaks=2, day_length=30, shift_length=14, sandbox=True, sandbox_width=2,
                                   sandbox_depth=2, sandbox_task_ticks=3, sandbox_gap=0, sandbox_wage=0.4,
                                   sandbox_chime=True, sandbox_chime_delay=2, reaction_queue=2),
    "sandbox effort (G2-a option a), 2d": dict(n_posts=2, workers_per_post=0, forced_share=0.3, wage_rule="pack",
                                               wage=1.5, eat_pack_action=True, meal_breaks=3, day_length=40,
                                               shift_length=15, sandbox=True, sandbox_task_ticks=6, sandbox_gap=1,
                                               sandbox_wage=0.5, sandbox_effort=3.0, reaction_queue=2),
    "sandbox effort (G2-a option a), 4d": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120, n_posts=1,
                                               workers_per_post=0, wage_rule="meal", wage=1.0, meal_breaks=2,
                                               day_length=30, shift_length=12, sandbox=True, sandbox_width=2,
                                               sandbox_depth=2, sandbox_task_ticks=5, sandbox_gap=0,
                                               sandbox_wage=0.4, sandbox_effort=2.0),
    "sandbox chime (G1), 2d": dict(n_posts=2, workers_per_post=0, wage_rule="pack", wage=1.5, eat_pack_action=True,
                                   meal_breaks=3, day_length=40, shift_length=20, sandbox=True,
                                   sandbox_task_ticks=4, sandbox_gap=1, sandbox_wage=0.5, sandbox_chime=True,
                                   sandbox_chime_delay=5),
    "sandbox chime cue and buffer (G2b), 2d": dict(n_posts=2, workers_per_post=0, wage_rule="pack", wage=1.5,
                                                   eat_pack_action=True, meal_breaks=3, day_length=40,
                                                   shift_length=20, sandbox=True, sandbox_task_ticks=4,
                                                   sandbox_gap=1, sandbox_wage=0.5, sandbox_chime=True,
                                                   sandbox_chime_delay=3, sandbox_chime_cue=0.4,
                                                   sandbox_chime_memory=6, reaction_queue=2),
    "sandbox chime buffer (G2b), 4d": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120, n_posts=1,
                                           workers_per_post=0, wage_rule="pack", wage=1.0, eat_pack_action=True,
                                           meal_breaks=2, day_length=30, shift_length=14, sandbox=True,
                                           sandbox_width=2, sandbox_depth=2, sandbox_task_ticks=3, sandbox_gap=0,
                                           sandbox_wage=0.4, sandbox_chime=True, sandbox_chime_delay=2,
                                           sandbox_chime_memory=4),
    "sandbox per-NPC tasks with chime buffer (O5s), 2d": dict(n_posts=2, workers_per_post=0, wage_rule="pack",
                                                              wage=1.5, eat_pack_action=True, meal_breaks=3,
                                                              day_length=40, shift_length=20, sandbox=True,
                                                              sandbox_task_ticks=4, sandbox_gap=1, sandbox_wage=0.5,
                                                              sandbox_chime=True, sandbox_chime_delay=2,
                                                              sandbox_chime_memory=6, sandbox_effort=1.0,
                                                              sandbox_per_npc=True, reaction_queue=2),
    "sandbox per-NPC tasks (O5s), 4d": dict(dims=4, size=5, food_growth_rate=0.005, old_age=120, n_posts=1,
                                            workers_per_post=0, wage_rule="meal", wage=1.0, meal_breaks=2,
                                            day_length=30, shift_length=12, sandbox=True, sandbox_width=2,
                                            sandbox_depth=2, sandbox_task_ticks=5, sandbox_gap=0,
                                            sandbox_wage=0.4, sandbox_per_npc=True),
    "sandbox filler with per-NPC tasks and effort (O5s step 2b), 2d": dict(
        n_posts=2, workers_per_post=0, wage_rule="pack", wage=1.5, eat_pack_action=True, meal_breaks=3,
        day_length=40, shift_length=20, sandbox=True, sandbox_task_ticks=4, sandbox_gap=1, sandbox_wage=0.5,
        sandbox_per_npc=True, sandbox_filler=True, sandbox_filler_wage=0.2, sandbox_filler_ticks=3,
        sandbox_effort=1.0, reaction_queue=2, sandbox_width=1, sandbox_depth=3),   # 1 x 3: ~13 filler presses a run
    "sandbox filler, shared tasks (O5s step 2b), 4d": dict(
        dims=4, size=6, food_growth_rate=0.005, old_age=120, n_posts=1, workers_per_post=0, wage_rule="meal",
        wage=0.0, meal_breaks=2, day_length=30, shift_length=12, sandbox=True, sandbox_width=1, sandbox_depth=3,
        sandbox_task_ticks=5, sandbox_gap=0, sandbox_wage=0.4, sandbox_filler=True, sandbox_filler_ticks=2),  # ~5 a run
    "sandbox count-up with filler and effort (O5s step 2c), 2d": dict(
        n_posts=2, workers_per_post=0, wage_rule="pack", wage=1.5, eat_pack_action=True, meal_breaks=3,
        day_length=40, shift_length=20, sandbox=True, sandbox_task_ticks=4, sandbox_gap=1, sandbox_wage=0.5,
        sandbox_per_npc=True, sandbox_filler=True, sandbox_filler_ticks=3, sandbox_countup=True,
        sandbox_countup_ticks=2, sandbox_effort=1.0, reaction_queue=2, sandbox_width=1, sandbox_depth=3),
    "sandbox count-up (O5s step 2c), 4d": dict(
        dims=4, size=6, food_growth_rate=0.005, old_age=120, n_posts=1, workers_per_post=0, wage_rule="meal",
        wage=1.0, meal_breaks=2, day_length=30, shift_length=12, sandbox=True, sandbox_width=1, sandbox_depth=2,
        sandbox_task_ticks=5, sandbox_gap=0, sandbox_wage=0.4, sandbox_per_npc=True, sandbox_countup=True,
        sandbox_countup_ticks=1),
    "sandbox ring (LW1), pack wage": dict(n_posts=2, workers_per_post=0, forced_share=0.3, wage_rule="pack",
                                          wage=1.5, eat_pack_action=True, meal_breaks=3, day_length=40,
                                          shift_length=15, sandbox=True, sandbox_task_ticks=6, sandbox_gap=1,
                                          sandbox_wage=0.5, post_pain=0.02, sandbox_margin=1),
    "moving posts (LW2), ring, outhouses, per-NPC tasks": dict(
        n_posts=2, workers_per_post=0, forced_share=0.3, wage_rule="pack", wage=1.5, eat_pack_action=True,
        meal_breaks=3, day_length=40, shift_length=15, sandbox=True, sandbox_task_ticks=6, sandbox_gap=1,
        sandbox_wage=0.5, post_pain=0.02, sandbox_margin=1, post_moves=True, outhouses=True, sandbox_per_npc=True),
    "moving posts (LW2), rooms, outhouses, 4d": dict(dims=4, size=6, food_growth_rate=0.005, old_age=120,
                                                    walls="rooms", n_posts=2, workers_per_post=0, wage_rule="meal",
                                                    wage=1.5, day_length=30, shift_length=12, outhouses=True,
                                                    post_moves=True, post_pain=0.02),
    "too-far pain (LW3), moving posts, ring": dict(
        n_posts=2, workers_per_post=0, wage_rule="pack", wage=1.5, eat_pack_action=True, meal_breaks=3,
        day_length=40, shift_length=15, walk_to_shift=False, sandbox=True, sandbox_task_ticks=6, sandbox_gap=1,
        sandbox_wage=0.5, post_pain=0.02, sandbox_margin=1, post_moves=True, post_far_pain=0.01,
        post_far_distance=3),
    "owners loiter, others pushed out (LW8), moving posts, ring": dict(
        n_posts=2, workers_per_post=0, wage_rule="pack", wage=1.5, eat_pack_action=True, meal_breaks=3,
        day_length=40, shift_length=15, walk_to_shift=False, sandbox=True, sandbox_task_ticks=6, sandbox_gap=1,
        sandbox_wage=0.5, post_pain=0.03, sandbox_margin=1, post_moves=True, post_far_pain=0.01,
        post_far_distance=3, post_owners=2, post_pain_others=True, outhouses=True),
    "owners loiter, others pushed out (LW8), 4d, rooms": dict(dims=4, size=6, food_growth_rate=0.005, old_age=120,
                                                             walls="rooms", n_posts=3, workers_per_post=0,
                                                             wage_rule="meal", wage=1.5, day_length=30,
                                                             shift_length=12, post_pain=0.03, post_owners=1,
                                                             post_pain_others=True),
    "walls, border (T1)": dict(walls="border"),
    "walls, rooms, 4d, diffusion, mate sense": dict(dims=4, size=6, food_growth_rate=0.005, walls="rooms",
                                                     poop_diffusion=0.4, soil_diffusion=0.2, mate_sense=True),
    "walls, rooms, posts and holes": dict(walls="rooms", n_posts=2, workers_per_post=0, forced_share=0.5,
                                         wage_rule="meal", wage=1.5, day_length=40, shift_length=15,
                                         compost_holes=True, compost_hole_ticks=40, craving_sense=True),
    "walls, rooms, wide door, outhouses": dict(walls="rooms", wall_door_width=3, n_posts=3, workers_per_post=0,
                                               outhouses=True, wage_rule="meal", wage=1.5, day_length=40,
                                               shift_length=15),
    "creatures (HU1)": dict(creature_counts="4+3"),
    "creatures, 4d, rooms, all flee": dict(dims=4, size=6, food_growth_rate=0.005, walls="rooms",
                                         creature_counts="3+2", creature_move_every="2+1", creature_flees="1+1"),
    "hunting (HU2)": dict(creature_counts="5+4", hunting=True, eat_pack_action=True, carry_capacity=2.0),
    "hunting, 4d, rooms, queue, memory": dict(dims=4, size=6, food_growth_rate=0.005, walls="rooms", creature_counts="3+3",
                                              hunting=True, reaction_queue=2, memory_slots=2, memory_write_start=0.3,
                                              strike_damage=1.0, carry_capacity=0.5),
    "trials, absolute": dict(hall_of_fame_trials=1, hall_of_fame_trial_passes=1,
                             hall_of_fame_trial_max_collapses=1, hall_of_fame_trial_parents=1),
}


def snapshot(sim) -> dict:
    w = sim.world
    return {
        "tick": sim.tick, "next_id": sim.next_id,
        "npcs": sorted((n.to_dict() for n in sim.npcs), key=lambda d: d["id"]),
        "world": [a.tobytes() for a in (w.food, w.scent, w.stink, w.soil, w.poop)],
        "deity": sim.deity.to_dict(),
        "hall_of_fame": [entry_to_dict(e) for e in sim.hall_of_fame],
        "window": dict(sim.stats.window), "history": sim.stats.history, "lives": sim.stats.lives,
        "gen_lifetime": dict(sim.stats.generation_lifetime),
        "gen_collapses": dict(sim.stats.generation_collapses),
        "holes": dict(sim.holes),
        "tasks": [list(t) for t in sim.tasks], "sandbox_done": dict(sim.sandbox_done),
        "chime_heard": dict(sim.chime_heard), "npc_tasks": {k: list(t) for k, t in sim.npc_tasks.items()},
        "filler": {k: list(r) for k, r in sim.filler.items()},
        "countup": {k: list(c) for k, c in sim.countup.items()},
        "posts": [(tuple(int(v) for v in c), int(t)) for c, t in sim.posts],
        "creatures": [(c.id, c.kind, c.cell, c.body, c.health) for c in sim.creatures],
        "next_creature_id": sim.next_creature_id,
        "creature_scent": None if sim.creature_scent is None else sim.creature_scent.tobytes(),
    }


def assert_same(a: dict, b: dict) -> None:
    for key in a:
        if key == "npcs":
            assert [d["id"] for d in a[key]] == [d["id"] for d in b[key]], f"tick {a['tick']}: NPC ids differ"
            for x, y in zip(a[key], b[key]):
                for field in x:
                    assert x[field] == y[field], f"tick {a['tick']}: NPC {x['id']} {field} differs"
        else:
            assert a[key] == b[key], f"tick {a['tick']}: {key} differs"


@pytest.mark.parametrize("case", CASES)
def test_engines_agree_exactly(case):
    cfg = Config(**{**BUSY, **CASES[case]})
    ref, arr = ReferenceSimulation(cfg, log_every=50), Simulation(cfg, log_every=50)
    assert_same(snapshot(ref), snapshot(arr))
    for _ in range(6):
        ref.run(50)
        arr.run(50)
        assert_same(snapshot(ref), snapshot(arr))
    totals = arr.stats.history
    assert sum(h["births"] for h in totals) > 0 and sum(h["deaths"] for h in totals) > 0, \
        "the case should exercise births and deaths"


@pytest.mark.parametrize("case", [None, "worker net (O3)", "sandbox (O5a), pack wage"])   # worker_ticks counted alike (review 2026-11-28)
def test_engines_agree_with_controllers(case):
    cfg = Config(**{**BUSY, **(CASES[case] if case else {})})
    ref, arr = ReferenceSimulation(cfg, log_every=50), Simulation(cfg, log_every=50)
    ctrl = ScriptedController()
    for _ in range(200):
        for sim in (ref, arr):        # every other NPC (by id) on the scripted controller
            sim.overrides = {n.id: ctrl for n in sim.npcs if n.id % 2 == 0}
        ref.step()
        arr.step()
    assert_same(snapshot(ref), snapshot(arr))


@pytest.mark.parametrize("case", CASES)
def test_sense_at_is_a_real_npcs_senses_on_that_cell(case):
    """sense_at (the viewer's hover, item V2) equals what the NPC senses after really moving
    there, in both engines alike, and leaves its position as it was."""
    cfg = Config(**{**BUSY, **CASES[case]})
    ref, arr = ReferenceSimulation(cfg, log_every=50), Simulation(cfg, log_every=50)
    ref.run(60)
    arr.run(60)
    cells = [arr.npcs[-1].pos, tuple([0] * cfg.dims), tuple([cfg.size - 1] * cfg.dims)]
    for cell in cells:
        got = []
        for sim in (ref, arr):
            b = sim.npcs[0]
            home = b.pos
            at = sim.sense_at(b, cell)
            assert b.pos == home
            b.pos = cell                     # now really move it there
            real = sim.sense(b, sim._spatial_index())
            b.pos = home
            assert np.array_equal(at, real), f"{case}: sense_at differs from the real senses at {cell}"
            got.append(at)
        assert np.array_equal(*got), f"{case}: the engines' sense_at differ at {cell}"
    with pytest.raises(ValueError):
        arr.sense_at(arr.npcs[0], (cfg.size,) * cfg.dims)


def test_slot_layout_doesnt_matter():
    """Reloading everyone in reverse puts NPCs in other slots; nothing may change."""
    cfg = Config(**BUSY)
    a, b = Simulation(cfg, log_every=50), Simulation(cfg, log_every=50)
    for _ in range(10):
        b.npcs = list(reversed(b.npcs))
        a.run(30)
        b.run(30)
    assert_same(snapshot(a), snapshot(b))
    assert not np.array_equal(a.pop.id[a.pop.live()], b.pop.id[b.pop.live()])


# ---------------------------------------------------------------- G3: batches
from sim.simulation import Batch  # noqa: E402

MIXED = [dict(seed=1), dict(seed=2), dict(seed=1, metabolism_rate=0.012, bite_size=0.3),
         dict(seed=3, smiting=True, piety_threshold=0.1, stink_decay=0.05),
         dict(seed=4, hall_of_fame_track_record=True, food_growth_rate=0.01, old_age=200),
         dict(seed=5, poop_diffusion=0.3, soil_diffusion=0.3)]       # beside worlds without it


@pytest.mark.parametrize("extra", [{}, dict(dims=4, size=5), dict(two_eat_actions=True, food_scent=False),
                                   dict(n_posts=4, day_length=30, shift_length=10, reaction_queue=2),
                                   dict(n_posts=2, workers_per_post=0, forced_share=0.5, wage_rule="meal",
                                        wage=1.5, day_length=30, shift_length=10, outhouses=True,
                                        metabolism_rate=0.02),
                                   dict(n_posts=2, workers_per_post=0, wage_rule="meal", wage=1.5, day_length=30,
                                        shift_length=10, post_pain=0.03, post_owners=1,
                                        post_pain_others=True)])     # LW8: owners grouped by world and post
def test_a_batch_matches_its_worlds_run_alone(extra):
    cfgs = [Config(**{**BUSY, **extra, **v}) for v in MIXED]
    alone = [Simulation(c, log_every=50) for c in cfgs]
    together = [Simulation(c, log_every=50) for c in cfgs]
    batch = Batch(together)
    ctrl = ScriptedController()
    for _ in range(300):
        for sims in (alone, together):          # controllers in one world too
            sims[1].overrides = {n.id: ctrl for n in sims[1].npcs if n.id % 3 == 0}
        for sim in alone:
            sim.step()
        batch.step()
    for a, b in zip(alone, together):
        assert_same(snapshot(a), snapshot(b))
        assert a.total_mass() == b.total_mass()


def test_batches_need_matching_shapes_and_ticks():
    a, b = Simulation(Config(**BUSY)), Simulation(Config(**{**BUSY, "dims": 3, "size": 6}))
    with pytest.raises(ValueError, match="dims"):
        Batch([a, b])
    c = Simulation(Config(**{**BUSY, "seed": 99}))
    c.run(3)
    with pytest.raises(ValueError, match="same tick"):
        Batch([a, c])


def test_a_stale_view_cant_read_another_worlds_npc():
    """Ids repeat across a batch's worlds, so a view checks its world too."""
    a, b = Simulation(Config(**BUSY)), Simulation(Config(**{**BUSY, "seed": 12}))
    batch = Batch([a, b])
    gone = a.npcs[-1]
    record = b.pop.record(b.npcs[0]._slot)
    record.id = gone.id                               # same id, other world
    batch.pop.alive[gone._slot] = False
    assert batch.pop.add(record, 1) == gone._slot      # it takes the freed slot
    with pytest.raises(LookupError, match="gone"):
        gone.body


def test_set_rule_changes_one_world_mid_run():
    """A rule changed mid-run (Simulation.set_rule) acts like a world built with it."""
    base = dict(BUSY, seed=5)
    a, b = Simulation(Config(**base), log_every=50), Simulation(Config(**base), log_every=50)
    ref = ReferenceSimulation(Config(**base), log_every=50)
    batch_mates = [Simulation(Config(**dict(base, seed=s)), log_every=50) for s in (6, 7)]
    from sim.simulation import Batch
    Batch([a, *batch_mates])
    for sim in (a, b, ref):
        sim.run(40)
    for sim in (a, b):
        sim.set_rule("nutrient_decay", 0.02)
        sim.set_rule("old_age", 120)
    ref.cfg.nutrient_decay, ref.cfg.old_age = 0.02, 120
    assert batch_mates[0].batch.par["nutrient_decay"][1] == batch_mates[0].cfg.nutrient_decay != 0.02
    for sim in (a, b, ref):
        sim.run(80)
    assert_same(snapshot(ref), snapshot(b))
    assert_same(snapshot(b), snapshot(a))
    with pytest.raises(ValueError):
        a.set_rule("hidden_units", 4)
    with pytest.raises(ValueError):
        a.set_rule("precision", "float32")
