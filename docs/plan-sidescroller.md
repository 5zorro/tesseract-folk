# Plan: a side-scroller world

Written by the AI-LLM for 5zorro (relay item SC1, 2026-12-05). Where each rung stands is the
Status table at the end (its one home).

## Goal (5zorro, 2026-12-05)

A 2D side-scroller world: land walkers and flyers (flap, then gravity) as neural-net foragers
and workers, who must jump or climb to reach foods and jobs at other heights. Doors and stairs
are pointers to another level of the map. One new variable per rung (5zorro: "i don't want to
throw too many variables at once").

Why it matters: today's worlds are flat and open (every cell can be entered, every move
succeeds, the world wraps around). Games aren't (`docs/host-interface.md` section 1). Walls and
partial sight also give short-term memory a job, which no world so far has (plan-memory-reaction
MR3; `openitems.md` "To do: terrain that blocks movement and sight").

Terms:
- **side view**: one axis is up-down (the **gravity axis**); the others are along the ground.
  In 2D that is a side-scroller; in 4D it is three ground axes and one up-down axis, so every
  rule below is written per axis (rule 2) and tested at dims=4.
- **cell kind**: what a cell is made of. Today every cell is open ground. The plan adds kinds one
  rung at a time, each with two properties: how it can be passed, and whether it can be seen
  through.
- **supported**: an NPC is supported when the cell below it (one step down the gravity axis)
  can't be fallen into: a wall, a ledge or the region's bottom edge.

Rules every rung keeps (AGENT_CONVENTIONS): a world rule in both engines (`sim/simulation.py`,
`sim/reference.py`), off by default, so `scripts/fingerprint.py`'s hashes stay unchanged;
`tests/test_engines.py` gets a case; mass conserved (rule 1); N-dimensional (rule 2); keyed
draws (rule 7); tunables in `sim/config.py`. No fitness reward for climbing, jumping or reaching
heights (rule 6): they pay only through the food and wages found there.

## Cell kinds (the whole ladder)

| Kind | Movement | Sight | Rung |
|---|---|---|---|
| open | free | see-through | today |
| wall | can't enter | blocks | 1 |
| ledge | one way along the gravity axis: can stand on it and drop through it, can't move up into it | see-through | 2 |
| climbable (wall face or ladder) | can move up along it | as its cell kind | 3 |
| door / stair | a move into it lands on its linked cell | see-through | 5 |
| brambles | can enter (slowing last, if at all) | blocks | 7 |

## The rungs

Each rung: what changes, how it is checked (tests, then one measurement with a prediction
written into `predictions.md` before the run), and what it unlocks. A rung starts only when the
one before it is recorded. Choices marked **5zorro's** become Shelf cards when their rung starts,
not before (except the sight card, which rung 1 needs now).

### Rung 1: walls (relay item T1)

- **Changes:** a wall cell can't be entered. A move into it fails: the NPC stays, senses
  `moved` = 0 next tick, and the sim counts a **blocked move** (`stats`), the source the host
  interface's "blocked" outcome needs (`docs/host-interface.md` section 3). Walls also block the
  smell-like senses that exist today (relay item T1): fields (stink, scent, pheromone) don't
  spread into or out of a wall cell, and a gradient read toward a wall sees nothing there. Walls
  are placed at world build from a config pattern (for example a border, or a ring around a food
  patch), so the keyed draws after the build are unchanged.
- **Mass:** a wall cell holds nothing: no soil, food, poop or fields. Walls are laid before the
  world's mass is first counted, so the total stays constant from tick 0; nothing can enter a
  wall later (NPCs can't; poop lands where its NPC stands; fields don't spread in).
- **Directional sight:** not in this rung; it waits on card SC1-a.
- **Check:** both engines agree (`tests/test_engines.py` cases "walls, border (T1)", "walls, rooms,
  4d, diffusion, mate sense", "walls, rooms, posts and holes"); `tests/test_walls.py` (both
  engines: nobody enters a wall, walls hold nothing, fields reflect, mass exact, blocked moves
  counted); fingerprints unchanged with walls off; the viewer draws walls. Measurement: warm brains
  (Z3's 2D hall, `snapshots/z3-best-2d`) in a world with walls, against the same world without:
  the share of moves blocked, and collapses per 1,000 NPC-ticks. Prediction written before the
  run (the AI-LLM expects many blocked moves at first, since no brain has met a wall: model).
- **Result (T1a-T1c, 2026-12-05, 0be7d7a):** built as above (`Config.walls`: "border", "rooms";
  engines agree, fingerprints unchanged). T1c measured (`scripts/t1_walls.py --scale 0.6`: Z3's
  2D hall, 8 entries x 5 seeds, 3,000 ticks, item Z's zero-food world at hunger x0.6):

  | walls | blocked moves / 1,000 NPC-ticks | collapses / 1,000 NPC-ticks (se) | mean population |
  |---|---|---|---|
  | none | 0 | 0.99 (0.05) | 34.8 |
  | border | 87.3 | 8.02 (0.48) | 32.1 |
  | rooms | 114.3 | 11.29 (0.36) | 30.8 |

  Rooms cost as predicted; the border alone costing 8x was not predicted (predictions.md, item T1c).
  Likely cause (model, untested): every direction the sim gives (post, shrine, secret, memory slots)
  and the scripted walk to a late worker's post (`work.walk_action`) point the shortest way around
  the wrapped world, so with a border about half point through it. **Decided (5zorro, 2026-12-05, card
  T1-a):** the directions keep wrapping; brains are to learn the border, using sight (SC1-a) and
  memory to tell when a sense points wrong. The oracle route (smells that follow walkable paths) is
  kept as an idea. The cheap check of the cause (card T1-a's option 0) was not run.
- **E1, an edge-trained hall (relay item E1, 2026-12-06; 5zorro's question from card H1-b: are
  brains trained with an edge better at random walls?).** Design (the AI-LLM's): Z3's 2D loop
  (6 rounds, hunger x0.2 -> x0.35, mutations 120 -> 30) started from Z3's hall, in two runs on the
  same seeds: `walls=border`, and no walls (the control for 6 more rounds of training). From each
  run, the loop's brains arm's kept pool at round 5 (`snapshots/e1-{border,none}-best-2d`) measured as T1c (x0.6, 8 entries x 5 seeds, 3,000
  ticks), plus the founders' own collapses (`t1_walls.py` now counts them, since the pools breed
  differently). Commands, exports and measurements: `runs/relay-E1/commands.txt`; the table is from
  `runs/relay-E1/founders-*-x06.json` (the earlier `walls-*-x06.json` are the same runs without founder counts). Per 1,000 NPC-ticks (founders per 1,000
  founder-ticks), standard errors in brackets:

  | pool | rooms: blocked | rooms: collapses | rooms: founders | no walls: founders | rooms: population |
  |---|---|---|---|---|---|
  | Z3's hall | 114.3 | 11.29 (0.36) | 11.57 (0.45) | 0.99 (0.05) | 30.8 |
  | no-walls run | 114.0 | 10.88 (0.31) | 10.56 (0.41) | 1.48 (0.12) | 32.4 |
  | border run | 105.4 | 12.37 (0.19) | 12.83 (0.38) | 2.57 (0.12) | 68.3 |

  - **Not yet.** Border training cut blocked moves a little (rooms -7.5%, on the border itself
    -12.6%), but its brains collapse more, founders included, with walls and without. They also
    breed 2-3x more (population 68 vs 32 on rooms, 157 vs 52 with no walls). Six more rounds
    without walls changed nothing on walls (no-walls run vs Z3's hall).
  - In the loop the border cost a lot even at the easy end: the start hall's race collapses
    were 3.58 per 1,000 ticks with the border at x0.2, vs 0.02 without, and 3.66 after 6 rounds
    at x0.35 (`o2_race_loop.py --report-only --csv runs/relay-E1/e1-{border,none}-2d.json`).
  - Predictions: blocked moves -25% MISS, collapses -25% MISS, the control HIT; crowding alone and
    "the excess is newborns" both measured false (the private predictions log, "item E1").
  - **Why (measured 2026-12-06, relay leg-20261206-040418): the border bred breeders, and their
    own moves bump walls less.** Standard errors below are by brain entry (8 entries x 5 seeds).
    - In the same no-walls x0.6 world, the border run's founders choose "mate" on 282 of every
      1,000 ticks (se 50), against 24 (7) for the no-walls run and 14 (1) for Z3's hall, and have
      3.75 (0.12) children per 1,000 ticks against 1.12 (0.31) and 0.57 (0.06)
      (`runs/relay-E1/proxy/effort-x06.json`). The mating time is a likely cost behind their
      extra collapses (model).
    - Blocked moves per 1,000 moves the **brains chose** (not the posts' scripted walk): rooms
      103 (7) for the border run vs 186 (6) no-walls vs 180 (12) Z3's hall, 44% fewer; on the
      border world 110 (8) vs 130 (6) vs 126 (11), 16% fewer
      (`runs/relay-E1/proxy/brainmoves-x06.json`). Whether that is turning after a bump or
      another way of moving (e.g. staying near mates) is untested.
    - **The posts' walk can't see walls.** With `walk_to_shift` on (this world), workers off their
      post are walked by a script (`sim/work.py` `walk_action`: straight along the wrapped
      difference) that makes 51-65% of all moves here and, on one world per pool, 70-95% of the
      blocked moves (the fresh review of 2026-12-06). An earlier count per move acted on
      (`moves-x06.json`: no difference between pools) mostly scored that script, not the brains.
      The walk is a likely part of T1c's 8x collapses on the border (untested).
    - The border arm's training worlds made 1.3x the NPCs of the no-walls arm's at round 1 and
      2.0-2.9x at rounds 2-5 (`next_id` of each nursery snapshot
      `snapshots/e1-{border,none}-2d/brains/r*-n*/state.json`, mean of 6): selected, not only
      the world. The AI-LLM's reading (model, from a proxy search: life-history theory, where
      deaths an animal can't avoid select for earlier, more breeding): a wall adds collapses the
      brains can't see coming (no passability sense, only `moved` = 0 after a bump: card H1-c),
      births decide which lineages fill a nursery, and the hall's merit ignores births.
    - Measuring stick from here on: wall skill is blocked moves per move the brains chose. The
      probes are kept beside their results (`runs/relay-E1/proxy/`). What next (the walk, breeding
      taken out of training, a wall sense) is 5zorro's call (Shelf cards E1-a, E1-b).
- **The rooms ladder (5zorro, attended 2026-12-06):** a one-cell door is "really harsh"; "start the
  rooms pattern gentle and make it more harsh as the brains adapt. If they can't adapt to gentle, why
  are we hoping that harsh would work?" Built the same day: `Config.wall_door_width` (the doorway's
  width, centred on size // 4; 1 = T1's pattern, so T1c and E1 stand) and outhouses moved to an open
  neighbour of the post (`sim/work.py` `outhouse_cell`: in seed 0's rooms world post 1's outhouse was
  inside the border, so its workers could never reach it; openitems "Problem case 7"). Checked by
  `tests/test_walls.py` (a wider door, outhouses off walls) and a `tests/test_engines.py` case. The
  fingerprints are unchanged, but they run only default worlds (no posts, no outhouses); that outhouses
  without walls stay put rests on the code (the first cell tried is the old one) and
  `tests/test_occupations.py`. Training up the ladder (narrow the door one step each time the
  kept pool copes) is relay item WL.
  - **WL step 0, the posts' walk in the rooms world (relay leg-20261206-190433):** the walk that takes
    late workers to their posts steps straight at the post and can't see walls (card E1-b). Measured
    with a probe that, in its own process only, swaps in a walk that follows the shortest path around
    the walls (`runs/relay-WL/probe_walk.py`, t1_walls's world: Z3's hall, hunger x0.6, outhouses on
    and now off walls, 8 entries x 5 seeds x 3,000 ticks). Founders' collapses per 1,000 founder-ticks:
    no walls 0.99, rooms with today's walk 9.46, rooms with the wall-aware walk 2.57; blocked moves per
    1,000 NPC-ticks 103 vs 20. So the walk causes 81% of the rooms world's extra collapses; with it
    fixed, rooms cost the brains 2.6x the no-wall rate. The ladder would mostly train around the
    script, so it waits on card E1-b option b (a wall-aware walk in both engines).
  - **The walk goes around walls (5zorro, 2026-12-08, card E1-b option b; attended).** Built in both
    engines: `Config.walk_around_walls` (on by default; no effect without walls). The posts' scripted
    walks (a late worker to its post, an urgent one to its outhouse) step to the neighbour nearest the
    target by the path around the walls (`World.path_steps`, a breadth-first distance map per target,
    cached since walls don't move; `sim/work.py` `walk_action`, the probe's tie rule: the straight step
    if it is one of the nearest). The outhouse's urgency counts the path's length, not the straight way.
    The brains' direction senses still wrap (card T1-a). Checks: `tests/test_walk.py` (the map against a
    plain search in 2D and 4D, shortest paths with no bumps, a late worker walked past the rooms wall in
    both engines) and the engine-parity cases with walls; `scripts/fingerprint.py` is unchanged, but it runs
    no walled world, so it guards only that worlds without walls are untouched. Cost (measured by the review
    of 2026-12-08): a walled 2D world ran about 5% slower with the rule on; a map takes 2.8 ms (2D, size 32).
    Results: `runs/e1b-walk/aware-x06.json` and `straight-x06.json` (local; commands in its `commands.txt`). Measured
    (rule on vs off, `scripts/t1_walls.py --walls rooms border [--set walk_around_walls=false]`): founders' collapses per 1,000 founder-ticks (`scripts/t1_walls.py`, Z3's hall, x0.6, outhouses on, 8 entries x 5 seeds x 3,000 ticks): rooms 9.46 -> 1.80, border 8.01 -> 1.48, against 0.99 with no walls; blocked moves per 1,000 NPC-ticks rooms 103 -> 20, border 88 -> 12.
    With the rule off, the rooms rows equal WL step 0's row for row; with the rule on but the urgency
    left straight (a check with no switch in the sim: `runs/e1b-walk/urgency_straight.py`, local, patches
    `work.urgent` in its own processes), they equal the probe's 2.57. So the walk takes rooms 9.46 -> 2.57 and the urgency
    2.57 -> 1.80: a worker who set off on the straight way's timing overflowed on the way round, and an
    accident's stink and pain cost health (predictions.md, 2026-12-08, card E1-b). What walls still cost
    the brains: 0.81 per 1,000 in rooms, 0.49 on the border. T1c, E1 and WL step 0 were measured with
    the straight walk; `--set walk_around_walls=false` reproduces them.
  - **WL step 1, the adaptive door (relay leg-20261208-220433).** Built in `scripts/o2_race_loop.py`
    (a script, no `sim/` change): `--door 15 9 5 3 1` sets each round's `wall_door_width` (structural,
    so per round; `--set` must hold `walls=rooms`). After each round the brains arm's kept pool takes a
    door check: raced on fresh scenarios (not the ones it was selected on, so selection's luck doesn't
    flatter it) in the round's world and in a comparison world (`--door-base`, default no walls, the
    item's proposal). The width narrows one step when the pool's founders' collapses per 1,000
    founder-ticks on the current width are at most 1.25x the comparison's (`door_passes`), and stays
    otherwise; the loop stops when the last width passes or after 3 rounds stuck at one width
    (`door_next`). Checked by `tests/test_research_scripts.py` (the step rule, the widths, fresh seeds,
    walls=rooms required) and a smoke run (the widths reach the nurseries; a rerun resumes).
  - **Calibration before step 2: the door costs nothing; the border costs everything.** In the loop's
    own race world (E1's round-0 world, Z's zero-food world at hunger x0.2, and x0.35), Z3's hall
    (20 entries x 8 seeds x 1,200 ticks, 30 founders; the walk goes around walls), founders' collapses
    per 1,000 founder-ticks (`runs/relay-WL/calibrate_door.py`, local; standard errors by entry):

    | world | x0.2 | x0.35 |
    |---|---|---|
    | no walls | 0.010 (0.004) | 0.099 (0.017) |
    | border | 0.941 (0.079) | 1.128 (0.089) |
    | rooms, door 15 / 9 / 5 / 3 / 1 | 1.07 / 1.00 / 1.04 / 1.02 / 0.96 | 1.22 / 1.20 / 1.21 / 1.26 / 1.18 |

    Every door width costs what the border alone costs (within 14%, no trend), and the border costs
    ~95x the no-walls rate at x0.2, 11x at x0.35. Of the border world's collapses (every NPC) 88% are
    stink at x0.2 (no walls: 222 collapses in 160 worlds, border 7,673). A probe of where
    (`runs/relay-WL/probe_border_stink.py`, local) found 51% of the border world's NPC-ticks pressed
    against the wall (15% on the same lines with no walls), with twice the stink there, though the
    collapses themselves are spread over the box. Reading (model, untested): the brains' direction
    senses wrap (card T1-a), so NPCs heading the wrap way stand at the wall and poop there. So the door
    ladder has no gradient to climb: against no walls no width can pass (the border is in every
    rung), and against the border every width would pass at once. Card WL-a decided 2026-12-09
    (5zorro): no doorway ladder; two probes of the border's cost (relay item WL), then the queued fixes
    (items PG and WS); predictions C1-C5 in the private predictions log, "item WL step 1".
  - **WL, card WL-a's probes (relay leg-20261211-110402).** Same world as the calibration (x0.2, Z3's hall, every
    NPC, 8 entries x 3 seeds x 1,200 ticks; the first 8 entries of Z3's hall are only 3 distinct brains, so the
    standard errors below, by entry, are too small). Probes `runs/relay-WL/probe_border_why.py` and `probe_drift.py` (local;
    they patch only what the brains read (senses) or choose (`decide_all`'s actions), in their own processes; no `sim/`
    change). Predictions WL-1 to
    WL-16 in the private predictions log, "item WL, the two probes of card WL-a".
    - **Where the stink damage is taken:** 95% at the wall (2.88 per 1,000 NPC-ticks there, at most 0.37 at d = 2-12,
      0.81 at d = 13), where 58% of the poops are dropped. The collapses are counted further in (C5's puzzle); that
      they fire after the damage is model (the probes keep no per-NPC timeline).
    - **Why NPCs stop at the wall: a dead move direction, not the senses.** Z3's hall chooses move+0 on 0.1% of its
      choices and move-0 on 8-12%, with or without walls: on a torus a one-way walker still reaches everything, so
      nothing selected against it (model). With a border, 71% of the wall time is on the x = 1 side. Collapses per 1,000
      NPC-ticks; the other two columns are shares (of NPC-ticks, and of all stink damage taken):

      | arm (the brains' senses or choices patched in the probe) | collapses (se) | share of NPC-ticks at the wall | share of stink damage taken at the wall |
      |---|---|---|---|
      | no walls | 0.01 (0.00) | 0.154 | 0.19 |
      | border | 0.96 (0.06) | 0.514 | 0.95 |
      | border, post / secret / shrine directions unwrapped (no NPC knew a secret: that part did nothing) | 0.36 (0.02) | 0.468 | 0.90 |
      | border, only the post's direction unwrapped | 0.92 (0.04) | 0.519 | 0.95 |
      | border, only the shrine's direction unwrapped | 0.43 (0.02) | 0.463 | 0.88 |
      | border, the stink gradient reflecting at walls | 1.21 (0.01) | 0.529 | 0.96 |
      | border, half the chosen move-0s made move+0 | 0.17 (0.02) | 0.245 | 0.69 |
      | no walls, the same split (control) | 0.00 (0.00) | 0.155 | 0.12 |

      The wrapped post direction points through the wall for only 6% of the post holders at the wall (they head the
      right way and can't get there). The shrine row is not read as a fix: unwrapping it changed what the brains do
      everywhere (staying 3x), an out-of-pattern input; how much the shrine sense adds to the border's cost stays
      unresolved. Why reflecting the stink gradient raised the cost is unexplained. Splitting every axis's moves, not only the dead direction's,
      costs by itself (no walls 0.01 -> 0.05): the other moves are purposeful.
    - **The drift is general:** pools trained on a torus have it in 2D, 3D and 4D (RELATIONSHIPS "Walls"); WS's rooms
      nurseries evened it out in 2D and 3D (blind better than sighted), not in 4D.
    - **4D (R6):** Z5's hall in Z5's own round-0 world (size 10, where 63% of the cells touch the wall): the border
      costs 1.7x (0.22 -> 0.38), two thirds of the extra the posts' pain, a third stink; evening the moves doesn't
      help (0.35). The 2D mechanism (one line of poop on the drift side) has no counterpart at that size. Why the
      pain rises is unchecked.
    - **Which queued fix it points to:** neither the potty gym (the poop is where the drift pins them) nor the wall
      sense as such (blind nurseries even out better): training on walls, which WS's rooms nurseries did in 2D and
      3D. Walled worlds should start from wall-trained pools; a torus-trained hall (Z3, the posts' lineages) will
      pile up on its drift side. Ideas to keep the drift out of torus training are in openitems.
- **Transition points:** T1a the rule built in both engines, off by default, tests and
  fingerprints passing, committed; T1b the viewer draws walls; T1c the measurement recorded.
- **Unlocks:** the obstruction memory gym (G1's case (b): food behind a wall, walked around),
  a bounded region for game adapters (card H1-b), and rung 2.

### Rung 2: gravity and ledges

- **Changes:** with `gravity_axis` set, an unsupported NPC falls one cell per tick along it
  (after the actions, before metabolism; a fall counts as displaced, not as its own move).
  Moving up the gravity axis is refused unless an action allows it (rung 3), so walkers live on
  surfaces. A ledge is one-way along the gravity axis: an NPC on top is supported, an NPC below
  can't move up into it, an NPC can drop through it on purpose (`move` down). Rule 2: "one way
  along an axis" works in any number of dimensions.
- **Check:** engine tests (falls, ledges both ways, 4D); a fall never passes through a wall;
  mass exact. Measurement: Z3's warm brains in a side world with a floor (one wall row) and food
  only on the floor, against the flat world: fed share and blocked moves. They were trained on a
  flat torus, so the up-down axis is new to them (model: they lose time pushing up).
- **Unlocks:** heights matter: rung 3.
- **5zorro's:** how deep a fall can be before it hurts (fall damage, or none).

### Rung 3: jump and climb

- **Changes:** two new actions, appended last so older brains widen by appending (as the
  nursery already does for new outputs). `jump`: a supported NPC moves up one or two cells (a
  tunable) if they are open. `climb`: an NPC next to a climbable cell moves up one cell. Both
  cost the hunger a move costs (no new cost unless 5zorro decides one).
- **Check:** engine tests; brains from earlier rungs load and run with the new outputs at small
  random weights. Measurement: food on a raised platform reachable only by jumping or climbing;
  a race loop (as `scripts/o2_race_loop.py` runs them) from rung 2's best pool: do jumps and
  climbs at the platform rise over rounds, and does fed share follow?
- **Unlocks:** reaching heights by walking bodies.
- **5zorro's:** jump height, and whether jumping costs extra.

### Rung 4: flyers

- **Changes:** a second body kind, set per NPC at birth (inherited, not mixed): flyers get a
  `flap` action that moves them up one cell against gravity, at a hunger cost per flap; between
  flaps gravity applies as for walkers. The brain's input says which kind it is.
- **Check:** engine tests; mass exact (body kinds differ only in actions). Measurement: food
  high up and low down; flyers and walkers side by side from their own warm starts: where each
  kind feeds.
- **Unlocks:** the bird model DESIGN 13 names for 4D Miner's flyers, in a world small enough to
  watch.
- **5zorro's:** flap cost; whether the two kinds can mate (today one species).

### Rung 5: doors and stairs as pointers

- **Changes:** a door or stair cell links to another cell, possibly on another level of the
  map. A level is a separate region of the same grid (so mass stays one pool, rule 1), joined
  only by links. A move into a link lands on its partner cell.
- **Check:** engine tests (links both ways, 4D, mass exact). Measurement: food on level 2 only,
  NPCs born on level 1: does the door get used, and does that rise over race rounds?
- **Unlocks:** buildings and multi-level maps, the shape of most game levels.
- **5zorro's:** whether smells and sounds pass through a link; how an NPC senses where a door
  leads (or not at all).

### Rung 6: foods and jobs at heights

- **Changes:** no new rule: food patches, posts and sandbox stations placed at heights and
  behind links, combining rungs 1-5.
- **Check:** the measurement only: a race loop from the best pools of rungs 3-5; jobs done and
  fed share against the same world with everything on the floor.
- **Unlocks:** occupations in a vertical world.

### Rung 7: brambles

- **Changes:** a cell kind that can be entered but blocks sight (needs card SC1-a's sight model
  in place). Slowing comes last, and only if 5zorro wants it (rung 7b).
- **Check:** engine tests; measurement: food hidden in brambles, found less often than in the
  open (prediction before the run).
- **Unlocks:** hiding places, and partial sight that short-term memory can help with.

## Open choices

- **SC1-a, decided (5zorro, 2026-12-05): axis rays under the hood** (option a: N-dimensional,
  rule 2), **drawn in the viewer as a view cone.** Cone width by role: a forager almost 360 degrees, a
  hunter narrow, a hunter-gatherer mostly narrow. A narrow cone needs a facing direction, so
  looking and moving become separate outputs (an NPC can walk south while looking west); that has
  to be trained, and matters most for hunters. Not built; rung 7 and the hunter world need it.
- The rest are marked **5zorro's** in their rung and become cards when the rung starts.

## Status

| Rung | State |
|---|---|
| 1 walls | done (relay item T1: rule and viewer 0be7d7a, measurement 2fe58ff); card T1-a decided 2026-12-05 (above); an edge-trained hall is relay item E1; card WL-a's probes done (relay item WL, above: the border's cost is a torus-trained move drift) |
| 2-7 | not started; not on the relay's item list |
