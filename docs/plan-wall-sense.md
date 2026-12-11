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

- `Config.wall_sight` (range in cells, 0 off; `sim/sight.py`): 2 x dims inputs, in `World.adjacent`'s order (+1
  then -1 along each axis), each `(range + 1 - k) / range` for the first wall k cells away. Walls only: NPCs,
  creatures and food don't block a ray. No facing: every NPC sees along all axes (SC1-a's forager cone).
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

## WS2: walls trained where travel time to food is the pressure (the AI-LLM's sketch, vetoable)

- **World:** `walls=rooms` (one wall across the map with a doorway), breeding on (5zorro: "breeding left on"),
  wild food as in the play world, so a brain that wastes moves on walls reaches food later and eats less.
- **Arms:** the same nursery, from the same start pool, with `wall_sight=4` and with `wall_sight=0` (the blind
  control: bumps only). The start pool, rounds and lengths are taken from item E1's run (`runs/relay-E1/commands.txt`,
  Z3's 2D hall) when WS2 starts; 4D after 2D (relay rule R6), 3D as the cheap check.
- **Measures:** in fresh rooms worlds (held-out seeds), each arm's founders' own collapses (`scripts/t1_walls.py`:
  pools that breed differently crowd their worlds), blocked moves per move the brains chose (the walk's moves left
  out: gotchas "A brain's chosen action isn't the action taken") and food eaten per NPC-tick; first the same pool with
  and without the rays' inputs (zero weight) as the floor, and the price check (relay rule R2): in the start pool's
  round-0 rows, the link between blocked moves and the score.
- **Prediction** before each run, in the private predictions log.

## Transition points

WS1 built, tested, fingerprints unchanged, committed (an information card posted). WS2 2D measured; WS2 4D measured;
the 3D check.

## Status

| Step | State |
|---|---|
| WS1 | done 2026-12-10 (relay leg-20261210-203411) |
| WS2 | not started (relay item WS) |
