# Roadmap

The proof of concept "passes" when milestones 1 to 5 hold in the Python
prototype without scripting the behaviors directly. Then move toward 4D Miner.

## M0: Plumbing ✅
- N-dimensional world, conserved mass loop, tiny brains, aging, collapse/death,
  prayer and secrets, snapshots, headless runner, 2D viewer, tests.
- Current honest state: random brains collapse a lot and births are rare.
  Evolution happens mostly through hall-of-fame top-ups. That's expected at this stage.

## M1: Survival ✅ (2026-11-02)
Done through the nursery: brains evolve offline under harsh rules, and play
worlds start from them. Nursery brains halve collapses vs scratch in 2D
(0.9 vs 1.8) and 4D (0.6 vs 1.4). Details: plan-m1 (archived: `docs/RELATIONSHIPS.md`, "Archived plans").

**Pass:** collapses per NPC fall over generations; NPCs keep nutrients up
without help. Watch `clpse` and `gen` in the headless table.
Likely work: tune hunger/food numbers, maybe start brains with a mild
"eat when hungry" bias, try more hidden units.

## M2: Diet drives travel ✅ (2026-11-07)
Passed in 2D, 3D and 4D (4D's diet goal is 0.8, 5zorro 2026-11-07); the record is
plan-m2 (archived: `docs/RELATIONSHIPS.md`, "Archived plans"), the relationships it found are in `docs/RELATIONSHIPS.md`.
Where to dig if a 4D diet of 0.9 matters again (none built; from plan-m2 R15):
1. The selection signal: at 0.36x hunger almost nothing collapses, so selection on not
   collapsing barely sees diet; score brains in a harsher test world where a poor diet
   causes collapses (racing at 1x raised diet ~0.05, R14). A direct diet reward may cross
   rule 6.
2. The lineage rule in 4D almost never gives its big jumps; test 4D with it off.
3. Brain shape, not size: the forager's rule is a product, cheaper with depth; a second
   hidden layer is untested (8-32 units in one layer are flat).
4. Luck per output option (5zorro, R14): needs per-action counters in scenario worlds.
5. Lattices (hex/FCC/D4) and diagonal moves change the hunger distance.
6. A weight pull-back mutation for the late decay at 1x (low priority at 0.36x).
**Pass:** `diet_diversity` stays high *and* NPCs move between food zones
(add a metric: distinct food zones visited per lifetime).

## M3: Stable population from real births ✅ (closed by 5zorro, 2026-11-09)
Closed with populations that hold on their own births but cycle (boom and
bust on stink) instead of settling: 5zorro, "i don't care too much about
trying to make it perfectly even and at equilibrium... Lets mark it done and
move on." The steadiness criterion below was not met in M3's band; what
holds and what cycles is in plan-m3 S3c (archived: `docs/RELATIONSHIPS.md`, "Archived plans").
Rewritten 2026-11-08 (5zorro: "m3 was written a long time ago. is it still
relevant?"); plan: plan-m3 (archived: `docs/RELATIONSHIPS.md`, "Archived plans").
**Pass,** in 2D, 3D and 4D, play worlds started from each dimension's M2
nursery at its M2 hunger (2D 1x, 3D 0.9x, 4D 0.36x), several seeds, judged
over the second half of each run:
- births outnumber top-ups at least 10 to 1 (`stable_max_spawn_fraction` 0.1);
- the population stays off the top-up floor (`min_population`) and off the
  `max_population` cap (a cap holds a population as surely as the floor does);
- the population varies little (std / mean below `stable_max_cv`, 0.15).

What holds it steady (food, poop and fertilizer, stink, crowding, aging) is
measured and reported, not required (rule 6). The original pass was one
`run_headless.py --until-stable` run, with "the poop-fertilizer loop keeps it
from booming and crashing"; that loop is now a candidate explanation.

## M4: Trade emerges
**Pass:** gives happen well above the random-brain baseline, and gifts flow
from NPCs with surplus of a food type to NPCs lacking it. Add a reciprocity
metric. Compare against a run where `give` is disabled.

## M5: Secrets spread
**Pass:** prayers get answered (not just smitings), shared secrets get claimed,
and NPCs who learn a secret head toward it.
Smiting is off by default since M1 (`Config.smiting`). Turn it back on here,
starting from a snapshot that already survives hunger, and expect it to need
retuning.

## M6: Instinct vs. learning
Implement the evolvable tradeoff (cheap decision tree vs. costly learning that
can find secrets). See whether populations settle on a mix.

## M7: Emergent signals and the universal translator
Add signal outputs/inputs, then a translator view (with the comedy patches).

## M8: LLM pawn and LLM deity
Implement `LLMController` with a bring-your-own key, plan caching, and
cost limits. Then a deity that answers prayers.

## M9: Finite resources with land memory
Renewable vs. finite items; consumed finite resources convert nearby land into
the inputs to regrow them.

## M10: Godot prototype (optional)
Same rules, nicer visuals, playable deity.

## M11: 4D Miner port
1. C++ brain forward pass + JSON loader, verified against Python outputs. Done 2026-12-05 (relay item N1):
   `core/`, a plain C interface; parity, limits and fuzzing in `core/README.md`.
2. World fields and NPC loop in a 4DModLoader mod, NPCs as simple shapes.
3. Background-thread API calls for LLM features.
4. The 4D body (six eyes, six arms, sign language, rhino head) and directional sound.
5. Ship a baseline snapshot with the mod.

Not on this path: a GPU backend (stage G4 of the archived GPU plan) was parked by 5zorro on
2026-11-06: sweeps already meet the 5-minute goal on the CPU (40 runs x 10,000 ticks: ~75 s in
2D, ~3 min in 4D), and the mod will likely run the sim on the CPU.
