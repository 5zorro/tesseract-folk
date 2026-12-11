# Plan: hunting, level 1 (the apex predator)

Written by the AI-LLM for 5zorro, 2026-12-08; where each slice stands is the Status table
at the end (its one home). The four choices were decided by 5zorro on 2026-12-08 ("take the picks":
cards HU-a to HU-d, "Choices" below).

## Goal (5zorro, 2026-12-08, in chat)

Hunting is learned in three levels, one new variable at a time:

1. **Apex predator.** The net learns melee or ranged attacks on two kinds of forager creature
   that are always topped up. Nothing hunts or hurts the hunter.
2. **Predator.** Weaker foragers plus megafauna foragers that attack or defend themselves.
   "Threat assessment may be emergent."
3. **Predator among predators.** Level 2 plus megafauna predators that are easy to avoid by
   hiding or running.

This plan covers level 1 in full. Levels 2 and 3 are sketched at the end and get their own
slices once level 1 is recorded. The levels feed the hunter-gatherer gym for the manager net
(`openitems.md`, 2026-12-08) and the hunting season in `docs/DESIGN.md` ("hunting with neither").

Why level 1 first: it teaches the attack itself with nothing at stake but hunger, so a failure
there points at the attack rules or the senses, not at fear or risk.

## Terms

- **creature**: a body in the world that is not an NPC (no brain in level 1:
  card HU-a). It has a kind, a cell, a body mass and health.
- **kind**: a creature type. Level 1 has two, **A** and **B** (card HU-c: what tells them apart).
- **hunter**: an NPC in a hunting world. In level 1 every NPC is a hunter.
- **melee**: the `strike` action: hit a creature in reach (the NPC's cell or one next to it).
- **ranged**: the `throw` actions, one per direction along each axis (2 per axis: 4 in 2D, 8 in
  4D): hit the first creature along that line within `throw_range` cells (card HU-b).
- **kill**: a creature's health reaches 0. Its body goes to the hunter who struck last.
- **topped up**: when a kind has fewer than its target count, a new creature of that kind appears
  on a random open cell, its body taken from the soil.

## Rules every slice keeps (AGENT_CONVENTIONS)

- A world rule goes into both engines (`sim/simulation.py`, `sim/reference.py`), is **off by
  default** (no creatures unless `creature_counts` is set), and gets a case in
  `tests/test_engines.py`. Off by default keeps `scripts/fingerprint.py`'s hashes unchanged.
- **Mass (rule 1):** a creature's body is mass. It comes from the soil (`take_from_soil`) and
  leaves only into an NPC's pack or the poop field, as exact transfers. `Simulation.total_mass`
  counts creature bodies.
- N-dimensional (rule 2), tested at dims=4; keyed draws (rule 7, new purposes `CREATURE_SPAWN` and `CREATURE_MOVE`);
  tunables in `sim/config.py`; the creatures are saved in snapshots (`sim/snapshot.py`), and
  resuming stays bit-identical.
- **No reward for hunting (rule 6).** A kill pays only the food in the body. Attacks cost
  hunger (`attack_effort`, as `sandbox_effort` does for presses), so attacking at nothing hurts.

## The rules (the AI-LLM's proposal; vetoable)

- **Creatures** (a new module `sim/creatures.py`, shared by both engines like `sim/sandbox.py`):
  per world, a list in id order of kind, cell, body and health. `creature_counts` sets each
  kind's target count (one entry per kind joined by "+", as "6+6": commas already separate
  `--set` overrides); the top-up runs once a tick, after all actions and the creatures' moves. If the soil can't pay for a body, the
  creature waits.
- **Creature moves** (a script: they are the environment, not learners; card HU-a): after the
  NPCs' actions, each creature steps to a random open neighbour on its kind's schedule
  (`creature_move_every`: on ticks where tick + its id is a multiple, so a kind doesn't move in
  lockstep), and a kind with `creature_flees` steps instead to the open neighbour with the fewest
  NPC cells on or next to it.
  Walls block them as they block NPCs. Creatures don't eat, poop or age in level 1 (their body
  is fixed), so their only exit is a kill.
- **When attacks land:** NPCs decide on the state at the start of the tick, and creatures move
  only after every action has resolved, so the creature a hunter sensed is where its attack
  lands. Attacks resolve after moves (an NPC can step and strike in one tick only through the
  reaction queue, as for every other action).
- **Strike:** hits one creature in reach (the lowest health, then the lowest id, so it doesn't
  depend on `sim.npcs`' order) for `strike_damage`. Nothing in reach: refused (counted) and still
  costs effort.
- **Throw (ranged):** hits the first creature along the chosen axis direction within
  `throw_range` cells for `throw_damage`; a wall stops the throw. It costs more effort than a
  strike (`throw_effort`). The world wraps, so a throw wraps too, within its range.
- **Several hunters on one creature in a tick:** damage lands in the tick's priority order; the
  hunter whose hit kills gets the body. (Who shares a group kill is a level 2 question.)
- **The kill:** the body goes into the killer's pack, split evenly across the food types ("every
  kill gives all 3 nutrients", 5zorro 2026-11-29), up to its carry room. What doesn't fit
  becomes poop on the creature's cell, as a dead NPC's body does today (`Reference._die`).
  Hunters eat it from the pack: every eat action takes from the pack when the ground is bare
  (gotchas, "Every eat action but eat_pack eats the pack"), and `eat_pack_action` adds one that
  eats from it anywhere. The hunting worlds turn it on; it isn't required.
- **Wild food:** off for hunters in level 1 (card HU-c), so prey is the only food: DESIGN.md's
  season "hunting with neither". Set by the world, not by a hunting rule: `food_growth_rate=0`
  and `initial_food_fraction=0`, as the zero-food world.

## Senses (new inputs; rule 6: senses, not rewards)

- **Creature scent, one field for all kinds** (card HU-d): emitted by each creature's body,
  spread and decayed like food scent, blocked by walls (plan-sidescroller rung 1). The NPC reads
  its strength and its gradient per axis (1 + dims inputs), whatever the number of kinds.
- **Relative level** (card HU-d, 5zorro's idea: "a level 1 slime is low threat compared to a
  level 80 wildebeast"): one input, the level of the creatures smelt here minus the NPC's own.
  - A creature's **level** is computed from its stats, never set by hand, so it means the same
    in every world and can be computed from a game's creature stats: in level 1,
    log2((health x body) / `npc_start_mass`) (health runs 0-1, full health being 1, so a default
    creature and a newborn NPC are level 0); level 2 adds the damage it deals. The NPC's own level
    is the same formula on its own health and body. Built in HU2 as `sim/creatures.py` `level`, its
    reasons in that module's docstring ("Level").
  - How "the creatures smelt here" is read without a radius: a second field, the scent weighted
    by each emitter's level, spread and blocked exactly like the scent. Weighted / plain at the
    NPC's cell is the mean level of what it smells (0 where the scent is below a floor).
  - Why not one scent per kind: the inputs would grow with every kind and a new kind would be
    unknown, while one level scale carries to kinds the net has never met. What a level means
    for the NPC is still learned (rule 6 bans rewards, not senses).
- **Throw line:** per axis direction, 1 - distance / `throw_range` to the nearest creature in
  that line (0 if none or a wall is first): 2 x dims inputs. It tells the net where a throw
  would land.
- Warm-started brains gain the new inputs with zero weights (`Brain.insert_inputs`) and the new
  outputs at `new_output_bias` (`Brain.add_output`), as `eat_pack` did.

## Slices

Each slice says what it changes, how it is checked, and what justifies it. Every measurement
gets a prediction in `predictions.md` before its run.

### HU1: creatures exist

- **Changes:** `sim/creatures.py`; the config fields (`creature_counts`, `creature_move_every`,
  `creature_flees`, `creature_body`, `creature_health`); top-up from soil; scripted moves;
  `total_mass` counts them; snapshot save and load (checked as untrusted input); stats (counters
  `creature_spawns`, `creature_spawns_waiting`, `creature_moves`, `creature_flights`, and the
  creatures alive per kind in each sample row). Viewer (`scripts/view.py`): a diamond per
  creature in its kind's colour, a legend row per kind naming its script, and the hover lines
  list each creature on the cell with its body and health (the panel describes the clicked NPC,
  so a creature's state lives in the hover lines).
- **Check:** tests: mass is exact over 5,000 ticks with creatures at dims 2 and 4; the engines
  match; fingerprints unchanged; snapshot resume is bit-identical; moves respect walls.
- **Why:** everything after it needs bodies to hunt.
- **Done (2026-12-08, attended).** `tests/test_creatures.py` (top-up per kind with the body taken
  from the soil, measured against a twin world without creatures; mass exact over 5,000 ticks in
  2D and 2,000 in 4D with the plug off; a short soil makes spawns wait; moves stay on open cells,
  one step, on the kind's schedule; a fleeing kind steps away and a non-fleeing one steps
  anywhere; snapshot resume; bad saved creatures refused; bad settings refused);
  `tests/test_engines.py` cases "creatures (HU1)" and "creatures, 4d, rooms, all flee"; a viewer
  test. Full suite 932 passed, 1 skipped. Fingerprints: all six unchanged (2D/3D/4D, float64 and
  float32). Cost (measured, one run each, `seed=7`, `hidden_units=8`): 2D size 32 1.51 ms a tick
  without creatures, 1.91 with 6+6, 3.28 with 30+30; 4D size 10 3.03, 3.54, 4.72. About 0.03 ms
  a creature a tick, from the per-creature keyed draws and the set of NPC cells; fine at level 1's
  counts, worth vectorising if a world needs hundreds.

### HU2: melee

- **Changes:** the `strike` action (after `sandbox` in the action list, so older outputs keep
  their index), `strike_damage`, `attack_effort`, the kill rule, the creature scent and relative-level senses,
  stats (strikes, refused strikes, kills per kind).
- **Check:** tests (a scripted hunter kills a creature and its pack gains exactly the body; a
  strike at nothing costs effort; two hunters on one creature: the priority order decides);
  then a **hunger ladder** (DESIGN.md: "each new stimulus gets a hunger ladder first as a smell
  test") with a forager pool warm-started into a melee-only world.
- **Why:** melee is the simpler attack: no aim beyond standing next to the prey.
- **Code done (2026-12-08, attended); the hunger ladder is not run yet.** `Config.hunting` (the
  `strike` output, last; the creature senses, last), `strike_damage` 0.5, `attack_effort` 1.0,
  `creature_scent_emission` 0.1 (the AI-LLM's starting values, `sim/config.py`); the rules in
  `sim/creatures.py` "Hunting". The scent is two fields per world kept by the creatures module
  (plain and level-weighted), spread and faded with food scent's settings. Older pool brains gain
  the strike row and the creature inputs with zero weights (`sim/nursery.py`). Tests
  (`tests/test_creatures.py`): two strikes kill and the pack gains exactly the body, split evenly
  across the food types; what doesn't fit becomes poop; a strike at nothing is refused and still
  costs; the weakest creature in reach is struck first; two hunters on one creature: the killing
  blow takes the body; the scent points at the creature and the relative level reads its level
  minus the NPC's; snapshot resume; engine cases "hunting (HU2)" and "hunting, 4d, rooms, queue,
  memory". Fingerprints unchanged. Smoke run (one world, random brains: `Config(size=10,
  initial_npcs=20, seed=3, creature_counts="4+3", hunting=True, mass_plug_every=0)`, 400 ticks):
  189 strikes, 92 kills, 760 refused, both engines alike. The senses are built one NPC at a time
  in the array engine (through the reference's helper, so the two match exactly). Cost (measured
  by the 2026-12-08 review, 60 NPCs, creatures 6+6): 2D size 32 1.89 -> 2.85 ms a tick, 4D size
  10 2.90 -> 4.39 ms (+51% each); the sense loop is about 21 us an NPC. Vectorising it is in
  `openitems.md`.
- **The hunger ladder (relay item HU2L, leg-20261208-220433): flat; untrained brains don't hunt.**
  `scripts/hu2_ladder.py`: the two 2D M2 forager pools warm-started (the strike row at bias -2, the
  creature inputs at zero weight), wild food off, no posts, 3 seeds a pool x 5,000 ticks, late half
  (`runs/relay-HU2L/ladder.json`, local; 1.5 min at --jobs 14). Per 1,000 NPC-ticks except the
  shares:

  | hunger | creatures | starving share | fed to mate | collapses | strikes landed | refused | kills |
  |---|---|---|---|---|---|---|---|
  | x1 | 6+6 | 0.024 | 0.0004 | 15.7 | 0.064 | 0.96 | 0.018 |
  | x1 | 12+12 | 0.020 | 0.0000 | 15.5 | 0.064 | 0.92 | 0.016 |
  | x1.25 | 6+6 / 12+12 | 0.062 / 0.061 | 0.0001 / 0.0004 | 16.6 / 16.4 | 0.049 / 0.113 | 0.96 / 0.89 | 0.024 / 0.042 |
  | x1.5 | 6+6 / 12+12 | 0.106 / 0.109 | 0.0001 / 0.0002 | 17.0 / 17.1 | 0.047 / 0.080 | 0.95 / 0.91 | 0.011 / 0.024 |
  | x2 | 6+6 / 12+12 | 0.167 / 0.170 | 0.0004 / 0.0001 | 18.5 / 18.5 | 0.067 / 0.078 | 0.93 / 0.91 | 0.031 / 0.029 |
  | x1, wild food on (anchor) | 6+6 | 0.018 | 0.807 | 0.26 | 0.019 | 0.96 | 0.007 |

  Every hunting arm starves (fed to mate under 0.001; the population sits at its floor of 30, held by
  top-ups), at every hunger and with twice the creatures: about one strike in 15,000 NPC-ticks
  lands, nearly all strikes are swung at nothing, and a kill comes once in ~40,000 NPC-ticks. The
  ladder has no step where selection starts to grip: there is nothing to select between. The
  starving share stays low, likely because NPCs collapse (no food mass comes in) before their
  nutrients run down (model: collapse causes weren't counted); fed to mate is the measure that reads it. Both predictions HIT (the private predictions
  log, "item HU2L"). What next was card HU2L-a; 5zorro chose none of its options (2026-12-09): the
  hunter is its own net, grown from random brains in a gym (HU4 below).

### HU3: ranged

- **Changes:** the `throw` actions (card HU-b), `throw_damage`, `throw_range`, `throw_effort`,
  the throw-line senses, stats (throws, hits, kills by throw per kind).
- **Check:** tests (a throw stops at a wall, wraps within range, hits the first creature in
  line; both engines); the hunger ladder again with both attacks on.
- **Why:** the second way to attack; card HU-c's kinds are chosen so ranged pays on one of them.

### HU4: a hunter hall

- **5zorro's design (2026-12-09, card HU2L-a; replaces "from the forager pool HU2 used"):** "a
  hunting subnet is different from a forager subnet", so the hunter is not grown out of the
  foragers (HU2L: forager brains warm-started into hunting never strike). It is its own net, like
  the worker net (plan-occupations slice O3), trained from random brains (a seed, never trained) in
  steps that start easy and get harder:
  1. **Gym, stationary prey everywhere:** a creature on (nearly) every tile, none moving. Each
     brain gets a set number of ticks to strike and eat (`strike` puts the kill in the pack,
     `eat_pack` eats it). Keep the brains that both strike and eat.
  2. **Gym, thinner prey that moves a little:** from the kept brains, fewer creatures, moving
     slowly; the gym again until the hunters can strike and eat. Repeat, thinning each time.
  3. **Nursery:** thin the creatures a bit more and move from the gym to a nursery, where
     surviving hunger (and having children) does the selecting; then the hall of fame as usual.
  - **Pass mark between steps (the AI-LLM's proposal, to set before the run):** the kept group's
    middle brain eats at least one kill per N ticks in the gym; N is written with the prediction.
  - **Rule 6:** a skill gym (AGENT_CONVENTIONS rule 6): the gym keeps brains that ate. Fleeing and
    banding stay unscored (the flee-or-band gym below).
  - **What the code needs first (read 2026-12-09):** creatures spawn on random cells and can stack
    (`creatures._top_up`), so "every tile" means about one creature a cell on average; a strike
    reaches the hunter's cell and its neighbours, so at that density a hunter has nothing in reach
    about e^-5 = 0.7% of the time in 2D. "Stationary" needs `creature_move_every` 0 to mean never
    (today it must be >= 1) or a very large value. Each cell starts with `initial_soil_per_cell`
    1.0 and each body takes `creature_body` 1.0 from the soil, so a full map empties the soil:
    smaller bodies or more soil in the gym. Random brains have the strike and eat_pack outputs at
    random weights, so HU2L's bias -2 doesn't arise.
  - **Open (5zorro's call, later):** when the hunter net acts instead of the forager net, once
    both exist in one NPC (O3's worker net switches by the shift clock; a hunter might switch on
    creature scent or on hunger).
- **Changes:** a gym script, then the halls' usual nursery and hall of fame, wild food off. No
  `sim/` change is needed: stationary prey is a `creature_move_every` larger than the gym's ticks,
  and the soil is a setting (`creature_body` smaller, or `initial_soil_per_cell` larger).
  Allowing 0 to mean "never moves" would be the only code change (both engines, tests), and is
  optional. Cost (measured by the 2026-12-09 review, 2D size 32, 60 NPCs, 200 ticks): 12
  creatures 2.88 ms a tick, 1,024 stationary 3.60 ms, 1,024 moving every tick 45 ms (about 40 us
  a creature move), so time the moving-prey steps before running them. Melee first (HU3's throws
  can join later). 2D first, then 4D (relay rule R6).
- **Check:** against untrained random brains in the same gym and world (the floor: the forager pools
  can't hunt, HU2L): kills eaten per hunter per 1,000 ticks at each step, then in the nursery the
  starving share and fed to mate (DESIGN.md's two measures), and the **relationship**: kills per
  kind against the kind's speed (card HU-c: kind B is fast and flees). Once HU3's throws exist, the
  share of kills by throw per kind; the prediction says how much before the run.
- **Why:** level 1's goal is a net that attacks well; this is where that is measured.
- **Transition points (marked by leg-20261210-150340):** HU4a the gym script built (the AI-LLM's design, vetoable),
  tests passing, information card posted; HU4b the gym's steps run in 2D against the random floor, with the pass
  marks; HU4c the same in 4D (rule R6); HU4d the nursery from the gym's group, measured.
- **HU4a built (2026-12-10, leg-20261210-150340):** `scripts/hu4_gym.py`, the AI-LLM's design, vetoable (card HU4-i);
  its docstring is the one home of the steps, the score and the pass mark.
- **HU4b, 2D (2026-12-10):** random brains eat 5.75 per 1,000 NPC-ticks (upkeep 10.9); steps 1-3 pass after 2, 2 and 3
  generations; step 4 (one creature per 64 cells, moving every 3 ticks) climbs 4.7 -> 6.8 in 10 generations, still
  rising, with strike spam growing (refused 248 -> 445 per 1,000). Pool `snapshots/hu4-gym-2d`.
- **HU4c, 4D (2026-12-10):** every step passes at its first generation (upkeep 3.9, a third of 2D's; no collapses).
  The reading then, a strike reaching 81 cells in 4D against 9 in 2D, was wrong (corrected by HU4d: it reaches 9 and
  5, the cell and its face neighbours, so per cell 4D kept 1.8x more prey in reach, at a third of the hunger). With
  step 4 cut to 17 creatures (`--set creature_counts=17+0`, ~5x thinner in reach than 2D's) the 4D group starts at
  0.32 of its upkeep and climbs to 0.51 in 10 generations (2D's step 4: 0.43 -> 0.62). Pools `snapshots/hu4-gym-4d`,
  `hu4-gym-4d-reach`. Next (HU4d): thin by prey in reach in every dimension (a change to `STAGES`), carry step 4 on
  until it passes or stalls, then the nursery. Numbers: `predictions.md` "item HU4" (private).
- **HU4d, the gym changed (2026-12-10, the AI-LLM's design, vetoable, card HU4-i):** the steps are set by prey within a
  strike's reach, 1 + 2 x dims cells (2D unchanged; 4D's step 4 is 87 creatures; the first version counted 3^dims
  cells and gave 17), and the score is net food, eaten minus the food every strike's effort burns (refused strikes cost
  hunger too, and step 4 had bred them 27x the landed ones). The docstring of `scripts/hu4_gym.py` is the one home.
- **HU4d, step 4 carried on (2026-12-10):** from `hu4-gym-2d` (2D) and `hu4-gym-4d-reach` (4D, 17 creatures), net
  score, 30 generations at most: both stalled (patience 4). 2D 0.24 -> 0.36 of the upkeep by generation 16, 4D
  0.01 -> 0.09; refused strikes fell only 0.87x / 0.74x, because a blind strike pays for itself at the world's price
  (refused strikes rank with food eaten at +0.7..+0.9; break-even hit rate 2.5% in 2D, ~1% in 4D; measured 5.3%,
  1.2%). Pools `snapshots/hu4-gym-2d-d`, `hu4-gym-4d-d`.
- **HU4d, the probe (2026-12-10, `scripts/hu4_probe.py`, the AI-LLM's design):** scripted hunters (an oracle that
  knows where every creature is, a sense-only hunter, a blind striker) in step 4's world on the gym's score. In 2D the
  3-tick action queue keeps even the oracle under the upkeep, so 2D's step 4 can't pass; 2D's brains beat the sense
  script. 4D at 17 creatures was as hard (its brains under the sense script: the search is the limit there); at the
  corrected 87 creatures even blind striking passes, as 4D's hunger is a third of 2D's. Numbers: RELATIONSHIPS, the
  hunter-gym row. Open: 4D's steps need thinning by hunger as well as reach to be as hard as 2D's.
  Next: the nursery (step 3 above). Numbers: `predictions.md` "item HU4 step HU4d" (private).
- **HU4d, the prey ladder (2026-12-10, `scripts/hu2_ladder.py --dims --pools`):** the play world (hunting, wild food
  off, population held at 30 by top-ups), the gym's 2D group against random brains, fed to mate: 16 creatures 0.27 vs
  0.014, 64 0.86 vs 0.39, 256 1.00 vs 0.72; 4D (by the corrected reach) 87 creatures 0.69 vs 0.19, 347 0.97 vs 0.66:
  the gym's hunters are far better fed than random brains at every count, in both dimensions.
  They barely breed (0-2 births in 3,000 ticks: the gym had births off) and die of stink where prey is dense (the gym
  never kept poop handling).
- **HU4d, the nursery (the AI-LLM's numbers, vetoable, card HU4-i; `scripts/hu4_nursery.py`):** the ladder's world
  with 3/4 of step 4's creatures (2D 12, 4D 65), from the gym's groups, 3 seeds x 20,000 ticks; selection runs
  through the hall of fame's top-ups (lives with fewer collapses), as these hunters don't breed.
- **HU4d, the nursery's result (2026-12-10): flat in both dimensions.** Once the population sits at its floor of 30
  (from the second quarter), collapses per 1,000 NPC-ticks stay put: 2D 7.42 -> 7.25 (all starvation), 4D 0.61 ->
  0.61; births ~0; kills flat (2D ~6.3, 4D ~5.7). With every life starving alike, the hall of fame's top-ups don't move
  the group in 20,000 ticks. Snapshots `hu4-nursery-{2d,4d}-s100..102`. Next: the nursery at denser prey (2D 32-64
  creatures, where the ladder's fed to mate is 0.6-0.86), to see whether births start and selection grips; whether a
  gym may select the mate action (the gym had births off) is 5zorro's call (rule 6), a card if the denser nursery
  doesn't breed either.
  **Corrected the same day:** "flat" held for 2D at 12 creatures only. Judged in fresh worlds (the halls against the
  start group, held-out seeds: `hu2_ladder.py --pools`), the 4D halls gained (collapses -35%); the nursery's own
  population understates a hall's gain.
- **HU4d, the nursery at denser prey (2026-12-10):** 2D at 32 and 64 creatures (`hu4_nursery.py --creatures`), then a
  second round at 64 from the one seed that began to breed, and 4D at 174 creatures. Selection grips where the start
  group is fed: the halls' gain in fresh worlds rises with the start group's fed to mate, one curve across 2D and 4D
  (numbers: RELATIONSHIPS, the hunter-nursery row). Mating comes back in the line that bred: its second round chooses
  mate 10x as often as the gym group and breeds as much as the forager pools (`scripts/hu4_mate_probe.py`, the AI-LLM's
  probe), so no card on gym-selected mating is needed in 2D; 4D doesn't breed, as 4D foragers don't. Snapshots
  `hu4-nursery-2d-c32-s*`, `-c64-s*`, `-c64r2-s*` (the breeding line: `-c64r2-s101`), `hu4-nursery-4d-c174-s*`.
  Open: why ranking fails at 12 creatures (luck, not measured: the share of between-life variance that is between
  brains, in clonal worlds at 12 vs 64 creatures).
- **HU4, the 3D check (2026-12-10, relay rule R6):** the gym from random brains in 3D (upkeep 9.8, near 2D's) passes
  steps 1-3 in 3, 1 and 1 generations and climbs on step 4 as 2D does; its group is far better fed than random brains
  in the play world (numbers: RELATIONSHIPS, the hunter-gym row). Pool `snapshots/hu4-gym-3d`. HU4 is done; HU5 next.

### HU5: record, then level 2

- Record the hall, the relationships and the misses here, and decide level 2's rules with
  5zorro (sketch below).

## Choices (decided by 5zorro, 2026-12-08: "take the picks")

| Card | Question | Decided |
|---|---|---|
| HU-a | Are level 1's creatures scripted bodies or forager nets? | scripted bodies now; forager nets later, when prey should learn to flee (level 2 or after) |
| HU-b | How does a ranged attack aim? | one throw per axis direction, aimed by the net |
| HU-c | What tells kinds A and B apart, and is wild food off for hunters? | A slow, B fast and flees; wild food off |
| HU-d | Threat sense: one scent per kind, or one scent plus a game-style relative level? | one scent plus relative level |

The full cards (options, facts, assumptions) are in `relay/shelf.md` under Decided.

## Levels 2 and 3 (sketch, not planned)

- **Level 2:** a megafauna kind that fights back (it strikes an NPC next to it; NPC health
  already exists) and has more health and body. Threat assessment needs only the threat sense
  above (card HU-d): a fighting creature's level counts its damage. Open: damage to NPCs and what counts as a collapse from it; who shares a group kill;
  whether "smells of weakness" (a wounded creature gives off more scent) is in.
- **Level 3:** a predator kind that chases NPCs. Running needs it no faster than an NPC; a
  scripted chase can reuse `World.path_steps` (the wall-aware walk). Hiding needs cover that
  blocks its sense, but directions still wrap through walls (card T1-a), so a line-of-sight
  rule comes first.
- **The flee-or-band gym (5zorro, 2026-12-08; for after levels 2 and 3 exist):** once hunters
  are trained, test that they run from an aggro'd megafauna or apex predator, but band together
  and fight when the harm it deals is low enough for their group. It is a test, not a training
  reward (rule 6): selection stays on survival, and the gym only scores a hall.
  - Worlds: one aggro'd creature (it targets an NPC that struck it or came within reach) with
    its damage laddered, crossed with how many hunters stand near it (1 to several).
  - Measures per cell: share of hunters that move away, share that strike, kills, NPC deaths.
    The relationship to look for: striking rises and fleeing falls as group strength grows
    against the creature's harm, with the crossover at the group size where fighting pays.
  - Floor and ceiling: untrained brains (floor) and a hand-built script that flees when alone
    and strikes when the group's summed level beats the creature's (best case).
  - Open: the brains feel the creature's level against their own (card HU-d) and a count of
    neighbours, but not their allies' levels, so "the group's threat assessment" may need a
    new sense (for example an allies' level scent). Adding it is 5zorro's call.
  - Relay item HUG: waiting on 5zorro until levels 2 and 3 are designed (HU5).
- **The manager gym's reference population (open, for when the gym starts):** DESIGN.md
  calibrates each season against the naive M2 pools, but those can't hunt, so the hunting
  season would always look starving. It needs another reference (for example HU4's hall,
  frozen), which is 5zorro's call.

## Status

| Slice | State |
|---|---|
| HU1 | done 2026-12-08 (creatures exist; this plan's HU1 "Done") |
| HU2 | done 2026-12-08 (code; the hunger ladder ran flat, relay item HU2L) |
| HU3 | not started |
| HU4 | done 2026-12-10 (relay item HU4): the gym (HU4a-c), its net score and reach fix, step 4 stalled (the action queue caps any hunter), the prey ladder, the nursery (selection grips where the hunters are fed; one 2D line breeds), the 3D check (results above) |
| HU5 | not started |
