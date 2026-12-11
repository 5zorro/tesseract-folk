# Relationships: what the measurements say

5zorro's standing priority is relationships over single results: what changes with what,
and roughly how much. This file collects them, one or two lines each, grouped by the
layers of `docs/ARCHITECTURE.md`. Each line points to where the table, the command and
the caveats live. To check a line, rerun the script that section names (keyed
randomness reproduces it); run outputs in `runs/` are local, not published.

**Labels.**
- **law**: repeated across dimensions, sizes or runs.
- **finding**: one setup, enough seeds or brains to trust within it.
- **hint**: one run, few seeds, or noisy.
- **model**: the AI-LLM's reading or arithmetic, a hypothesis until tested. Only the
  lines marked law, finding or hint are measured.

Where an entry says "x0.6" it means hunger at 0.6 times `nutrient_decay`'s default.
"Per 1,000" means per 1,000 NPC-ticks unless it says founder-ticks.

Compiled 2026-12-09 by the AI-LLM from the plans, the table "Relationships we measured"
that `docs/research-tuning.md` held until then (the M2-O2 rows in long form), and the
relay's results. Finished plans were then deleted; "Archived plans" at the end says how to
open any section a line here names.

## World and population

| Relationship | Label | Evidence |
|---|---|---|
| Stink sets the density ceiling: K (where births minus deaths turns negative) is 0.03-0.32 NPCs a cell with stink on; ~3x higher with it off and food depleting, ~30x with food refilled | finding | plan-m3 "What limits each world" |
| K rises with stink decay about in proportion or faster: decay x8 (0.025 -> 0.2) gives K ~10x (3D L=10, 4D L=6) to ~32x (3D L=8) | finding (3 seeds) | plan-m3 "K against stink decay"; relay item A |
| K rises with the stink threshold: x4 (0.25 -> 1.0) gives K ~5.6x-10x; K ~ threshold x decay holds within a bin in most stink-bound tiles | finding (3 seeds) | plan-m3 "K against the stink threshold"; relay item B |
| Stink decay is the strongest population lever: 0.0125 -> 0.2 gives elasticity up to 1.5 (3D L=8, 30 -> 259 NPCs) | finding | plan-m3 "Stink decay and idle hunger" |
| Holes, even when used, raise K at most ~1 bin: a hand-built digger lifts population (4D L=7 160 -> 520) but stink stays 54-100% of deaths | finding | plan-m3 (relay item I) |
| Enriching food lowers 4D's population (paradox of enrichment): more growth, patches or soil give a hump with deepening swings; smooth with stink off. Stink is a delayed regulator that overshoots | finding | plan-m3 "Lever ladder results" |
| Population scales with cells, not food: 4D sizes 6/7/8 hold ~0.05-0.065 NPCs a cell at equal total food, but small worlds cycle (stink 89-99% of deaths) | finding | plan-m3 (carrying capacity) |
| Big tiles are reach-limited: past a tile side (1D 1024, 2D 24, 3D 13) worlds starve before breeding even with full food and no stink | finding | plan-m3 "What limits each world" |
| An Allee threshold near 0.005-0.01 NPCs a cell: below it births are 0 in every condition; populations are bistable (cap or floor) | finding | plan-m3; plan-m2 R12 |
| Soil mining: NPCs eat in rich cores and poop everywhere, so cores lose their soil; soil diffusion 0.03-0.1 ends it (cores hold ~0.6-0.75 soil), poop diffusion alone does nothing | finding | plan-m3 S3b |
| Mates within reach ~ N (1 + 2d) / cells: NPCs sit as if scattered at random | law (2D-4D) | plan-m2 R9 |
| Smell reach shrinks with dimension in the code, harmlessly | finding | plan-m2 R2; research-tuning §4 |
| A food type's total over a world = 603 / the peak of its overlapping patches, so types get unequal totals per seed (even over 400 seeds); 5zorro: leave it, keep trainers multi-seed | finding | handoff 2026-12-05; openitems "Food types get unequal totals per seed" |

## Body, hunger and dimension

| Relationship | Label | Evidence |
|---|---|---|
| Random-walk search time per extra dimension grows ~0.7 x width / target size | law | research-tuning §4b; plan-m2 R6 |
| The last fertile hunger falls ~0.6x per dimension (2D 1.0-1.2x, 3D 0.6x, 4D 0.35-0.4x); chosen working hunger 2D 1x, 3D 0.9x, 4D 0.36x | hint (2 seeds); decision 5zorro 2026-11-07 | plan-m2 R11, R12 |
| Hunger distance: births stop when the median random walk between foods costs ~0.14 of a hunger clock (0.12-0.16 in 2D-4D) | hint | plan-m2 R11 "Hunger distance" |
| Collapses rise linearly with hunger past the fertile range: ~3.4 per 1x in 2D/3D, ~4.6 in 4D | hint | plan-m2 R11 |
| Satiation caps any eater's refill at ~0.0047 a nutrient a tick; an idle 2D NPC (decay x2.5 = 0.0075) starves however it is fed | model, from the rules; matches measured idle starving | plan-occupations "The dole fix" |
| The starving ceiling is set by the collapse rule: a never-eater starves at most 25 / (25 + 0.3 / `nutrient_decay`) of the time (20% 2D, 8.3% 4D); naive pools reach about half | finding; the collapse-floor cause is model (arithmetic, untested) | plan-occupations O2 "Grid results" |
| Shortfall normalises hunger and rewards: collapses ~ 27 x starving share - 0.6 per 1,000 (R^2 0.97 over hunger x1-x3 and food x0.02-x0.01), but reward cuts (/1.25 to /2) land +4% to +18% off the line | finding (2D) | plan-occupations O2 "Shortfall" |
| Hunger and rewards don't trade 1:1: cutting food and wage by k is much gentler than hunger x k | finding (2D) | plan-occupations O2 "Equivalence" |
| Idle hunger (0.5x-4x) moves nothing: brains are idle past the grace in <= 1% of NPC-ticks | finding (1D-4D) | plan-m3 "Stink decay and idle hunger"; relay item H |
| 4D needs `food_patch_radius` 2.0: at 4.0 every 4D cell grows every food and foraging is trivial | finding | gotchas.md; plan-m1 |
| With lives ending only at old age, a steady population needs ~2 children a life | finding (11 sources) | plan-m3 S1 |

## Brain

| Relationship | Label | Evidence |
|---|---|---|
| The forager's move and eat rules are products (need x what is there): no linear brain does it; one hidden layer can | finding | plan-m2 R8 |
| The senses carry enough for the diet goals in 2D-4D: a sense-only forager passes, even right only 30% of the time | finding | plan-m2 R8 |
| Ticks for a nursery to reach its knee ~ weights^0.5 (2D and 3D) | law (5 sizes) | plan-m2 R7 |
| Brain size 8-32 doesn't change 4D's ceiling at 0.36x; 4D diet (~0.77-0.80) is flat across mutation size, brain size and selection noise | finding | plan-m2 R15 |
| Today's saved forager shapes (inputs-hidden-outputs): Z3 2D 99-16-17, G3 2D 110-16-18, Z5 4D 131-16-21; the reaction queue's one-hots are 45 of Z3's 99 inputs; the hidden layer is narrower than the output layer | measured (read from the saved halls) | openitems "Brain size against today's inputs"; the test is plan-brain-size |
| A reaction delay of up to 5 ticks is free (Q = 1, 3, 5 score as Q = 0 within seed noise, 2D and 4D) | finding | plan-memory-reaction MR1 |
| Recurrent memory is a short echo plus a set-point (r ~0.6 at lag 1, 0 by 10); clamping it changes foraging less than seed noise in most nurseries | finding | plan-memory-reaction MR0 |
| Foraging in today's worlds needs neither memory nor food scent; food scent pays off only through the nursery | finding | plan-memory-reaction "After MR2"; handoff Status |
| No brain has used the chime (a one-tick cue to remember), with learned memory or a scripted buffer, with free or costly presses (gym lift -0.002 at delay 2) | finding (G1, G2, G3) | plan-memory-reaction MR3 "G1a" to "G3" |
| A subnet from another hall needs its own memory: an assembled 4D NPC attends 0.571 (fed 0.983) with its worker net's memory clamped vs 0.353 unclamped, because the worker read memory only the forager writes | finding | plan-occupations O3 "O3c" |
| 32 hidden units are no better than 16 in 2D: from Z3's 99-16-17 hall grown to 32 (silent new units), 6 rounds of item E1's no-wall loop; with breeding off, founders' collapses per 1,000 founder-ticks at x0.6 per distinct brain, held out: best 1.12 (SE 0.13) vs 1.22 (0.14), mean 1.19 (0.05) vs 1.31 (0.13); ~5% more wall time a round (a proxy: the loops side by side, not a timed tick). A pool mean with breeding on gave either sign (first 8 entries 32 better by 19%; all 20, 32 worse by 15%), because it measured clones and crowding | finding (2D only: 4D waits on card BS-a) | plan-brain-size BS2; `scripts/bs_distinct.py`; `runs/relay-BS/` (local) |

## Selection

| Relationship | Label | Evidence |
|---|---|---|
| One life is a noisy score: a hall's own merit ranks brains no better than chance against a shared-scenario race (rank correlation ~0) | finding | plan-m2 R14 |
| Brain differences in a hall shrink ~100x in the first ~100k ticks while luck shrinks ~10x, so luck's share of a score rises to 50-80% | hint | plan-m2 R14 |
| Shared scenarios needed for a 0.8-reliable rank: attendance < 1, fed < 1, collapses ~2-4 | finding | plan-occupations O2 "Race results" |
| Squared weight norm grows as neutral drift: start + mutations/child x scale^2 x generations | law (4D, 3 sizes) | plan-m2 R10 |
| Mutation size is an inverted U centred on 0.3; the textbook 1/L rule (1 mutation a child) loses here | finding | plan-m2 R15; research-tuning §1 |
| A child keeps its parents' attending at 30 or 120 mutations (120 minus 30: -0.007, SE 0.004) | finding | plan-occupations "Item Z" Z4 |
| A crossover child breaks when its parents' weights are far apart: within relative distance 0.8 it races like them; beyond 1.0 every 4D child loses | finding | plan-occupations "O2: rung B again and rung C"; `o2_race_loop.cross_by_distance` |
| A nursery selects only where lives differ in collapses: an easy end where nobody collapses leaves it nothing to rank (Z3 4D merit spread 0.007-0.03 vs Z5's 0.08-0.37) | finding | plan-occupations "Item Z" Z5 "Why it worked" |
| A hunger ladder started where non-attenders collapse beats fixed hunger: 4D hard-end race attends 0.819 vs 0.637, collapses 0.18 vs 0.44 per 1,000 | finding | plan-occupations "Item Z" Z5 |
| A nursery that rewards not collapsing selects mating away where a child costs body; scoring births in the race restores it | finding | plan-m3 S1b, S3 |
| Unavoidable deaths select for breeding: border-trained founders choose "mate" on 282 of 1,000 ticks vs 24 (no-walls run) and have 3.75 vs 1.12 children per 1,000 | finding; the life-history reading is model | plan-sidescroller rung 1 "E1" |

## Work, wages and occupations

| Relationship | Label | Evidence |
|---|---|---|
| Lateness is nearly free to selection: with posts on, untrained and trained brains alike are on time ~0.5% and leave 7-13 times a shift | finding | plan-occupations O1 |
| Selection follows what an activity passes on: attendance climbs only where attending changes what a life leaves (4D n100: attenders have 1.7x the offspring) | finding | plan-occupations O2 |
| The wage must be a big enough share of a life's food: halving 2D wild food turned selection on attendance on | finding | plan-occupations O2 ladder |
| Attending pays and is selected, but doesn't respond: positive selection differential in every nursery, yet 60k ticks moved attendance ~0 | finding | plan-occupations O2 rung A |
| In a zero-food world (every bite is wage) attendance goes with fed (Spearman +0.84 to +1.00) and race selection raises it | finding | plan-occupations "5zorro's zero-food world" |
| In a zero-food world the body is the pantry: 4D's body holds 1 / `metabolism_rate` = 278 ticks of intake, 2D's 100, against a 200-tick off shift | finding; the arithmetic is model | plan-occupations "5zorro's zero-food world" |
| Two nets vs one brain: most of the two-net pool's lead is protection (the frozen forager keeps its skills), not new learning by the worker net | finding (O3b) | plan-occupations O3, "Most of the lead is protection, not new learning" |
| Sandboxing at the post cuts collapses several times over for those who do it (2D x0.6: hand-built sandboxers 1.68 vs 9.32 per 1,000 founder-ticks for the others) | finding | plan-occupations O5 "O5b" |
| Costly presses: jobs hold up to `sandbox_effort` 0.5 and fall by 1.0 (a threshold between) | finding | plan-memory-reaction MR3 "Smaller effort" |
| On the three-task world a hand-built script does 0.945 of its countdowns and 0.730 of its count-ups; untrained brains 0.121 and 0.006 | finding | plan-occupations O5 "O5s3" |
| A far-from-post pain of 0.02 halves one-way walking off shift (0.90 -> 0.45) but the freed time goes into the work area as much as into the band round it | hint (one world) | plan-occupations O5 "O5L" "LW6" |
| With the loiter rules on (posts move, no walk-in, far pain), race rounds on the three-task world raise the countdowns done 4x (0.017 -> 0.069, the script 0.60) and move off-shift time from far away into the band (0.27 -> 0.34; the work area unchanged at 0.18), but leave the count-up (0.003) and the filler unlearned and collapses unchanged (11.8 per 1,000). **2D only:** 4D's start hall does no task at all, so 4D gets a countdown gym first (rule R2) | hint (one loop) | plan-occupations "O5s step 4" TL1-TL2; relay item TL |
| Potty pain and race rounds didn't train burying (0.2% of poop actions); knocking out `dig` in the burying brains costs nothing (fed -0.0003, SE 0.0022): not selected for itself | finding | plan-occupations "Potty rounds"; relay items D3, D4 |
| A skill gym trains burying where race rounds couldn't: selecting only the potty weights of the zero-food halls (dig and poop outputs, the "hole here" sense) took the buried share of poops 0 -> 0.81 (2D) and 0.85 (4D) on held-out gym scenarios in 14-15 generations | finding (2D and 4D) | plan-occupations "The potty gym"; `scripts/pg_gym.py`, `runs/relay-PG/gym-{2d,4d}.json` (local) |
| A gym score is gamed by the cheapest route the race world doesn't charge for: buried share alone bred dig spam (refused digs on 43% of 2D race ticks, idle, hunger collapses x2) and small frequent poops (4D: +90% poop events), so race collapses didn't fall (2D 3.69 vs the hall's 3.97, 4D 2.87 vs 2.96) | finding (2D and 4D) | plan-occupations "The potty gym"; `scripts/pg_race_check.py`, `runs/relay-PG/race-{2d,4d}-b.json` (local) |
| Charging the gym for what costs an NPC (10 x unburied poops + refused digs, per NPC-tick) bred brains that collapse like the hand-built digger in 2D (founders 1.89 vs 1.89; hall 3.97) and 6x less than it in 4D (0.092 vs 0.60; hall 2.96), better fed than both, with potty collapses per 1,000 NPC-ticks 0.23 / 0.02 (halls 3.05 / 2.27) | finding (2D and 4D; race world x0.6, 10 brains x 4 scenarios) | plan-occupations "The potty gym", stage 3; `runs/relay-PG/race-clean-2d.json`, `race-clean-4d-r.json` (local) |
| The clean potty brains don't poop less: they leave most of the bowel to the outhouse walk (the fallback that walks an urgent worker to its post's outhouse: no stink, no pain), 82% of bowel emptyings in 4D and 46% in 2D (halls 36% and 14%), and bury most of the rest; their bodies are bigger, not smaller (4D 2.16 vs 1.53). The "buried" share (hole poops / (poops + accidents)) leaves outhouse poops out | finding (2D and 4D; race world x0.6) | `predictions.md` item PG4, BM and OH; `scripts/pg_race_check.py`, `runs/relay-PG/race-clean-{2d,4d}-oh.json` (local) |
| Race rounds keep most of the gym's burying but it slips: from the clean groups, 3 nursery rounds (30 mutations a birth) left the brains arm's buried share at 0.93x (2D, 0.567 -> 0.526) and 0.78x (4D, 0.625 -> 0.487), while the nurseries' own merit (control) lost it faster (2D 0.448, 4D 0.303) and collapsed more (round 3 founders 2D 0.340 vs 0.134, 4D 0.441 vs 0.200); burying stays linked to the race score every round (Spearman buried vs fed 2D +0.26 to +0.37, 4D +0.46 to +0.73), so mutation erodes it faster than one race a round restores it | finding (2D and 4D; 3 rounds; no 3D hall to start from) | plan-occupations "The potty gym" PG4; `predictions.md` item PG4; `runs/relay-PG/clean-loop-{2d,4d}.json` (local) |
| A task gym (only the press output and the task senses' weights selected, `scripts/task_gym.py`) teaches 4D brains the countdown from nothing (Z5's hall 0 -> 0.057 of countdowns in the TL world, 10% of the hand-built script's; founders' collapses 14.2 -> 9.7 per 1,000) but stalls 2D's TL stages near where race rounds left them (0.124 vs TL2's 0.069; collapses 11.8 -> 7.5); the count-up stays unlearned in both (0.004-0.007). The stall is the scenario count, not the frozen moves: once brains differ by less than 4 scenarios' noise (2D at once, 4D near 0.09) a kept brain's training score stops predicting its held-out one (Spearman ~0) and selection picks luck; 16 scenarios restore a climb of ~0.003 a generation in both dimensions (Spearman 0.5), which slows near 0.15 in 2D (0.0012). Letting the move outputs mutate too stopped the climb (2D flat 0.119 vs +0.003; most of a child's changes then hit moves). After 16 generations at 16 scenarios: countdowns in the TL world 2D 0.163 (27% of the script's), 4D 0.063 (11%) | finding (2D and 4D; 3D not checked: TL4) | plan-occupations "O5s step 4" TL3b; `runs/relay-TL/gym-{2d,4d}*.json`, `tl-gym-*.json` (local); predictions.md "item TL step TL3 (continued)" |

## Walls

| Relationship | Label | Evidence |
|---|---|---|
| Warm brains meeting walls for the first time: collapses per 1,000 rise from 0.99 to 8.02 (border) and 11.29 (rooms) | finding (8 entries x 5 seeds) | plan-sidescroller rung 1 "Result (T1a-T1c)" |
| The posts' straight walk caused 81% of the rooms world's extra founder collapses; walking around walls takes rooms 9.46 -> 1.80 and the border 8.01 -> 1.48 per 1,000 founder-ticks (no walls 0.99) | finding | plan-sidescroller rung 1 "The walk goes around walls" |
| Border-trained brains bump walls less with their own moves (rooms 44% fewer, border 16% fewer) but collapse more and breed 2-3x | finding | plan-sidescroller rung 1 "E1" |
| The doorway's width costs nothing; the border costs nearly everything: every width from 15 to 1 costs what the border alone costs (within 14%), and the border ~95x the no-walls rate at x0.2, 11x at x0.35; 88% of border deaths are stink | finding | plan-sidescroller rung 1 "Calibration before step 2" |
| Forager pools meeting rooms (their own world, no posts): founders' collapses per 1,000 founder-ticks rise 0.82 -> 9.37 in 2D, 0.44 -> 9.65 in 3D and 2.50 -> 11.67 in 4D, mostly by stink (2D 97%, 4D 54% of collapses) while eating falls only 5-7%; 17% (2D) and 37% (4D) of moves bump a wall; entries that bump more collapse more (Spearman over 12 entries +0.53 2D, +0.59 4D; in 3D bumping links to fewer births, -0.42, not to collapses, -0.08) | finding (12 entries x 4 seeds x 3,000 ticks) | plan-wall-sense WS2 "Step 0"; `runs/relay-WS/step0-n100-{2d,4d}.log` |
| Forager nurseries on rooms (breeding on, 6 rounds of 20,000 ticks) halve the rooms world's cost with or without the wall sense; with it (`wall_sight=4`) most lineages wire the rays in, and zeroing the founders' rays raises a hall's founders' collapses in 8 of 10 halls in each dimension (2D +4%, 4D +13%) and its bumps (every NPC: 2D +11%, 4D +33%); the sighted arm collapses 0.84x (2D) and 0.89x (4D) the blind arm's (10 halls an arm, each gap ~1.5 se). The halls lose some open-world skill (2D no-walls founders' collapses 0.82 -> 2.26, the 3 halls measured there). 3D check: rooms cost 22x (95% stink); zeroing the rays raises collapses in 5 of 6 halls (+7%) at round 3 | finding (10 lineages an arm, 12 entries x 4 worlds each; paired ablation; 3D 6 lineages) | plan-wall-sense WS2 "Results"; `runs/relay-WS/` (`commands.txt`) |
| On the border, 51% of NPC-ticks are pressed against the wall (15% on the same lines without walls), with twice the stink there; the reading that wrapping direction senses cause it is model, untested | finding; cause model | plan-sidescroller rung 1 "Calibration before step 2"; Shelf WL-a |

## Hunting

| Relationship | Label | Evidence |
|---|---|---|
| Untrained forager brains don't hunt at any hunger: about one kill in 40,000 NPC-ticks, 9 strikes in 10 at nothing, fed to mate under 0.001; flat with twice the prey | finding | plan-hunting HU2 "The hunger ladder" |
| A hunter gym grows hunters from random brains: on prey one creature a cell random brains eat about half their upkeep, and selecting on food eaten (all from kills) passes the upkeep within 2-3 generations a step down to one creature per 16 cells in 2D; at one per 64, moving, 2D's group climbs 0.43 -> 0.62 of its upkeep in 10 generations. Prey per cell understates 4D's prey: a strike reaches the cell and its face neighbours (5 cells in 2D, 9 in 4D) and 4D's hunger is a third of 2D's, so 4D passes every step at once; at 17 creatures (~5x thinner in reach than 2D's step 4) it climbs 0.32 -> 0.51. Strike spam grows as prey thins (refused strikes up to 27x the landed ones), and pricing every strike's effort in the score doesn't cut it (0.87x 2D, 0.74x 4D): a blind strike pays for itself at the world's price (break-even hit rate 2.5% 2D, ~1% 4D; measured 5.3%, 1.2%). Moving prey (every 3 ticks) is capped by the 3-tick action queue: in 2D's step 4 a hunter that knows where every creature is (`scripts/hu4_probe.py`'s oracle) nets 0.82 of its upkeep (4.1x with no queue); the gym's best brains reach 0.36, above a sense-only script's 0.30. In 4D at 17 creatures the oracle nets 0.50, the sense script 0.45, the brains 0.09; at step 4's corrected 87 creatures the oracle nets 1.89x and even striking blind 2.11x: matching prey in reach leaves 4D's steps easy, as its hunger is ~0.36 of 2D's. In the play world (population held at 30 by top-ups) the gym's groups are far better fed than random brains at every prey count (fed to mate at step 4's count 2D 0.27 vs 0.01, 4D 0.69 vs 0.19), and they all but stop choosing to mate (the gym had births off: 0.010 of ready ticks, random brains 0.063); nursery selection: next row. 3D (the cheap check): upkeep 9.8 (near 2D's), steps 1-3 pass in 3, 1 and 1 generations, step 4 (31 creatures) climbs 0.23 -> 0.29 of the upkeep in 4; fed to mate at 31 creatures 0.21 vs random brains' 0.017, at 122 0.73 vs 0.33 | finding (2D and 4D; 3D checked for the gym and the ladder) | plan-hunting HU4 (HU4b, HU4c, HU4d); `runs/relay-HU4/gym-*.json`, `probe-*.json`, `ladder-*.json`, `nursery-*.log` (local) |
| A hunter nursery selects through its hall of fame where the hunters are fed: scored in fresh worlds (held-out seeds), the halls of 20,000-tick nurseries beat their start group by an amount that rises with the start group's fed to mate in those worlds, one curve across 2D and 4D (2D 12 creatures, fed 0.18: no gain; 4D 65, 0.58: collapses -35%; 2D 32, 0.62: -28%; 2D 64, 0.86: -64%; 4D 174, 0.90: -86%, few collapses). At 12 creatures the hall turns over fastest (more collapses, more top-ups) and drifts without gaining: ranking one short life each picks luck, as the gyms' few scenarios did (not measured directly). The nursery's own population understates the gain (2D 32: -15% in-world, -28% fresh). Mating comes back once one line starts: at 64 creatures one 2D nursery of three began to breed, and a second round from its hall chooses mate 10x as often as the gym group (0.10 of ready ticks) and breeds 0.33 per 1,000 NPC-ticks, as much as the forager pools in their own world (0.10-0.23); meeting a ready partner is rare for every pool (4-8% of ready ticks). 4D nurseries don't breed (as 3D and 4D forager nurseries don't) | finding (2D and 4D; 3D not checked: its gym group already matched 2D's in the 3D check, row above) | plan-hunting HU4d; `scripts/hu4_nursery.py`, `scripts/hu4_mate_probe.py`; `runs/relay-HU4/nursery-*`, `ladder-2d-nursery.json`, `ladder-2d-n12.json`, `ladder-4d-nursery.json`, `mate-probe-2d.json` (local) |
| The creature senses cost +51% a tick at 60 NPCs (one NPC at a time in the array engine) | measured | plan-hunting HU2 |

## Prayer

Measured by the prayer gym (`scripts/pr_gym.py`, item PR; numbers per 1,000 NPC-ticks in its 240-tick clonal worlds
with secrets near everyone; "guided" = a secret claimed by an NPC that knew it, from a prayer or a `share`; moves
count a collapse respawn too, up to ~10% of the posts world's moves at hunger x2.0).

| Relationship | Label | Evidence |
|---|---|---|
| The posts-world halls (Z3 2D, Z5 4D) almost never pray (0.3-0.6 answered prayers with piety held full) and barely move (2D 57-84 moves per 1,000 NPC-ticks, from hunger x0.6 to x2.0): the posts world's fallback walk travelled for them. The M2 forager halls walk (2D 450, 4D 513) and pray (8-10 answered) but don't follow the secret (lean, a knower's moves toward its secret over toward plus away, 0.39-0.42: the random-walk null) | finding | plan-prayer-gym step 1; `predictions.md` item PR (PR1-1 to PR1-14) |
| Selecting on guided claims finds praying within ~4 generations (answered 1 -> 12; a cooldown allows 33) but not following where the hall doesn't walk: the posts halls stay at 1.0 (2D) and 0.17 (4D) guided in 20 generations, with move rows mutating or a graded approach score too | finding (2D and 4D) | plan-prayer-gym step 1 (PR1-5 to PR1-11) |
| In a walking hall, 2D selection finds following slowly and passes step 1: held-out guided 1.04 -> 3.14 in 60 generations, 4.29 in 100, then stalls at 4.6-4.8 for 40 (the kept places held by parents scored on the same 4 training seeds); with fresh training seeds each generation it crosses the pass mark 5.0 at 153, confirmed 5.28 (4.57-5.84) on 16 held-out scenarios (`snapshots/pr-step1-f5-2d`; lean 0.35 -> 0.58, against the hall's null 0.39). 4D stays at 0.10-0.33 in 20 generations under every score tried (guided, with or without move rows; approach; and, with every founder told its nearest secret, guided, approach and excess): each graded score opened an escape before a lean. 3D not checked | finding | plan-prayer-gym step 1 (PR1-15 to PR1-39) |
| Without following, 4D hits a secret like a random walk: nearer secrets (30 -> 150) raise the 4D floor 2.7x (0.10 -> 0.28) and 2D's only 1.25x (0.83 -> 1.04), as Pólya's lattice walks predict (the chance of hitting a cell r away falls like r^-2 in 4D and only like 1 / log r in 2D: primary source, the prediction; the ratios are measured); telling every founder a secret lifts the 4D floor only 0.10 -> 0.14. With perfect following 4D claims more than 2D (the script 20.9 vs 4.9) | finding (2D and 4D) | plan-prayer-gym step 1 (PR1-23, PR1-24, PR1-27) |
| A graded "walk toward it" score pays escapes: toward minus away pays standing still, because a random lattice move goes closer with chance n / 2d (n the axes the offset is non-zero on: 1 in 8 in 4D for a target straight along an axis; an axis offset by exactly half an even world counts twice, both ways go closer), so the hall scores -43 to -98 per 1,000 NPC-ticks; selection then stops praying (PR1-21) or stops moving and starves (PR1-28: moves 360 -> 23, collapses 20). The excess score (closer minus the random chance per move) reads the 4D hall at -1 and the script at 516, but selection raised it by walking nearly every tick (moves 466 -> 931, collapses 9) with lean +0.04. Measured with a null that missed the half-world case (+0.05 per move for a random walk in 4D, size 10; ~+26 per 1,000 NPC-ticks at the hall's moves): about 25 of that rise of 60 is the measuring error, so how much "walk more" was selected is open (fresh review F1; fixed in `pr_gym.py` after these runs). Rerun with the fixed null (the hall's floor -27, 2D's -41): guided 0.14 -> 0.56 in 20 generations, excess per knower move -0.023 -> +0.049, moves 433 -> 837, collapses 2.8: following per move improved and walking more multiplied it (a random walk scores 0 however much it walks). A near-only excess (moves within 1-3 steps) opened a fifth escape when the move rows mutated: close to 2-3 steps, then step away rather than claim (lean at 1 step 0.12 -> 0.06, collapses 12) | finding (4D; the nulls in 2D and 4D) | plan-prayer-gym step 1 (PR1-21, PR1-28, PR1-33 to PR1-37, PR1-46, PR1-51, PR1-58 to PR1-61); gotchas "Random walks aren't neutral toward targets" |
| Trained groups follow from afar and not over the last step: lean against its random null by steps to the secret, 2D `f5` 1 step 0.27 / 0.25, 4-5 steps 0.65 / 0.47; 4D `d8s2` 0.11 / 0.12, 0.40 / 0.35. Scripting only the last 2 steps (the brain does the rest) lifts claims 9x in 4D (0.68 -> 6.16; the last 4 steps: 10.1) and 1.4x in 2D (5.1 -> 7.27), as Pólya predicts. In 4D the cause is the axes, not the last step's weakness: each axis's secret-to-move gain is 2D +4.8 / +3.9, 4D +3.2 / -2.06 / -0.53 / -0.02 (one axis followed, axis 1 walked away from, as in the hall's -1.03), so scaling the 4D secret weights 3-10x lowers claims (0.59-0.30) while 2D's x3 raises them (6.55). 3D not checked | finding (2D and 4D) | plan-prayer-gym step 1 (PR1-47, PR1-48, PR1-55 to PR1-57, PR1-62 to PR1-65) |
| Mutating one block a child (one axis's secret column, with or without its move rows, or the prayer rows) doesn't find the missing 4D axes: in 40 generations 0.68 -> 1.16 with the move rows, 0.75 -> 0.88 without; axis 0 rose again (+3.2 -> +5.5-6.5) and axes 1-3 stayed at -1.5 to +0.5. (The first block runs were confounded, each parent getting one block only, and are void: fresh review F1.) 2D not run (it passed) | finding (4D only: 2D needed no fix) | plan-prayer-gym step 1 (PR1-68 to PR1-74); Shelf card PR-a |
| Worship first (step 2, 2D): the step-1 group claims nothing with piety from 0 (worships 0.7, prayer spam 222 ignored per 1,000), the script 6.56 (2 shrines; 8 shrines 4.65, held down by the brains' spam). Selection raises worship fast (kept 1.6 -> 14.8 in 40 generations) but claims slowly (0.00 -> 0.43, pass mark 3.3): the spam restarts the cooldown and is priced only slowly (ignored 607 -> 251), and 13 worships per 1,000 NPC-ticks fund ~2 answers (10 worships before the first, 6 after each). 4D waits on card PR-a | finding (2D only: 4D step 1 isn't passed) | plan-prayer-gym step 2 (PR2-1 to PR2-5) |
| Worship first passes in 2D (step 2, leg-20261211-070401): 3.39 claims per 1,000 NPC-ticks on 16 held-out scenarios (3.00-3.71; pass mark 3.3), `snapshots/pr-step2-p4-2d`. Two limits had to go. (1) The walk to a shrine goes through the move outputs: mutating the prayer weights only, claims climb ~0.01 a generation (0.43 -> 1.06 in 100; making one worship enough doubled that, still slow); with the move rows mutating too, 5.7x faster, worships reach ~90 per 1,000 (the script ~110), then flatten near 2.0. (2) The population: 80 brains keeping 20 (instead of 40 keeping 10) took it 1.95 -> 3.3 in 100 generations and improved the last steps (lean one step away 0.22 -> 0.29, against chance 0.25). Spam stopped binding once worship rose (the cooldown eased to 1 adds 13%); crowding (10 founders = 30) and step size (mutation scale 0.3 = 0.15) don't bind. Costs: collapses ~3 per 1,000 (start 1.8; foraging isn't scored in the gym and the move rows were mutated), and claims are barely eaten (0.5% of a claim's food gone 10 ticks later; the script 41%). The pass mark is 88% of a script that can't read the cooldown (3.85). The bigger population doesn't help 4D step 1 (+0.09 in 20 generations) | finding (2D only: 4D step 1 isn't passed, card PR-a) | plan-prayer-gym step 2 (PR2-6 to PR2-28; PR1-75) |
| Prayer doesn't pay at the world's own secret rate (step 3a, 2D, leg-20261211-070401): in clonal forager worlds with one secret per 50 ticks (max 5) and 1,200-tick lives, collapses per 1,000 NPC-ticks are 26.6 for the step-2 group, 4.8 for the step-1 group and 0.71 for the forager hall; a script that prays, worships and claims perfectly raises the hall's to 2.84 (4x), and so does every scripted policy tried: secrets 5-25x denser (3.9-4.3) or prayer only while a nutrient is low (2.3-2.7; the gate may never close, unchecked); the extra collapses aren't yet split by cause. The step-2 pass was bought with foraging (the move rows mutated and the gym scores claims only); within that group, entries that claim more collapse less (Spearman -0.54) | finding (2D only: 4D step 1 isn't passed, card PR-a) | plan-prayer-gym step 3 (PR3-1 to PR3-5) |
| Clones share and lose secrets: 40% of 4D knower-ticks (2D 57%) are on a secret another founder also knows, and non-knowers stumble on known secrets (4D 0.78, 2D 0.99 per 1,000 NPC-ticks) about as often as 4D knowers claim them (0.68; 2D 5.1), near the base rate of stumbles on known secrets (model): in 4D up to half the guided signal goes to neighbours. Common seeds help ranking little (8-scenario reliability 0.585 vs 0.568 without; seed variance 0.007 against 0.092 left over): among the trained 4D group, noise isn't what holds the climb | finding (4D; shares in 2D) | plan-prayer-gym step 1 (PR1-49, PR1-50, PR1-53, PR1-54; the fresh review's U6, U11) |
| In 4D each followed axis pays: a best case following its secret along k of the 4 axes (once those match, the script's eat and pray rules act, then the brain; its prayers are timed and retarget to the nearest secret) claims 1.61, 4.9, 9.17, 20.9 for k = 1-4, against the hall alone's 0.10; so the guided score has stepping stones, yet 4D selection climbs only ~0.01-0.015 a generation: at 150 secrets on 8 fresh scenarios, 0.25 -> 0.52 in 20 generations with mutation scale 0.15, 0.23 -> 0.38 with 0.5 (children beat their parent in 1-3% of cases at 0.5) | finding (4D) | plan-prayer-gym step 1 (PR1-40 to PR1-44; the fresh review's U3, U4, U9) |
| No sense carries the prayer cooldown, and the gym doesn't mutate the weights that write the brain's 2 memory units, so in this gym a brain's prayers are memoryless: a hand-built best case that prays with chance 1/31 a tick still claims 11.8 in 4D (answered 13.6, 87% claimed; the 4D pass mark is 10) and 4.83 on the spamming 2D hall; the 2D gym's answered prayers stay at 11-12 for 150 generations | finding (2D and 4D) | plan-prayer-gym step 1 (PR1-31, PR1-32; the fresh review's U1) |
| A walked prayer pays against hunger: the script's prayer part (which also eats any cell holding half a secret's food or more, so part of the cut may be the eat rule) on the Z3 hall cuts collapses 39% at hunger x1.5 (4.44 -> 2.71) and 35% at x2.0 (7.74 -> 5.07). 2D only: the 4D check waits for step 3's nursery, where the price is measured | finding (2D only) | plan-prayer-gym step 1 (PR1-13) |
| Every prayer restarts the cooldown, so prayer spam blocks answers: the script on the 2D forager hall (64 ignored prayers per 1,000) claims 4.9, on the 4D hall (9 ignored) 20.9 | primary source (the code) for the mechanism; the counts measured; that spam explains the gap is model (untested) | gotchas "Every prayer restarts the prayer cooldown" |

## Engines, speed and the port

| Relationship | Label | Evidence |
|---|---|---|
| float32 with exact transfers and the rounding plug keeps every M2 verdict; drift ~1e-12 at plug ticks | law | plan-gpu-backend "float32 measured" |
| Sweeps meet the 5-minute goal on the CPU: 40 runs x 10,000 ticks ~75 s in 2D, ~3 min in 4D | measured (2026-11-06) | plan-gpu-backend Status |
| The C++ core matches the Python brain: weights and arithmetic bit-exact on two paths; the NumPy path within 4.3e-14 | measured | `core/README.md` |

## Archived plans

5zorro's rule: a plan is deleted once it is finished, and only the working products remain
(`docs/ARCHITECTURE.md`, this file) with pointers to the evidence. The deleted and shrunk
files below are whole in git at commit **75554f6** (2026-12-09). A pointer such as
"plan-m2 R14" or "plan-occupations O5 'O5s3'", in this file, in a script's docstring or in
an older note, means that section of the file at that commit:

| Name in pointers | File | What happened (2026-12-09) | Open it with |
|---|---|---|---|
| plan-m1 | `docs/plan-m1-survival.md` | deleted (M1 done 2026-11-02) | `git show 75554f6:docs/plan-m1-survival.md` |
| plan-m2 | `docs/plan-m2-diet-travel.md` | deleted (M2 passed 2026-11-07; its revisit hints are in ROADMAP M2) | `git show 75554f6:docs/plan-m2-diet-travel.md` |
| plan-m3 | `docs/plan-m3-births.md` | deleted (M3 closed 2026-11-09) | `git show 75554f6:docs/plan-m3-births.md` |
| plan-gpu-backend | `docs/plan-gpu-backend.md` | deleted (G0-G3 done; G4 parked, ROADMAP); the tick rules are in ARCHITECTURE §6 | `git show 75554f6:docs/plan-gpu-backend.md` |
| plan-occupations | `docs/plan-occupations.md` | shrunk to its open work; finished slices (O1-O3, O5a-O5s, LW, item Z, item D, compost holes) removed | `git show 75554f6:docs/plan-occupations.md` |
| plan-memory-reaction | `docs/plan-memory-reaction.md` | shrunk to its open work; MR0-MR2 and G1-G3 removed | `git show 75554f6:docs/plan-memory-reaction.md` |
| research-tuning's table | `docs/research-tuning.md` | its "Relationships we measured" table replaced by this file | `git show 75554f6:docs/research-tuning.md` |
| plan-wall-sense | `docs/plan-wall-sense.md` | deleted 2026-12-11 (WS1, WS2 done; the sense is ARCHITECTURE's "Wall sight" row, the results this file's "Walls") | `git show e1a734c:docs/plan-wall-sense.md` |
| the handoff's history | `handoff.md` | "Status (2026-11-02)" and the old "Where to pick up" entries removed | `git show 75554f6:handoff.md` |

Section names inside a plan (R14, S3b, O5s3, "Item Z" and so on) are its headings or bold
slice names; search for them in the file the command prints. For a shrunk plan, a section that
isn't in today's file is in the 75554f6 version. Pointers to `openitems.md` and to Shelf cards
name the maintainer's private notes, not in the public repository.
