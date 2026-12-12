# Architecture: what is built, layer by layer

This file says what exists in the code today, plus one list of pieces 5zorro decided that aren't
built yet ("Planned subnets and their gyms", and the rows marked **no**; 5zorro asked for them here,
2026-12-09). It is not a plan: the design and its reasons are in `docs/DESIGN.md`, measured results are in
`docs/RELATIONSHIPS.md`, and work still to do is in the `docs/plan-*.md` files.

**How this was checked (2026-12-09, by the AI-LLM for 5zorro):** `sim/config.py` was read
in full; each setting below was searched for in both engines (`sim/simulation.py`,
`sim/reference.py`, or a shared module both call) and in `tests/`. Plan text was not
trusted on its own. When the code changes, update the row here in the same commit.

**Terms.**
- **Built**: the rule is in the code and has tests.
- **Default**: what a plain `Config()` does. "Off" means the rule exists but a world only
  has it when a setting turns it on. Numbers in this column were copied from `sim/config.py`
  on 2026-12-09; where they differ, `sim/config.py` is right.
- **Both engines**: the array engine (`sim/simulation.py`, which every run uses) and the
  reference engine (`sim/reference.py`, the rules one NPC at a time, used only as the test
  oracle) follow the rule, and `tests/test_engines.py` checks that they agree exactly.
  Rules in a shared module (`sim/work.py`, `sim/sandbox.py`, `sim/compost.py`,
  `sim/creatures.py`, `sim/deity.py`) are called by both engines.
- **Settings**: fields of `Config` in `sim/config.py`, the one home of every tunable
  number. Their comments there say what each does and who chose it.
- **Plan or evidence**: plan-m1, plan-m2, plan-m3 and plan-gpu-backend are deleted, and the
  finished parts of plan-occupations and plan-memory-reaction removed; every such pointer
  opens from git as `docs/RELATIONSHIPS.md` "Archived plans" says. Pointers to
  `openitems.md` and to Shelf cards name the maintainer's private notes (not in the public
  repository); the fact itself is in the row.

## The layers

Each layer has one job. The numbering is a reading order, not an import rule (checked
2026-12-09): `sim/world.py` imports only `sim/config.py`, the world-rule modules import the world
and keyed randomness but never an engine, and the engines (layer 6) tie everything together;
`sim/npc.py` holds the brain fields too, so it imports `sim/brain.py`.

| Layer | Its one job | Where |
|---|---|---|
| 1. World | Hold the map and the conserved matter on it; spread the signals | `sim/world.py` |
| 2. Body | Turn food into body, body into poop; hunger, health, age, birth, death | `sim/npc.py` (data), both engines (rules) |
| 3. Brain | Turn senses into one action a tick | `sim/brain.py`, `sim/npc.py`, both engines |
| 4. World-rule modules | Extra rules a world can switch on: work, sandbox, holes, creatures, the deity | `sim/work.py`, `sim/sandbox.py`, `sim/compost.py`, `sim/creatures.py`, `sim/deity.py` |
| 5. Selection | Who gets copied: hall of fame, top-ups, trials, mutation | both engines, `sim/trials.py`, `sim/nursery.py` |
| 6. Engines and determinism | Run the tick the same way every time, on any backend; count what happened | `sim/simulation.py`, `sim/reference.py`, `sim/keyed.py`, `sim/population.py`, `sim/stats.py` |
| 7. Training tools | Breed and test brains: nurseries, races, ladders, gyms | `scripts/` |
| 8. Viewer | Show a world and every number in it | `scripts/view.py`, `view-2d.bat` |
| 9. Native core | The brain's forward pass in C++, for the game port | `core/` |

Rules that hold across every layer (mass conservation, N dimensions, no ML frameworks,
`sim/` never imports rendering, determinism, no outside I/O) are in `AGENT_CONVENTIONS.md`
"Rules that keep the C++ port easy", their one home.

## 1. World

| System | Built | Default | Settings | Module | Tests | Plan or evidence |
|---|---|---|---|---|---|---|
| N-dimensional wrapped grid | yes | 2D, size 32 | `dims`, `size`, `seed` | `sim/world.py` | `test_world.py` | DESIGN §10; ROADMAP M0 |
| Soil (conserved mass) and its spread | yes | on, spread 0.1 | `initial_soil_per_cell`, `soil_diffusion` | `sim/world.py` (`diffuse_mass`) | `test_soil_clamp.py`, `test_world.py` | plan-m3 S3b |
| Food: types, patches, growth from soil | yes | 3 types, 3 patches each, separate layout | `n_food_types`, `food_patches_per_type`, `food_patch_radius`, `food_growth_rate`, `food_layout`, `food_baseline_fraction` | `sim/world.py` | `test_zones.py`, `test_simulation.py` | plan-m1, plan-m2 |
| Poop and its decay into soil | yes | on; poop spread off | `poop_decompose_rate`, `poop_diffusion` | `sim/world.py` | `test_world.py` | DESIGN §5-6 |
| Stink (a signal, not mass): emission, spread, decay, damage | yes | on | `stink_*` | `sim/world.py`, both engines | `test_causes.py` | plan-m3 "K against stink decay" |
| Food scent (a signal) and the nose's noise floor | yes | scent on; floor 0 | `food_scent`, `scent_*`, `scent_min_food`, `scent_floor` | `sim/world.py`, both engines | `test_scent.py` | plan-m1 slice 6; plan-memory-reaction MR2b |
| Walls ("border", "rooms") with a doorway width | yes, both engines | off | `walls`, `wall_door_width` | `sim/world.py` (`wall_mask`) | `test_walls.py`, `test_t1_walls.py` | plan-sidescroller rung 1 |
| Shortest path around walls (for scripted walks) | yes | on, but only acts with walls | `walk_around_walls` | `sim/world.py` (`path_steps`, `MAX_PATH_MAPS`) | `test_walk.py` | plan-sidescroller rung 1 "The walk goes around walls" |
| Wall sight: axis rays, one per axis direction, each the nearness of the first wall within range (no facing; last in the sense vector) | yes, both engines | off | `wall_sight` (range in cells; 0 off) | `sim/sight.py` (`inputs`, `rays`, `sense`) | `test_wall_sight.py`, `test_engines.py` | `docs/plan-wall-sense.md` (relay item WS; the AI-LLM's design from card SC1-a's axis rays, vetoable) |
| Line of sight for other things, a facing direction (view cones), climbable cells (side-scroller rungs 2-7) | **no** | | | | | plan-sidescroller rungs 2-7; Shelf SC1-a (decided; its axis rays are built for walls only) |

Walls are not wall-aware for the senses: every direction sense still points the
wrap-around way (Shelf card T1-a, decided 2026-12-05: brains are to learn it). Without
`wall_sight` no NPC can sense a wall except by `moved` = 0 after a bump.

## 2. Body

| System | Built | Default | Settings | Module | Tests | Plan or evidence |
|---|---|---|---|---|---|---|
| Metabolism: body to bowel, bowel accidents | yes | on | `metabolism_rate`, `bowel_capacity` | both engines | `test_simulation.py` | DESIGN §5 |
| Nutrients, satiation, starvation, healing | yes | on, `nutrient_decay` 0.003 | `n_nutrients`, `nutrition_per_bite`, `nutrient_decay`, `satiation_*`, `starving_threshold`, `starvation_damage`, `heal_rate`, `min_body_mass` | both engines | `test_simulation.py`, `test_causes.py` | plan-m2 |
| Idle hunger (standing still costs more) | yes | on | `idle_grace_ticks`, `idle_hunger_multiplier`, `busy_resets_idle` | both engines | `test_idle.py` | plan-m3 item H |
| Eating: two eat actions, eat from the pack, carry room | yes | two eat actions on; pack off; carry by body off | `two_eat_actions`, `eat_pack_action`, `carry_capacity`, `carry_body_ratio`, `bite_size` | both engines | `test_eat_actions.py`, `test_eat_pack.py`, `test_zero_food.py` | plan-m2 3f; plan-occupations O2 |
| Aging, collapse (young) and death (elders) | yes | on | `adult_age`, `old_age`, `elder_decline`, `collapse_*` | both engines | `test_causes.py` | DESIGN §4 |
| Mating and births (mass paid by both parents) | yes | on | `reproduce_min_mass`, `child_mass`, `mate_window`, `mate_cooldown` | both engines | `test_engines.py`, `test_senses.py`; the stability check: `test_stability.py` | plan-m3 |
| Activity-gated clock (aging pauses while the player is away) | yes | aging only | `freeze_all_when_afk` | `sim/clock.py` | `test_simulation.py` | DESIGN §4 |

## 3. Brain

| System | Built | Default | Settings | Module | Tests | Plan or evidence |
|---|---|---|---|---|---|---|
| The forager net: one hidden layer, 2 recurrent memory units, JSON weights | yes | 16 hidden | `hidden_units`, `memory_units`, `action_temperature` | `sim/brain.py` (a narrower pool brain gains silent hidden units, `Brain.grow_hidden`, in `nursery.seed_brains` and `o2_race.fit`) | `test_brain.py`, `test_grow_hidden.py` | DESIGN §3; plan-brain-size (the test of 16: BS1 built) |
| Senses (the input vector; its layout by group) | yes | | sense switches below | both engines; `Simulation.sense_layout`, `sense_at` | `test_senses.py` | viewer hover (relay item V2) |
| Craving sense, mating sense with pheromone | yes | off | `craving_sense`, `mate_sense`, `pheromone_*` | both engines | `test_senses.py` | plan-m2 R8, R9 |
| Actions (outputs) and switching optional ones off | yes | | `actions_off`, `extra_stay_actions`, `new_output_bias` | `sim/npc.py` (`build_actions`) | `test_eat_actions.py` | plan-m2 R7 "Outputs vs training time" |
| Reaction queue (an action lands Q ticks after it is chosen; the queue is sensed) | yes | off | `reaction_queue` | `sim/npc.py`, both engines | `test_reaction_queue.py` | plan-memory-reaction MR1 |
| Memory slots and the memory net | yes | off | `memory_slots`, `memory_net_hidden`, `memory_tau`, `memory_write_start` | `sim/npc.py`, `sim/brain.py` | `test_memory_slots.py` | plan-memory-reaction MR2 |
| Worker net (a second net, switched in by the shift); frozen forager | yes | off | `worker_net`, `worker_lead_ticks`, `freeze_forager` | `sim/brain.py`, `sim/work.py` (`worker_in_charge`) | `test_worker_net.py` | plan-occupations O3 |
| Controllers (a script or an outside model drives one NPC) | partial: scripted, sense-only and still controllers built; the AI-model pawn is a stub | none | | `sim/controllers.py` | `test_still_controller.py`, `test_simulation.py`, `test_senses.py` | DESIGN §8; ROADMAP M8 |
| A manager net choosing among subnets | **no** | | | | | Shelf O3c-m (open); 5zorro 2026-11-29: only after several warm subnets exist, each frozen from its hall |
| "Hole here" sense (1.0 while my cell holds an open compost hole; last in the sense vector) | yes | off | `hole_sense` (needs `compost_holes`) | `sim/compost.py` (`inputs`, `sense`), both engines | `test_hole_sense.py` | plan-occupations "The potty gym" (5zorro 2026-12-09; relay item PG) |
| A wall sense | **no** | | | | | openitems "A wall sense" (relay item WS) |
| Sight | **no** | | | | | Shelf SC1-a; walls block it (plan-sidescroller rung 1) |

**Planned subnets and their gyms (decided by 5zorro, not built; added 2026-12-09).** Each subnet is
its own net, trained in its own gym or world from its own hall, then frozen for the manager net
(openitems "5zorro's subnet designs"). The worker net (above) is the only one built.

| Subnet or gym | Built | Its gym or training | Plan or evidence |
|---|---|---|---|
| Hunter net | **no** (creatures and melee are built: layer 4; its gym is built, below) | random brains, stationary prey everywhere, thinned step by step, then a nursery | plan-hunting HU4; relay item HU4 |
| Potty training for every net | **no** | the potty gym: brains ready to poop race to dig first, then to poop in the hole; needs the "hole here" sense. 5zorro 2026-12-09: every net is potty-trained through it | plan-occupations "The potty gym"; relay item PG |
| Piety (prayer to secret) | **no** | a prayer-to-secret gym, tested on foragers until it works before other nets (5zorro 2026-12-09) | `docs/plan-prayer-gym.md`; relay item PR |
| Flee or band together | **no** (needs hunting levels 2-3) | a test, not a training score: do hunters flee an aggro'd megafauna or predator, and fight together when the harm is low for their group? (5zorro 2026-12-08) | plan-hunting "Levels 2 and 3"; relay item HUG |
| Trading (barter) net | **no** | not designed | openitems "5zorro's subnet designs" (the numbered list, item 4); ROADMAP M4 |
| Resting net | **no** | not designed (rest areas, night hunger, sandboxing at a rest spot) | openitems "5zorro's subnet designs" (the numbered list, item 5) |
| Organizer (imitation) net: changes a subnet's working weights within a life, toward another net's while that net sandboxes a story, preaching or other deep communication; only the "bones" are inherited | **no** | not designed | openitems "Memory and the organizer net" |

## 4. World-rule modules

All are off by default and in both engines unless the row says otherwise.

| System | Built | Settings | Module | Tests | Plan or evidence |
|---|---|---|---|---|---|
| Posts and shifts, the walk to a late worker's post, frazzled, wages (clean, meal, pack) | yes | `n_posts`, `day_length`, `shift_length`, `frazzled_*`, `wage`, `wage_rule`, `meal_breaks`, `workers_per_post`, `forced_share`, `walk_to_shift`, `post_layout` | `sim/work.py` | `test_occupations.py` | plan-occupations O1, O2 |
| Outhouses (walked there just in time; no stink there) | yes | `outhouses`, `outhouse_margin` | `sim/work.py` (`outhouse_cell`, `urgent`) | `test_occupations.py`, `test_potty.py` | plan-occupations O2 |
| Off-shift pain near one's own post; the unemployment dole | yes | `post_pain`, `unemployment_dole`, `dole_margin`, `dole_satiation` | `sim/work.py` | `test_zero_food.py` | plan-occupations "5zorro's zero-food world" |
| The loiter world: ring round the area, posts that move, too-far pain; owners loiter, everyone else is pushed out (LW8: each post's lowest-id holders spared its area pain, anyone else hurt in another post's area) | yes | `sandbox_margin`, `post_moves`, `post_far_pain`, `post_far_distance`, `post_owners`, `post_pain_others` | `sim/work.py` (`in_pain`, `owner_ids`), `sim/sandbox.py` | `test_loiter.py` | plan-occupations O5 "O5L", "Owners loiter" |
| Sandbox duties: area, stations, timed tasks, the `sandbox` action | yes | `sandbox`, `sandbox_width`, `sandbox_depth`, `sandbox_task_ticks`, `sandbox_gap`, `sandbox_wage`, `sandbox_effort` | `sim/sandbox.py` | `test_sandbox.py` | plan-occupations O5a-O5b |
| Per-NPC tasks, the filler station, the count-up task | yes | `sandbox_per_npc`, `sandbox_filler*`, `sandbox_countup*` | `sim/sandbox.py` | `test_sandbox.py` | plan-occupations O5 "O5s" |
| The chime (a memory gym rule), its fading cue and scripted buffer | yes | `sandbox_chime`, `sandbox_chime_delay`, `sandbox_chime_cue`, `sandbox_chime_memory` | `sim/sandbox.py` | `test_sandbox.py`, `test_g1_gym.py` | plan-memory-reaction MR3 |
| Compost holes (the `dig` action) | yes | `compost_holes`, `compost_city_radius`, `compost_hole_ticks` | `sim/compost.py` | `test_compost.py` | plan-occupations "Compost holes" |
| Potty pain (pooping outside a hole or outhouse hurts) | yes | `potty_pain`, `potty_pain_ticks` | both engines | `test_potty.py` | plan-occupations "Potty rounds" (relay item D) |
| Creatures (scripted prey bodies, mass from the soil, topped up) | yes | `creature_counts`, `creature_move_every`, `creature_flees`, `creature_body`, `creature_health` | `sim/creatures.py` | `test_creatures.py` | plan-hunting HU1 |
| Hunting: the `strike` action, kills into the pack, creature scent and relative-level senses | yes | `hunting`, `strike_damage`, `attack_effort`, `creature_scent_emission` | `sim/creatures.py` | `test_creatures.py` | plan-hunting HU2 |
| Ranged attacks, fighting megafauna, chasing predators (hunting levels 2-3) | **no** | | | | plan-hunting HU3, HU5; "Levels 2 and 3" |
| Deity: shrines, prayer, piety, secrets (food caches from the soil that go stale) | yes | **on** (2 shrines, a secret every 50 ticks) | `n_shrines`, `secret_*`, `max_secrets`, `worship_piety_gain`, `piety_threshold`, `prayer_*` | `sim/deity.py` | `test_causes.py`, `test_engines.py` | DESIGN §7; ROADMAP M5 |
| Smiting | yes | **off** (5zorro, 2026-11-02: until NPCs survive hunger) | `smiting`, `smite_*` | `sim/deity.py` | `test_causes.py` | ROADMAP M5 |
| Trade, gossip, barks, signals | **no** | | | | ROADMAP M4, M5, M7; barks need the two ledgers below first (5zorro 2026-12-09: barks "have no content to pull from" without them) |
| World ledger: what happened at a place, kept in permanence layers (for example stone, clay, sand); a later hard layer preserves the softer ones under it, a kind of archaeology. Records such as "x people died here", "plenty of food here"; an absence tells that storms wipe records there | **no** | | | | openitems "The two ledgers" (5zorro 2026-12-09) |
| Body ledger: an NPC's scars, for example radial damage to x by creature y, radial damage to all from eating poison | **no** | | | | openitems "The two ledgers"; Shelf O3c-m |

## 5. Selection

| System | Built | Default | Settings | Module | Tests | Plan or evidence |
|---|---|---|---|---|---|---|
| Hall of fame and top-ups below the population floor | yes | on, 20 entries | `hall_of_fame_size`, `min_population`, `max_population` | both engines (`_record_hall_of_fame`, `_top_up`) | `test_hall_of_fame.py` | plan-m1 |
| Track record merit, child credit, birth weight, frozen hall | yes | track record on; the rest off | `hall_of_fame_track_record`, `hall_of_fame_prior_lives`, `hall_of_fame_min_copies`, `hall_of_fame_child_credit`, `hall_of_fame_birth_weight`, `hall_of_fame_frozen` | both engines | `test_hall_of_fame.py` | plan-m2 R5, R10 |
| Trials (a life is re-run as clones before it enters) | yes | off | `hall_of_fame_trials`, `hall_of_fame_trial_*` | `sim/trials.py` | `test_trials.py` | plan-m2 R13 |
| Mutation: per birth, lineage-adaptive; crossover top-ups | yes | 30 per birth, lineage on; crossover off | `mutations_per_birth`, `mutation_lineage*`, `mutation_scale`, `mutation_rate`, `topup_crossover` | `sim/brain.py`, both engines | `test_mutation.py` | research-tuning §1; plan-m2 R4 |

## 6. Engines and determinism

| System | Built | Default | Settings | Module | Tests |
|---|---|---|---|---|---|
| Array engine (struct of arrays; many worlds at once, `Batch`) | yes | the engine every run uses | | `sim/simulation.py`, `sim/population.py` | `test_simulation.py`, `test_tick_rules.py` |
| Reference engine (one NPC at a time; the spec and test oracle) | yes | tests only | | `sim/reference.py` | `test_engines.py` |
| Keyed randomness: every draw a function of (seed, tick, id, purpose) | yes | always | | `sim/keyed.py` | `test_keyed.py`, `test_tick_rules.py` |
| Fingerprints: hashes of short 2D-4D runs that a speed change must keep | yes (a tool, not a rule) | | | `scripts/fingerprint.py` | none: run by hand before and after a change |
| float32 arrays and the rounding plug | yes, array engine only | float64, plug off | `precision`, `mass_plug_every`, `mass_plug_max` | `sim/simulation.py` | `test_precision.py` |
| Snapshots (`world.npz` + `state.json`), resume, size limits | yes | | `SIZE_LIMITS`, `MAX_CELLS` in `sim/config.py` | `sim/snapshot.py` | `test_resume.py`, `test_snapshot_checks.py` |
| No outside I/O in `sim/` | yes | always | | | `test_safety.py` |
| A GPU backend (stage G4) | **no**, parked by 5zorro 2026-11-06 | | | | ROADMAP M11 |

### The tick rules

Both engines follow these, and the C++ port is to state them in its comments. They were
adopted with one re-baseline of every result (5zorro, 2026-11-05, decision D1 of the GPU
plan; the re-check gave M2's verdicts within seed noise).

1. **Sense and decide together.** Every NPC senses the world as it was at the start of the
   tick and picks one action (its brain, or its controller in `sim.overrides`).
2. **Resolve in fixed phases**, in this order: moves (with secret claims and the approach
   measure); eats and pick-ups; give, mate, share; poop, pray, worship and the rest;
   metabolism; deaths, collapses and births.
3. **Conflicts go by priority.** Each NPC gets a fresh keyed priority each tick; where NPCs
   compete (several eaters on a cell, two NPCs picking the same partner) the higher goes
   first. Eaters on one cell resolve in rounds (every cell's first eater, then its
   second...), so arrays reproduce the one-at-a-time result exactly.
4. **Keyed randomness.** Every draw after the world is built is a hash of (seed, tick, NPC
   id, purpose), in integer arithmetic that gives the same bits on any backend. World
   creation uses `default_rng(seed)`.

With the reaction queue on, step 2 resolves the action decided Q ticks earlier instead of
this tick's; nothing else changes.

Other settled choices (5zorro, 2026-11-05): the reference engine stays as the test oracle
and readable spec (each rule change is made twice; `tests/test_engines.py` catches a
disagreement); snapshots from before these rules can seed brains but can't be resumed;
`sim/` takes no GPU library (any would live in `scripts/`). Precision: `Config()` defaults
to float64, while `scripts/sweep.py` and `ladder.py` run research at float32 with the
rounding plug every 100 ticks (`RESEARCH_DEFAULTS`), which kept every M2 verdict.

## 7. Training tools

All live in `scripts/`; each script's docstring holds its command line and the plan it serves.

| Tool | Built | What it does | Script | Tests | Plan or evidence |
|---|---|---|---|---|---|
| Headless runner and nursery | yes | Train under harsh rules, save, start gentle worlds from the best brains (`--brains-from`) | `run_headless.py`, `sim/nursery.py` | `test_nursery.py` | plan-m1 slice 4b |
| Sweep | yes | Several seeds and config variants side by side, every core | `sweep.py` | `test_sweep.py` | AGENT_CONVENTIONS "Commands" |
| Ladders | yes | Step one setting and find where things change: dimensions, hunger, density, potty pain, hunting hunger (`hu2_ladder.py --dims --pools`: any dimension, any pools or `random` brains, a row per pool) | `ladder.py`, `hunger_ladder.py`, `density_ladder.py`, `potty_ladder.py`, `hu2_ladder.py` | `test_ladder.py`, `test_research_scripts.py` | plan-m2, plan-m3, plan-occupations, plan-hunting |
| Arena and race | yes | Rank a hall's brains on shared scenarios (luck removed) | `arena.py`, `o2_race.py` | `test_arena.py` | plan-m2 R14; plan-occupations O2 |
| Race loop | yes | Rounds of nurseries (discovery) then races (keeping); options for hunger schedules, mutation, the adaptive door | `o2_race_loop.py` | `test_research_scripts.py` | plan-occupations "O2: race-based selection loop"; plan-sidescroller "WL step 1" |
| Anneal and long nurseries | yes | Hunger that rises with the population; learning curves over long runs | `anneal.py`, `long_nursery.py` | `test_anneal.py` | plan-m2 R7 |
| Memory gym | yes | Does a brain use memory when a sense requires it (the chime)? With `sandbox_per_npc`, each worker's own chime is an event | `g1_gym.py` | `test_g1_gym.py` | plan-memory-reaction MR3 |
| Task-world test | yes | A hand-built script against untrained brains on the three task kinds; the world's rules (and the TL world's loiter rules) live in `tl_world.py` | `o5s_test.py`, `tl_world.py`, `o5b_calibrate.py` | `test_o5b_calibrate.py` | plan-occupations "O5s3" |
| Task gym (select on doing one's own sandbox tasks, a stage per task kind) | yes | Mutates only the sandbox weights (the `sandbox` output, the task senses; `--parts moves` adds the move outputs) of a hall's brains; stages go from 20-tick countdowns to the full TL world; scored on sandbox pay minus the presses' effort. `--stages chime`: G3's chime and buffer in the TL world, the cue faded 1 / 0.5 / 0.25 / 0 (a pool without the chime gets its columns where the layout puts them: `o2_race.insert_sandbox_groups`); `--deaf POOL`: tasks done as saved minus with the chime and buffer zeroed, cue 0, held out; `--stages direction`: scored on the far station's tasks only, counted per station by `StationTally` (chime worlds) | `task_gym.py` | `test_task_gym.py` | plan-occupations "O5s step 4" (TL3; the AI-LLM's design, vetoable); plan-memory-reaction MR3 (the chime stages, the same) |
| Hunter gym (random brains, stationary prey, thinned step by step) | yes | Grows a hunter net from random brains (every weight but the hidden biases mutates); kind A prey thinned by the count within a strike's reach (in 2D one stationary creature a cell to one per 64 cells moving); scored on net food (eaten, all from kills with wild food off, minus the food every strike's effort burns); a step passes when its hunters net their upkeep. `hu4_probe.py` runs scripted hunters (an oracle, a sense-only hunter, a blind striker) in a step's world on the same score; `hu4_nursery.py` carries a group on in the play world with hunting (wild food off, births and hall-of-fame top-ups), seeds saved as snapshots; `hu4_mate_probe.py` counts each link of mating (ready, chose and took mate, a ready partner in reach) per pool | `hu4_gym.py`, `hu4_probe.py`, `hu4_nursery.py`, `hu4_mate_probe.py` | `test_hu4_gym.py` | plan-hunting HU4 (5zorro's steps; the AI-LLM's design, vetoable) |
| Potty gym (select on digging before pooping, then on burying) and its race check | yes | Mutates only the potty weights of a hall's brains; the kept group goes back to the race world against the hall | `pg_gym.py`, `pg_race_check.py` | `test_pg_gym.py` | plan-occupations "The potty gym" (5zorro's stages; the AI-LLM's details, vetoable) |
| Prayer gym (select on praying for a secret and walking to it) | yes | Mutates only the prayer weights (the `pray` and `worship` rows, the piety, smite, secret and shrine columns; `--parts moves` adds the move rows) of a hall's brains in clonal worlds with secrets near everyone; step 1 holds piety full, step 2 starts it at 0; scored on guided claims (a secret claimed by an NPC that knew it) or approach (a knower's moves toward its secret minus away) or excess (moves closer minus each move's chance of that if random, n / 2d) or near (the excess within 1-3 steps of the secret), with answered and ignored prayers, moves, lean and the eaten share beside it; `--calibrate` gives the floor (the hall) and the best case (`PrayerScript` on top); `--world forager` uses the M2 forager world and halls; `--reveal` (follow first) tells every founder that knows no secret the nearest one; `--fresh-seeds` draws new training seeds each generation; `--calibrate --blind-pray p` gives a best case that prays by chance instead of reading the cooldown, `--follow-axes k` one that follows along the first k axes only, `--follow-near r` one that only takes the last r steps; `--blocks` makes each child mutate one block (one axis's secret column, with its move rows under `--parts moves`, or the prayer rows); also counted: lean and its random null by steps to the secret, secrets a non-knower took while another founder knew them, and shared knowledge; the best case eats only its own claim (`PrayerScript._eat_claim`); `--hungry-nutrient` and `--bank` gate it on hunger, `--scripted k` gives the script to k founders only and tracks their own collapses (in the floor too); the right share (guided claims rich in the claimer's lowest nutrient) and, for calibrations, the floor-vs-best comparison by entry (entries better, median ratio, sign test). Step 3b's nursery (`pr_nursery.py`): pools seeded into the forager world with shrines at the world's secret rate, collapses by cause, prayers, worships and claims per 1,000-tick window | `pr_gym.py`, `pr_nursery.py` | `test_pr_gym.py`, `test_pr_nursery.py` | `docs/plan-prayer-gym.md` (the AI-LLM's design, vetoable) |
| Wall-sense nurseries and their measure | yes | Forager nurseries in the rooms world with `wall_sight` on and off (chained rounds, breeding on); halls measured in fresh clonal worlds (founders' collapses, causes, blocked per move made, the price check), compared by hall, and the paired ablation (a hall's ray weights zeroed, same worlds) | `ws2_nursery.py`, `ws2_walls.py` | `test_ws2.py` | plan-wall-sense WS2 (the AI-LLM's design, vetoable) |
| Probes and one-off measurements | yes | `probe_*.py`, `t1_walls.py`, `z_calibrate.py`, `o3c_two_halls.py`, `d4_dig_knockout.py` and others | `scripts/` | `test_research_scripts.py` (some) | the plan section each docstring names |

## 8. Viewer

| System | Built | Where | Tests |
|---|---|---|---|
| 2D view, 4D as a projection or a slice; worlds from a saved hall (`--world`, `--pool`) | yes | `scripts/view.py` (pygame) | `test_view.py` |
| Hover a tile: what is stored there and every sense an NPC there would feel | yes | `scripts/view.py`, from `Simulation.sense_at` | `test_view.py` |
| Pan, recenter, time controls, legend, nets in charge, per-worker tasks | yes | `scripts/view.py` (its docstring lists the controls) | `test_view.py` |
| Problem cases: each failed or surprising result opened as measured | yes | `view-2d.bat` (Windows) | `test_view.py` (case 13 against `o5s_test.py`) |

## 9. Native core

| System | Built | Where | Tests |
|---|---|---|---|
| C++ brain loader and forward pass behind a plain C interface | yes (ROADMAP M11 step 1) | `core/` (`include/tf_core.h`, `src/`) | `core/run_tests.sh` (WSL, AddressSanitizer and UBSan), `core/fuzz/`, `tests/test_core_vectors.py`; parity in `core/README.md` |
| World fields and the NPC loop in a game mod; the host interface | **no** (the interface is a draft) | `docs/host-interface.md` | |
