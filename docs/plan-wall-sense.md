# Plan: a wall sense, then walls trained (relay item WS)

## Goal (5zorro)

- Card E1-a (decided 2026-12-09, in chat): option b, "a wall sense", tied to a selection pressure: "the direct
  relationship is a sense connected to a selection pressure (time/distance to travel to food)", not a rerun of the
  border training, which bred breeders ("rewarding A while hoping for B").
- 5zorro on the sense (`openitems.md` "A wall sense"): "wall sense should be a thing"; it "populates with
  visibility or movement/sound".
- Card SC1-a (decided 2026-12-05): the sight model is **axis rays under the hood**, drawn in the viewer as a view
  cone; a forager's cone is almost 360 degrees, a hunter's narrow (a facing direction, not built).

## Terms

- **Ray:** a straight look along one axis direction (+ or - along axis 0, 1, ...), 2 x dims of them.
- **Nearness:** what a ray reports, 1.0 for a wall on the next cell, falling to 1 / range at the ray's last cell,
  0 when no wall is in range.

## WS1: the sense (the AI-LLM's design, vetoable; built 2026-12-10)

- `Config.wall_sight` (range in cells, 0 off): 2 x dims rays, each reporting its nearness (Terms); the exact
  formula and order are in `sim/sight.py`'s docstring, their one home. Walls only: NPCs, creatures and food don't
  block a ray. No facing: every NPC sees along all axes (SC1-a's forager cone).
- Why rays and not bumps or sound (5zorro named all three): rays are the sight model 5zorro decided (SC1-a), and the
  bump sense already exists (`moved` = 0 after a blocked move; ARCHITECTURE section 1). Sound and a learned
  passability map (`openitems.md` "Passability learned into a map") would be later senses.
- Last in the sense vector (after the hole sense), so pools from before widen at zero weight (`seed_brains`) and act
  as before until mutation uses the rays. Without walls it reads zeros, so a pool can move between walled and open
  worlds. A structural setting (equal within a batch; not changed mid-run).
- **Check:** both engines match exactly (`tests/test_engines.py`, 2D rooms and 4D border); the rays' values, the
  zero-weight widening and a snapshot round trip (`tests/test_wall_sight.py`); `scripts/fingerprint.py` unchanged
  (the sense is off by default).
- **Range:** 4 cells to start (the AI-LLM's number: in 2D's size 32 the rooms' wall runs 16 cells from the border,
  so a ray of 4 sees a wall well before a bump but not across a room). WS2 may ladder it.

## WS2: walls trained where travel time to food is the pressure (the AI-LLM's design, vetoable)

- **World:** the M2 forager world (`scripts/ws2_walls.py` `forager_world`: the play world's shape per dimension, no
  posts, wild food) with `walls=rooms` (one wall across the map with a doorway), breeding on (5zorro: "breeding left
  on"), so a brain that wastes moves on walls reaches food later and eats less. Changed from the sketch's start (item
  E1's zero-food posts world) when WS2 started: there the wage arrives at the post and the posts' walk, wall-aware since
  2026-12-08, does the travelling, so rooms cost its founders little (RELATIONSHIPS "Walls": 1.80 vs 0.99 per 1,000),
  and every move here is the brain's own (no walk to separate out).
- **Step 0** (relay rules R1, R2; `scripts/ws2_walls.py`, clonal worlds, 12 entries x 4 seeds x 3,000 ticks): the
  forager pools on rooms vs no walls, the zero-weight floor (the same pool with the rays at zero weight) and the price
  check (over entries, the link between blocked moves and founders' collapses). The numbers: RELATIONSHIPS "Walls".
  The floor isn't identical to the blind arm, only equal within noise: a new sense moves the founders' start cells
  (gotchas).
- **Nursery** (`scripts/ws2_nursery.py`): the forager world with rooms and the nursery rules, `wall_sight` 4 and 0
  (the blind control: bumps only) on the same nursery seeds, 3 seeds per arm, 3 chained rounds of 20,000 ticks, from
  the M2 forager pool (2D `hdist/d2-s32-r4-h16-...-n100`, 4D `arena-fixed/persist-n100-r35`).
- **Measures:** each round-3 hall in fresh rooms worlds (`ws2_walls.py --seed-base 1000`, at its own sight): the
  founders' own collapses (pools that breed differently crowd their worlds), collapses by cause, blocked moves per
  1,000 moves made, eats per NPC-tick; arms compared by nursery (3 vs 3). 2D and 4D (relay rule R6), 3D as the cheap
  check.
- **Prediction** before each run, in the private predictions log.
- **Results (2026-12-10/11):** RELATIONSHIPS "Walls" holds the numbers. In short: the sense is used and pays modestly
  (a paired ablation shows it, 10 lineages an arm; 3 halls an arm can't resolve gaps under ~25%). The walls' cost is
  mostly stink near the wall, not the trip to food, which is why the gain is small. Commands: `runs/relay-WS/commands.txt`.
- **Next:** the 3D check (relay rule R6): step 0, 3 rounds of nurseries both arms, and the paired ablation, at 3D's
  forager pool (`hdist/d3-s14-r1.88-h16-metabolism_rate0.009-nutrient_decay0.0027-n100`, its hunger via --set).

## Transition points

WS1 built, tested, fingerprints unchanged, committed (an information card posted). WS2 2D measured; WS2 4D measured;
the 3D check.

## Status

| Step | State |
|---|---|
| WS1 | done 2026-12-10 (relay leg-20261210-203411) |
| WS2 | in progress (relay item WS, leg-20261210-220342): 2D and 4D measured; the 3D check next |
