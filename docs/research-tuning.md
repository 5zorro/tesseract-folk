# Research: tuning rules and similar projects (2026-11-04)

5zorro asked whether there's a "golden ratio" that makes tuning easier. There's no
single one, but several well-known results map onto our knobs. Each suggests a
*dimensionless ratio* to hold fixed when the world, the brain or the dimension
changes. None is tested here yet; each is a candidate for a plan slice.

## 1. Mutation: about one mutation per genome per birth (the 1/L rule; measured: loses here)
- Classic genetic-algorithm guideline: per-gene mutation rate ≈ 1/L, where L is
  the genome length, so each child gets about one mutation. Traced to
  Bremermann (1966) and De Jong (1975); Mühlenbein (1992) showed it optimal for
  simple (unimodal) problems; Smith and Fogarty (1996) found it the best fixed
  setting. Limits (Ochoa 2002): scale it with selection pressure, and dynamic
  environments can favor more.
- **Ours:** `mutation_rate` 0.1 is a per-weight chance, so a birth mutates
  ~102 of 1,023 weights (2D, 16 hidden units), ~52 of 519 (8 hidden), ~138 of
  1,379 (4D, 16 hidden). That's **50–140× the rule**; 1/L would be 0.001–0.002.
- **Possible link to slice 3d:** bigger brains did worse at every dimension.
  At a fixed per-weight rate they also get more mutations per child, so
  "bigger is worse" may be "more mutations is worse". Testable: hold mutations
  per birth fixed (rate = k / n_weights) and redo the hidden-size sweep.
- Fits 5zorro's idea of lowering mutation over the nursery (openitems: Evolution),
  and his ancestor-lifespan idea is a form of self-adaptive mutation.

**For real-valued brains like ours (added 2026-11-04).** The 1/L rule comes
from bit-string genomes. Neural-network evolution follows the same idea in a
different form: keep the *total change per child* small and about the same
whatever the genome size.
- Evolution strategies theory: the best step per weight shrinks as 1/n with the
  number of weights n, and the 1/5 rule (§2) tunes it (Beyer; Jägersküpper).
- Deep neuroevolution (Such et al. 2017, Uber): a plain genetic algorithm
  evolved ~4 million weights by adding tiny noise to *every* weight
  (σ ≈ 0.002–0.005), with no crossover.
- NEAT (Stanley and Miikkulainen 2002/2004): 80% of children get their weights
  perturbed; crossover lines genes up by "historical markings" so unrelated
  parents aren't mixed blindly.

**Ours, measured on the ladder nurseries:** an evolved brain's weights are
~0.3 in size (root mean square), and each mutated weight gets noise of 0.3, so
one mutation roughly rewrites a weight. With ~52–102 of them per child, a
child lands **31–35% of the brain's own length** away from its parent (one
mutation: 3–4%). In the nursery nearly every newcomer is a mutated copy of a
hall-of-fame brain (2D: 7 births vs 99 copies in 4,000 ticks; 3D: 0 vs 155),
so mutation is the nursery's only source of variation.

**Measured 2026-11-04 (plan-m2 slice R1):** in our nursery the textbook rule
*loses*. 1 or 3 mutated weights per child gave clearly worse 3D nurseries
(collapses up 60-100%, food types per life down ~20%); 10, 30 and today's
52-102 sit on a plateau within noise. Likely because the nursery is short and
noisy (one life per evaluation), so tiny changes are invisible to selection.
With mutations per child held equal, 16 hidden units were no longer worse
than 8, so the slice 3d "bigger is worse" result was at least partly a
mutation-count effect. Proposed default: 30 per child.

**Measured further (slices R3, R4):** a chosen parent's single-life score is
mostly luck (its near-clones are barely better than average; parent-child
correlation 0.06-0.26), so Rechenberg's success rule can't be applied as-is.
Mutating costs a child little up to ~20 weights, then more. 5zorro's
lineage-adaptive rule (base 30, x1/4 to x4 by the ancestors' collapse rate
relative to the population's) beat a fixed 30 in 3D in 6 of 6 nursery pairs;
base 10 lost to both. It resembles CLONALG's fitness-scaled hypermutation.

**Crossover (the permutation problem).** Mixing two unrelated networks weight
by weight tends to break both: the same job can sit in different hidden units
(Radcliffe 1993; Schaffer et al. 1992 called it "competing conventions"; the reason NEAT has historical markings and Such et al.
skip crossover). Ours is uniform crossover between whoever mates. In the
nurseries, a child of two random NPCs lands 75–83% of a brain's length from
either parent. Births are rare in nurseries, so this matters for play worlds
(where 2D has ~90 births per run), not for training.

## 2. Mutation step size: the 1/5 success rule (or 1/e)
- Rechenberg's rule for evolution strategies: adjust the step size
  (`mutation_scale` here) so that about 1 in 5 mutations is an improvement;
  grow it when more succeed, shrink it when fewer do. For a discrete (1+1)
  evolutionary algorithm, Doerr et al. (2019) proved the optimal success ratio
  is e − 1 to 1, i.e. a 1/e success rate. (Not the 1/e map size 5zorro asked
  about, but a real 1/e in this problem.)
- **Ours:** we never measure how often a child beats its parent. Cheap to add
  (child lifetime or fitness vs parent's), then `mutation_scale` could follow it.

## 3. Dimension: random walks return in 1D and 2D, not in 3D+ (Pólya)
- Pólya's theorem (1921): a random walk on a grid returns to where it started
  with certainty in 1D and 2D, but in 3D and up it has a real chance of never
  coming back.
- **Ours:** in 2D, aimless wandering keeps bumping back into patches, so
  barely-steered brains survive and 2D-tuned numbers "work". In 3D/4D a
  wanderer that leaves a patch may never find it again: foraging has to be
  steered by senses. This matches slice 3e/3f (search times grow with
  dimension, 4D NPCs camp on crumbs).

## 4. Smell reach shrinks with dimension in our code (measured: harmless)
- Our scent spreads by mixing each cell with the mean of its 2 × dims
  neighbors. That's a discrete Laplacian divided by 2 × dims, so the effective
  diffusion per axis is `scent_diffusion / (2 * dims)`. With decay k, a smell
  reaches about λ = √(D / k) cells: **2.7 in 2D, 2.2 in 3D, 1.9 in 4D** (with
  0.3 and 0.01). Signals from a source also thin out faster with distance in
  higher dimensions (they spread over more directions).
- **Measured 2026-11-04** (`scripts/probe_scent.py`, plan-m2 slice R2): the
  lengths hold (2.74 / 2.24 / 1.95), but it doesn't matter. NPCs sense the
  scent difference between neighbors *relative to its sum*, so a faint smell
  points as well as a strong one: stepping toward the strongest smell gets
  closer to that food 92–100% of the time in 2D, 3D and 4D, even 6+ cells away.
  Scaling `scent_diffusion` by dims / 2 changed nothing. Reach becomes a ratio
  to hold only if senses get noise or a detection threshold.

## 4b. Random-walk search time vs dimension (measured 2026-11-05, plan-m2 R6)
- On a grid of N cells, a random walk needs about N^2 steps to find a target in
  1D, N log N in 2D, and N / (target size) in 3D and up (Pólya's transience:
  above 2D, time follows volume). At a fixed width, volume grows as
  width^dims, so search time is exponential in dims with base ~0.7 x width /
  target radius (measured 3.5x at width 10, 4.8x at width 14). There's no
  universal base like 2 or e.
- **Ratio to hold:** walk time to the needed food / hunger clock. Our
  travel-time worlds keep it near 2D's in 3D (97% vs 98% in time), less so in
  4D (84%).

## 5. When to leave a patch: the marginal value theorem (Charnov 1976)
- A forager should leave a patch when its intake rate there drops to the
  average rate for the whole habitat (counting travel). Longer travel means
  staying longer and accepting poorer pickings.
- **Ours:** nibbling crumbs instead of walking to a meal is what the theorem
  predicts when travel looks long or uncertain (4D, slice 3f). For "skip the
  crumb" to pay, a rich patch's intake rate must beat the crumb rate by more
  than the trip costs. Ratio to hold: (meal intake rate − crumb intake rate) ×
  trip time vs. the hunger clock. 5zorro's two eat actions and the meal scent both
  change the meal side of that ratio.

## 6. Search for sparse targets: Lévy flights (contested)
- Viswanathan et al. (1999): when targets are sparse and revisitable, mixing
  many short steps with rare long straight runs (step lengths ~ 1/length²)
  beats a plain random walk. Later work disputes how general this is,
  especially in 2D and up (Palyulin et al. 2014; a 2020 Physical Review Letters
  paper titled "Inverse Square Lévy Walks are not Optimal Search Strategies
  for d≥2").
- **Ours:** informational. If 3D/4D brains evolve "run straight for a while"
  behavior, that's this. Brains can't do it without memory of a heading; the
  memory stack (slice 4a) or recurrent units would allow it.

## Relationships we measured (laws and hints, with evidence)
5zorro's standing priority: relationships and formulas over single results.
"Law" = repeated across dimensions or runs; "hint" = one run or noisy; the
plan section holds the table and the command. CSVs aren't published (`runs/` is
gitignored). The plan tables are the record; to check one, rerun its script.

| Relationship | Status | Evidence |
|---|---|---|
| Search time per extra dimension grows ~0.7 x width / target size | law | plan-m2 R6; section 4b above |
| Ticks for a nursery to reach its knee ~ weights^0.5 (same in 2D and 3D) | law (2 dims, 5 sizes; single points noisy) | plan-m2 R7 "Brain size vs ideal training length"; `long_nursery.py --arms h4..h64` |
| 4D nurseries peak at 50-200k ticks, then decay (16, 32, 64 units; mean of 10 nurseries +0.25 collapses by 350k, ~4 se); a single nursery wanders +-0.3 | law for 4D (3 sizes, 10 seeds) | plan-m2 R7 "4D, 700,000-tick baseline", R10 test 3; `long_nursery.py --nursery-seeds` |
| The decay isn't the nursery rules: checkpoints decay the same under nursery and play rules | finding | plan-m2 R10 test 1; `probe_decay.py rules` |
| Freezing the hall of fame holds the 4D peak (2.1 vs 2.4) but stops evolution | finding | plan-m2 R10 test 2; `probe_decay.py freeze` |
| Squared weight norm = start + mutations/child x scale^2 x generations (neutral drift; 4D r = 1.000 at 3 sizes) | law in 4D; 2D grows at ~half that, 3D near it (hint: harder world, more neutral drift) | plan-m2 R10; `probe_decay.py hof` |
| The hall of fame turns over completely between 4D checkpoints (1.1 lives per entry) | finding | plan-m2 R10 |
| The last fertile hunger falls ~0.6x per dimension (interpolated: 2D 1.0-1.2x, 3D 0.6x, 4D 0.35-0.4x); today's 1x is past it in 3D and 4D | hint (2 seeds) | plan-m2 R11; `scripts/hunger_ladder.py` |
| **Hunger distance:** births stop when the median random walk from one food to another costs ~0.14 of a hunger clock (0.12-0.16 in 2D-4D, both arms), while the fertile hunger itself varies 3x; mate reach doesn't fit (7-15) | hint (3 dims, 2 seeds, scratch brains, a random walker) | plan-m2 R11 "Hunger distance"; `hunger_ladder.py`, `probe_random_walk.py` |
| 4D births are density-limited (30 NPCs in 10,000 cells even at 0.25x hunger) | finding | plan-m2 R11, R9 |
| At equal hunger distance, fertility lines up across dimensions but collapse pressure falls with dimension (scratch 2D 1.5, 3D 0.4, 4D 0.2 at 0.14 clocks) | hint (3 seeds) | plan-m2 R12; `sweep.py` |
| Travel is required in the travel-time worlds: a never-moving NPC collapses 3-15x more than a random wanderer and eats 0.1-0.5 food types per life in 3D/4D | finding | plan-m2 R12; `sweep.py --variant controller=still` |
| Diet diversity needs hunger: lowering hunger to the fertile edge lowers it (3D 0.93 -> 0.85, 4D 0.81 -> 0.75) | hint (2 nurseries x 5 seeds) | plan-m2 R12; `ladder.py --set` |
| 3D diet diversity falls ~0.04 per 0.1x of hunger below 1x (0.93, 0.89, 0.85 at 1x, 0.85x, 0.75x) | hint (3 levels, 2 nurseries x 5 seeds each) | plan-m2 R12 |
| Populations are bistable (Allee effect): 3D worlds at 0.85x either boom to the 250 cap or stay at the 30 floor, none in between | hint (10 worlds) | plan-m2 R12; follows from mate reach ~ N |
| 3D births switch on sharply as hunger drops: ~1x top-ups at 0.95x, ~11x at 0.9x; every M2 goal still met at 0.9x | finding (2 nurseries x 5 seeds per level) | plan-m2 R12; `scripts/hunger_search.py` |
| Hall-of-fame trials lose in 4D at 0.36x hunger: food types 1.75-1.80 vs 2.03 (every trial nursery below every base one), collapses 2x | finding (4 nurseries x 5 seeds per arm, 20k ticks) | plan-m2 R13 |
| Trials halve a nursery's generations at a fixed tick budget (clones take most top-ups) | finding | plan-m2 R13 |
| At 0.36x hunger 4D nurseries barely collapse (0-0.06 per 1,000 ticks, nursery rules): collapse-based merit has no signal there | finding | plan-m2 R13 |
| 4D births are blocked by nutrient pressure, not body burn: with nutrient decay at 1x, births stay ~0 (2-6 vs ~285 top-ups) at body burn 0.25-1x | finding (2 nurseries x 5 seeds per level) | plan-m2 R13; `hunger_search.py --keys metabolism_rate` |
| 4D at 0.36x: training levels off, it doesn't improve to the last tick. Types -> ~2.65 with tau ~93k (plain) or ~165k (arena), 95% there by ~280k / ~490k; same ceiling either way | finding (4 nurseries x 3 seeds, 7 scored rounds to 700k) | plan-m2 R14; `arena.py --start-round 5 --rounds 35` |
| 4D diet tops out at ~0.80-0.86 at 0.36x whatever the training length (goal 0.9) | finding | plan-m2 R14 |
| Brain quality differences in a hall of fame shrink ~100x in the first ~100k ticks (variance 6 -> 0.05) while luck shrinks ~10x: luck's share of one score rises from ~20% to 50-80% | hint (one dimension, 4 nurseries) | plan-m2 R14; `arena.py --measure` |
| After ~60k ticks one untested life is 15-45% quality: 0.8 reliability needs ~5-20 lives alone, or ~2-6 shared scenarios (common random numbers cut the tests 2-4x) | hint | plan-m2 R14 (Spearman-Brown) |
| A hall of fame's own merit ranks brains no better than chance against a shared-scenario race (rank corr. ~0, top-half agreement 42-57%) | finding (every measured round, 1-35) | plan-m2 R14 |
| Race verdicts written into the hall of fame don't last a 20k round: ~1% of kept entries survive to the next race (though the survivors are better); the 5-copies floor drops most of them on luck | finding | plan-m2 R14; `race.json` |
| Taking luck out of selection (races whose picks persist) doesn't raise 4D's food-types ceiling (~2.6-2.65 in all arms); it raises late diet ~0.05 (0.85 vs 0.80; +0.045 +- 0.015 paired by nursery, rescored 2026-11-08), still below 0.9 | finding (4 nurseries per arm, to 700k) | plan-m2 R14 persist arm |
| With persistent champions, the next race's newcomers (mostly their mutated copies) are as good as the champions: the population converges on them | finding | plan-m2 R14 persist arm |
| Mutation size is an inverted U centred on the default (0.3) in 4D at 0.36x: half or double loses ~0.1-0.25 food types; double raises collapses +0.02 per doubling | finding (3 x 3 grid, 4 nurseries per cell, 300k) | plan-m2 R15; `variation_ladder.py` |
| Brain size 8-32 units doesn't change 4D's ceiling at 0.36x (types -0.05 +- 0.05, diet -0.002 +- 0.005 per doubling) | finding | plan-m2 R15 |
| 4D diet (~0.77-0.80) is flat across mutation size, brain size and selection noise: not a training-method limit | finding (R14 + R15) | plan-m2 R15 |
| With 4D's diet goal at 0.8 (moved 2026-11-07), "seeks diet" decides 4D's M2 pass; persistent races pass it every scored round from 300k ticks (rescored 2026-11-08) | finding | plan-m2 R15 "Goal moved" |
| Lineage-adaptive mutation rarely gives its big jumps: in 4D 0% of children reach the 4x cap and ~40% sit at the 1/4 floor (mean 21.5 per child at 0.36x, 13.8 at 1x) | hint (one nursery, 20k ticks) | plan-m2 R15 notes; scratch probe |
| Hunger isn't 4D's M2 lever: food types 1.96 at 1x, 2.11 at 0.36x (goal 2.5) | finding | plan-m2 R12 |
| Diagonal (king) steps cut the food-to-food walk 1.4x / 1.75x / 1.9x in 2D / 3D / 4D (theory for an open grid: 2d/3) | finding (random walker) | plan-m2 R12; `probe_random_walk.py --diagonal` |
| The kids rules (birth weight + child credit) raise births only where births are possible: 2D 12x at 1.25x hunger, 4D 5x at 0.25x; the finish line moves at most one step | hint (2 seeds) | plan-m2 R11 |
| At 0.25x hunger 4D lives are nearly collapse-free (~0.01 per 1,000 ticks) and, with the kids rules, births are most of the replacements (9-12 vs 4-7 top-ups) | finding (scratch brains, 2 seeds) | plan-m2 R11 |
| Stink only matters in crowded 2D: 17-53% of 2D collapses (65-69% for NPCs that never move), 0-2% in 3D/4D | finding (no law yet: candidate reach ~ sqrt(diffusion / decay) ~ 2.4 cells, mean stink ~ NPCs per cell x poop rate / decay; unmeasured) | plan-m2 R12 sanity logs; `runs/hunger-sanity-*.log` |
| Ideal or equilibrium population density | superseded by the measured K below. Seen first: at 0.25x hunger 2D grows to ~0.19 NPCs/cell, 3D hits the 250 cap, 4D stays at the 30 floor (0.003/cell); population x hunger isn't constant | plan-m2 R11, R12 |
| **Stink sets the density ceiling:** K (births - deaths turns negative) is 0.03-0.32 NPCs a cell with stink on, whether food depletes or is refilled; with stink off it is ~3x higher with food depleting (0.18-1.8) and ~30x with food refilled (1.0-5.6) | finding (3D L=10, 4D L=5 stink off / L=7 stink on, 2 nurseries x 3 seeds, K as a range between well-sampled bins) | plan-m3 "What limits each world"; `density_ladder.py --series` |
| **Stink decay is the strongest population lever:** 0.0125 -> 0.2 gives e up to 1.5 (3D L=8 30 -> 259) and stink's share of collapses ~0 in the middle and large tiles (the smallest stay 51-91% stink); stink damage's largest \|e\| is 0.47 | finding (1D-4D, 6 tiles); the hurt-threshold reason is a reading; the extreme values are floor-shaped (plan-m3 caveat) | plan-m3 "Stink decay and idle hunger" |
| **K rises with stink decay about in proportion or faster:** decay 0.025 -> 0.2 (8x) gives K ~10x (3D L=10, 4D L=6) to ~32x (3D L=8); reach-bound tiles (1D, large 2D/3D) never turn negative at any decay | finding (3 seeds, quarter-decade bins) | plan-m3 "K against stink decay" |
| **K rises with the stink threshold too:** 0.25 -> 1.0 (4x) gives K ~5.6x (3D L=10) to ~10x (4D L=6); K ~ threshold x decay holds within a bin in most stink-bound tiles (not 4D L=8) | finding (3 seeds, quarter-decade bins) | plan-m3 "K against the stink threshold" |
| **Enriching food lowers 4D's population (paradox of enrichment):** more growth, patches or soil give a hump, with swings deepening (cv 0.03 -> 1.01) and the mean falling; with stink off the rise is smooth. Stink is a delayed regulator that overshoots | finding (4D L=6-8, growth / patches / soil ladders + stink-off ladder) | plan-m3 "Lever ladder results", "What limits each world" |
| **Big tiles are reach-limited:** past a tile side (1D 1024, 2D 24, 3D 13) worlds starve before breeding even with food 100% full and no stink; as tiles grow, starvation moves from a missing nutrient to no food at all | finding (1D-3D, 2 nurseries x 3 seeds per tile) | plan-m3 "What limits each world" (`baseline-causes`) |
| **An Allee threshold near 0.005-0.01 NPCs a cell:** below it births are 0 and growth is negative in every condition | finding (3D/4D, stink on/off x food depleting/refilled) | same |
| Peak natural growth rises with dimension: 4D 2.0, 3D ~1.1, 2D ~0.7 per 1,000 NPC-ticks (stink off, food refilled) | hint (one tile per dimension, each at its M2 hunger) | same |
| Idle hunger (0.5x-4x) doesn't move population in any dimension (\|e\| <= 0.05): the brains are idle past the grace in <= 1% of NPC-ticks (`probe_idle.py`) | finding (1D-4D, 6 tiles) | plan-m3 "Stink decay and idle hunger" |
| Collapses rise linearly with hunger past the fertile range: ~3.4 per 1x in 2D/3D, ~4.6 in 4D | hint | plan-m2 R11 |
| In 4D, body starvation's share of collapses rises with hunger (19% at 1x, 80% at 6x); 2D/3D stay nutrient starvation | finding | plan-m2 R11 |
| Gives fall ~30x from 0.25x to 1x hunger in 2D; worship ~0 everywhere | finding | plan-m2 R11 |
| Clean lives (0 collapses): 2D 59%, 3D 34%, 4D 0%; lives with a child 11% / 7% / 0% | finding | plan-m2 R11 |
| 4D's peak is 3-6x the 3D knee at similar size: dimension adds its own factor | hint | same two sections |
| The more ticks at full pressure, the better the nursery (thermostat < ramp < fixed) | hint (one budget, 10 runs per row) | plan-m2 R7 anneal and ramp tables |
| Lowering hunger only by nutrient decay doesn't spare 4D bodies (body burn is the other hunger) | finding | plan-m2 R7 anneal design notes |
| Mates within reach ~ 1 - (1 - (1 + 2d) / cells)^(N - 1), about N (1 + 2d) / cells; NPCs sit as if scattered at random | law (matches measured 2D-4D) | plan-m2 R9; `scripts/probe_mating.py` |
| Births are rare in every dimension; most mate attempts come from NPCs too young, thin or unwell | finding | plan-m2 R9 |
| **Replacement:** with lives ending only at old age, a steady population needs ~2 children per life; only sources near 2 (3D n100: 1.9-2.0) hold off the floor | finding (11 sources, 3 seeds) | plan-m3 S1, S1b; `scripts/probe_births.py` |
| A nursery that rewards not collapsing selects mating away where a child costs body: 3 of 4 4D nurseries try to mate 20-60x less than scratch brains | finding (4 nurseries) | plan-m3 S1b |
| Children of more different parents collapse more (within a nursery, far vs near third: 2D 3x, 3D 1.5x) | hint (correlation; causal test is plan-m3 S3 cross entry) | plan-m3 S1b |
| Scoring births in the race (at the breed hunger, common random numbers) restores mating in 4D: ~1,100 births vs ~1 top-up per 10k-tick play world (persist: 22 vs 112), at a cost in food types (2.3 vs 2.67) | finding (4 nurseries per arm) | plan-m3 S3 |
| Crossing-only entry doesn't restore mating; it gives the best 4D foraging so far (types 2.71, diet 0.86) | hint (one run of 4 nurseries) | plan-m3 S3 |
| **Soil mining:** NPCs eat in rich cores and poop everywhere, and food grows only from its own cell's soil, so cores (10% of cells, 57% of food capacity) lose their soil: booming worlds in ~3k ticks, scratch worlds over ~30k. Populations boom to the cap, then starve to the floor | finding (traced worlds; mechanism from the growth rule) | plan-m3 S3 |
| **Soil diffusion ends soil mining:** core soil settles where diffusion inflow balances growth draw; rate 0.03 holds cores at ~0.6 soil / ~0.9 food, 0.1 at ~0.75 / 0.95, more changes little. Poop diffusion alone does nothing (poop lasts ~100 ticks). With fertile cores, 4D at 0.36x feeds more than the 250 cap | measured (4D, births-n101, 3 seeds x 30k) | plan-m3 S3b |
| **Bistable worlds:** with fertile soil, M3 worlds sit on one rail each (cap or floor, cv ~0); hunger switches them (4D births brains: cap up to 0.6x, floor at 1.0x). Only 2D at 0.8x is off both rails, and it cycles (cv ~0.25). Reading: strong Allee effect (sparse NPCs can't find mates) plus a food carrying capacity above the 250 cap | measured (scan of existing brains, 3 seeds x 30k; hypothesis for the cause) | plan-m3 S3c |
| **Carrying capacity and the Allee edge:** with the cap lifted, 4D births worlds settle on births (cv < 0.05) at K ~1,900 / 1,500 / 770 NPCs for 0.5x / 0.6x / 0.75x hunger, held by stink; at 0.85x they fall to the floor instead of settling lower. Lowest steady density ~0.04-0.08 NPCs per cell (2D-4D); M3's 250 cap is 0.025 per cell in the 4D world | measured (4 nurseries x 3 seeds x 30k per level) | plan-m3 S3c |
| **Population scales with cells, not food; small worlds cycle:** 4D size 6/7/8 hold ~84/131/245 NPCs (0.05-0.065 per cell) at 0.6x with ~equal total food, but cycle (cv 0.45-0.95; stink 89-99% of deaths), while size 10 holds 0.15 per cell steadily (40% starvation deaths). Reading: stink is a delayed regulator and causes boom-bust when it regulates alone | measured (4 nurseries x 3 seeds x 30k per cell); the delay is a hypothesis | plan-m3 S3c |
| **Recurrent memory is a short echo plus a set-point:** trained brains' 2 memory units hold a per-NPC offset and an echo of recent senses (r ~0.6 at lag 1, ~0.15 at lag 5, 0 by 10). Holding them at 0 changes foraging less than seed noise in 2D and 6 of 8 4D nurseries; two 4D nurseries lose ~0.17 food types per life; one uses memory to hold back mating. The shrine sense sways actions most (1st in 8 of 10 nurseries) | measured (paired, 5 seeds x 10k per nursery) | plan-memory-reaction MR0 |
| **A reaction delay of up to 5 ticks is free:** today's M2 brains with every action landing Q = 1, 3 or 5 ticks late score the same as Q = 0 within seed noise (2D collapses, diet, food types; 4D diet, food types, lowest nutrient), 2D and 4D. Delay well under the ~8 ticks to cross a food core. Births swing between M3's floor and boom states regardless of Q | measured (paired, 2 + 4 nurseries x 5 seeds x 10k) | plan-memory-reaction MR1 |
| The senses carry enough for the diet goals in 2D-4D (a sense-only forager passes) | finding | plan-m2 R8; `scripts/probe_senses.py` |
| A policy right 30% of the time still passes 4D: the action draw isn't the limit | finding | plan-m2 R8 diagnostic; `probe_senses.py --follow` |
| The forager's move *and* eat rules are products (need x what's there): no linear brain can do it | finding | plan-m2 R8 diagnostic; `scripts/probe_handbrain.py` |
| Collapses vs hidden width at 20k ticks are U-shaped, best at 4 | superseded: a short-budget artifact (4 units plateau, 16+ keep learning) | plan-m2 R7 width sweep, then the 4D nursery-length table |
| Training time vs number of outputs | no law: 2D k ~ 0.5-0.7, 3D k ~ 0-0.1 with dummy outputs, which are cheap | plan-m2 R7 "Outputs vs training time" |
| float32 + exact transfers + plug keep verdicts; drift ~1e-12 at plug ticks | law | docs/plan-gpu-backend.md |
| **Selection follows what an activity passes on:** attendance at work climbs only where attending changes what a life leaves behind. 4D n100: high attenders have 1.7x the offspring, so attendance rises ~+0.06 a generation (15% -> 52-60% in one 60k rung). 2D at wild food x 0.02: attendance predicts neither offspring nor collapses (the top-up score) nor nutrition, and the differential is ~0 | finding (2D: 6 nurseries; 4D: 3 nurseries of one pool) | plan-occupations O2 step 3, rung A and floor probe; `o2_rung_a.py`, `o2_floor.py` |
| **The wage must be a big enough share of a life's food:** halving 2D wild food (x 0.02 -> x 0.01) turned selection on attendance on (differential -0.002 -> +0.015) with no other change: attenders now collapse less within a nursery (rho -0.13) and get 2.3x the top-up copies | finding (6 nurseries x 20k ticks) | plan-occupations O2 ladder; `o2_floor.py --food` |
| More hunger strengthens selection on attendance (+0.02 at x 1.25, +0.04 at x 1.5-2, +0.08 at x 3) but trades births for collapses: births 6% -> 2% -> 0 of new NPCs from x 1.5, collapses ~1.7x per rung | finding (6 nurseries x 20k per rung) | plan-occupations O2 ladder |
| **Hunger and rewards don't trade 1:1 (tested 2026-11-19; 5zorro's normalization idea).** Hypothesis: selection depends on how short of food a life is and the activity's share of its food, with hunger only the denominator, so hunger x k ~ every reward / k. Measured in 2D (k = 1.25, 1.5, 2): cutting wild food and the wage by k is much gentler than hunger x k. Collapses rise ~1.2x per step against 1.7x; the lowest nutrient barely moves (0.33 -> 0.31 against 0.31 -> 0.25); selection on attendance is weaker (+0.013, +0.017, -0.005 against +0.022, +0.043, +0.037). Body mass does the reverse: it falls with rewards (0.80 -> 0.65), not with hunger. Reading: nutrients aren't linear in food (fewer bites lose less to satiation; standing food doesn't shrink in step with growth), while body is the food's mass. So hunger can still be fixed as a body constant (the same in every season and dimension; today 2D `nutrient_decay` 0.003, 4D 0.00108), but each season's rewards must be calibrated against a measured shortfall at that hunger, not set by dividing knobs, with body mass checked separately | finding (6 nurseries x 20k ticks per arm and k); the reading is a hypothesis | plan-occupations O2 "Equivalence"; `o2_floor.py --scale-rewards` |
| **Shortfall: the starving share is the normalizing measure** (2026-11-19, 5zorro: "define shortfall"). The share of a life's ticks with its lowest nutrient under `starving_threshold` puts hunger and reward changes on one line: hunger collapses ~ 27 x starving share - 0.6 per 1,000 ticks (R^2 0.97 over hunger x1-x3 and food x0.02-x0.01; rewards /1.25-/2 land +4% to +18% off it), while the mean lowest nutrient misses by 35-43%. Body shortfall (share of ticks under `min_body_mass`) is a second, separate channel: ~0 under hunger, up to 3.6% as rewards fall, carrying the reward arm's extra collapses. Selection on attendance follows the starving share too (switched on between 4.8% and 6.7%, +0.02 a generation at ~11%), except where body shortfall is high | finding (2D, 6 nurseries x 20k ticks x 9 levels; one brain set) | plan-occupations O2 "Shortfall"; `o2_floor.py` |
| **Work-season shortfall vs wild food (naive M2 reference):** in 2D the starving share rises ~2.2 points per halving of wild food (4.4% at x 0.02, 6.7% at x 0.01, 8.8% at x 0.005) and tops out near 9% because the wage's paid forced half is a floor; below x 0.007 body shortfall takes over (thin 1-2.9%). Naive brains starve ~10% more than trained ones per life (5.3 vs 4.8%, 7.3 vs 6.7%, 12.1 vs 10.9%; slightly different worlds), so attendance barely moves a 2D life's shortfall. 4D at its hunger (0.36x 2D's) never starves at any wild-food level down to x 0.005: the wage alone covers need, so under one hunger the wage needs calibrating in units of need too | finding (2D 2 pools, 4D 4 pools, 3 seeds x 10k per level) | plan-occupations O2 "Calibration"; `o2_calibrate.py` |
| **The starving ceiling looks set by the collapse rule:** a collapse tops nutrients up to `collapse_nutrient_floor` (0.4), so an NPC that never eats is starving at most 25 / (25 + 0.3 / `nutrient_decay`) of the time: 20% in 2D, 8.3% in 4D. The naive pools peak at about half of each (10.0%, 4.5% per life; ratio 2.2 vs 2.4), and past the peak starving falls while thin bodies rise (2D x 0.002: starving 6%, thin 16-25%), so starving share isn't monotone; fed to mate is. Doubling `collapse_age_penalty` (nursery rules) moves starving only 0.1-1.2 points. A halving of wild food is worth 2D 1.65 / 1.26 wage units (starving / fed to mate), 4D 0.55 / 1.05 | finding (grid, 2D 2 pools, 4D 4 pools, 3 seeds x 10k); the collapse-floor cause is a reading from the rules' arithmetic, untested | plan-occupations O2 "Grid results"; `o2_calibrate.py --nursery --grid` |
| **A nursery that jumps holds a consistent hall of fame:** raced on shared scenarios (clonal worlds), a jumper nursery's hall attends 0.22-0.63 with 70-100% of its 20 entries above the group median, against 0.13-0.21 for its siblings and the naive pools: the trait fills the hall, it isn't one lucky life | finding (2D and 4D; 20 entries x 6 scenarios per nursery) | plan-occupations O2 "Race results"; `o2_race.py` |
| **Jumps are rare, so discovery is the bottleneck:** 5 of 18 rung A nurseries raced had jumped (4D first run: all 3 of pool n100, none of 9 others; 2D harder: 2 of 6, one missed by the noisier play scoring); selection keeps a jump once made | hint (two settings, one per dimension) | same |
| **How many shared scenarios a race needs depends on the measure:** brain share of one scenario (r, shared luck cancelled / not): attendance 0.96-0.98 / 0.96-0.97, fed to mate 0.90-0.96 / 0.68-0.95, collapses 0.51-0.69 / 0.37-0.69. For a 0.8-reliable rank: attendance < 1 scenario, fed < 1, collapses ~2-4 (shared). Common random numbers matter most for collapses and fed in 2D (0.37 -> 0.51, 0.68 -> 0.90) | finding (2D 160, 4D 280 brains x 6 scenarios) | same; `arena.components` |
| **The hall of fame's merit doesn't rank attendance:** within nursery, Spearman of an entry's track record with its race attendance runs -0.44 to +0.53 with no consistent sign | finding (18 nurseries + naive) | same |
| **A jumper hall keeps its trait only as long as selection allows it:** run on 60k more ticks, 2D jumper halls turn over fully every 30k and their race attendance erodes (0.61 -> 0.49, 0.31 -> 0.21) in a world where attenders collapse more; 4D jumper halls hold (0.29-0.51) only because the hall stalls (pool n100 at `max_population`, no collapses, 19-20 of 20 entries kept). No sibling jumped later (0 of 7) | finding (12 nurseries, races at +0/+30k/+60k) | plan-occupations O2 "Long-term results"; `o2_longterm.py` |
| **In 4D, the workplace is where they find mates:** in clonal races at x 0.02, wage 2.5, good attenders breed ~200x as often as non-attenders (2.2 vs 0.002-0.011 births per 1,000 founder-ticks), half of the births on shift at the post; their lower fed to mate is body spent on children (births off: 0.59-0.63 -> 0.89-0.90). Soil diffusion off changes nothing in a race | finding (2 jumper vs 2 sibling halls, 10 entries x 6 scenarios) | plan-occupations O2 "Surprise results"; `o2_surprise.py` |
| **In 2D, good attenders eat more yet starve on a nutrient:** attenders eat 25-50% more (wild and wage), are fed to mate more, and still collapse more, 88-98% from nutrient starvation; births off leaves ~95% of the gap; collapses after a birth are rarer than without one. Reading (untested): the post anchors them to its food zone and narrows the diet | finding; the diet reading is untested | same |
| **With luck removed, what attendance pays depends on the world:** brain means over shared scenarios, attendance vs fed to mate 2D harder +0.59, 4D rich (x 0.02, wage 2.5) -0.26; vs collapses 2D +0.40 (attenders collapse more), 4D none (nothing collapses). Causes open; 5zorro's readings: 2D, births at the start of the off-shift stretch drain parent and child before the next shift; 4D, soil diffusion keeps foraging near the posts good | hint (one setting per dimension); causes being tested | same; plan-occupations O2 "Race surprises" |
| **Attending pays and is selected, but doesn't respond:** within nursery at the harder target, high attenders collapse 0.3-0.4 sd less, carry 0.5 sd more body and live longer; the selection differential is positive in every nursery (2D +0.018, 6/6; 4D +0.014, 12/12), yet 60k ticks of rung A training moved attendance ~0, so heritability of attendance looks near 0 as transmitted (mutated copies, untraceable living copies). Read differentials within nursery: pooling mixed in between-nursery differences (2D first floor probe -0.002 pooled vs +0.010 within; 2D ladder levels off at ~+0.04 after hunger x 1.5) | finding (2D 6, 4D 12 nurseries per target, 20k ticks); low heritability is a reading | plan-occupations O2 "Payoff results"; `o2_floor.py --all-4d` |
| **Equal hardness doesn't make selection for attendance:** rung A trained at two calibrated targets (normalized starving / fed to mate 0.25 / 22% and 0.35 / 8%) gave rung A minus control optional attendance 2D -0.048 / +0.001, 4D -0.001 / +0.001; where trained brains attended more than naive, control nurseries (no work) did too. Single nurseries sometimes jump (2D n101 seed 200: 0.535) | finding (2D 6, 4D 12 nurseries per target, 5 seeds x 10k scoring) | plan-occupations O2 "Step 3 results"; `o2_rung_a.py` |
| **Two measures, one grid: a hardness target is reachable in both dimensions on the first try:** solving a 4 x 5 grid (wild food x wage, 3 seeds) for (normalized starving, fed to mate) and running the solved settings landed within 0.035 and 3 points of (0.25, 22%) and (0.35, 8%) in 2D and 4D, with a consistent +0.02-0.03 bias in normalized starving. In 2D the two knobs act nearly as one (only a curve of targets is reachable); 4D reaches an area. Matched on both measures, 2D collapses 6-10x as often as 4D | finding (pools x 6 seeds per target) | plan-occupations O2 "Confirmation results"; `o2_target.py`, `o2_calibrate.py` |
| **Normalized by the never-eater ceiling, peak starving is the same in 2D and 4D:** the collapse floor is part of the ceiling's cause (floor 0.25 / 0.4 / 0.55: 2D 12.8 / 9.9 / 9.4%, 4D 5.7 / 4.5 / 4.2% per life; lowering it matters more than raising it), and starving per life over the never-eater ceiling (counting healing above 0.4) is 0.38 / 0.49 / 0.38 in 2D and 0.38 / 0.54 / 0.39 in 4D. Not a constant fraction across floors, but one scale across dimensions | finding (6 seeds x 2 or 4 pools per cell); the healing term was added after seeing the data | plan-occupations O2 "Collapse-floor results"; `o2_calibrate.py --set collapse_nutrient_floor=F` |
| **A packed wage only helps if it is eaten on shift:** in a 2D pack world (wage into the backpack, one `eat_pack` output), a hand-built worker that eats its pack only off shift collapses 2x as often as in the meal world (2.35 vs 1.20 per 1,000 ticks), while one that also eats it on shift is back to 1.33; the hunger threshold (0.4 vs 0.6) barely matters. A shift (100 ticks) costs ~0.3 of a nutrient, so the shift is where workers go hungry. Old brains pick `eat_pack` for 0.1-0.2% of bites and eat ~4% of bites from the pack in all (any eat action eats from the pack on a bare cell), so in a pack world jumper halls lose 0.07-0.23 race attendance and 4D jumpers' fed edge (0.63-0.75 -> 0.38-0.45) | finding (2 pools x 3 seeds, 2D; races 2D and 4D) | plan-occupations O2 "Pack check results", "Probe results"; `o2_check.py --pack-on-shift --pack-hunger`, `o2_race.py --set` |
| **Learned where it pays, attending carries over:** in the zero-food world (every bite is wage) attendance goes with fed (Spearman +0.84 to +1.00) and race selection raises it (4D 0.10 -> 0.57, 2D 0.22 -> 0.37 over 4 rounds; even nursery selection alone, 4D 0.35). Raced in rung B's world (food and occupations, where attending doesn't pay), those brains attend 3-7x as much as rung B's own best (2D 0.73 vs 0.17, 4D 0.68 vs 0.10) and are as fed (2D 0.450 vs 0.459), giving up only the lower 2D collapses rung B's selection bought (3.2 vs 1.9). Nursery-only (control) brains attend more but forage worse in both worlds | finding (race loop 4 rounds x 3 arms, then head to head, 20 brains x 8 scenarios per pool and world) | plan-occupations "5zorro's zero-food world" loop and head-to-head results; `o2_race_loop.py`, `o2_head_to_head.py` |
| **Satiation caps how fast any eater refills a nutrient:** at most nutrition_per_bite x (profile column sum) x satiation_decay / satiation_gain = 0.15 x 1.1 x 0.01 / 0.35 = 0.0047 a tick (one bite per food type per 35 ticks). 2D's decay 0.003 is under it, but standing still (idle x2.5, 0.0075) is over it, so an idle 2D NPC starves on nutrients however it is fed; 4D (0.00108 / 0.0027) is under both. Holding nutrients costs ~0.011 mass a tick, a body near 1.1 in 2D and 4D | model-generated, consistent with the dole probe (2026-11-26: idle 2D dies gated or not, 2D with idle off and 4D hold) | plan-occupations "The dole fix" |
| **The unemployment wage makes the zero-food world carry itself in 4D:** fed just enough to survive until their first shift tick, newcomers stop starving; the hand-built worker's 4D births rise ~3-6x (to 226-405 per 5k ticks) with no top-ups and the population grows to 56-86, at every carry ratio (0.5-3 x body) and wage (2.5-6). 2D workers breed (23-37) but not enough (top-ups 166-206). With the population no longer starving, crowding at the posts (stink) becomes the worker's main collapse cause. The dole is a large share of 2D's food (it keeps 2D newcomers alive); gating its nutrient trigger on an empty stomach (fifth review's satiation ratchet) changed no 4D cell and 2D births within +-15% | finding (rung B start pools, 3 seeds x 10k, 2 x 3 x 3 grid) | plan-occupations "5zorro's zero-food world", unemployment wage; `o2_zero_food.py` |
| **In a zero-food world the body is the pantry:** with the wage the only food, a hand-built worker (stays the whole shift, eats its pack, signals mate at the post) holds 4D's population on births at every carry ratio (0.5-3 x body) and wage (2.5-6), but 2D at none. 4D's body holds 1 / `metabolism_rate` = 278 ticks of intake, 2D's 100, against a 200-tick off shift and 300 ticks to adulthood (when a post comes); slowing 2D's metabolism to 0.002 brings births (0 -> 18) and 4D's to 0.002 makes births carry it (top-ups 51 -> 10). The pack size matters only where the body can't bridge the gaps. Naive brains feed ~0 there | finding (rung B start pools, 3 seeds x 10k, 2 x 3 x 3 grid + probes) | plan-occupations "5zorro's zero-food world" check results; `o2_zero_food.py` |
| **Whether attending pays decides what race selection does with it:** luck removed (brain means over shared scenarios), attendance goes with more collapses in 2D in both rungs (+0.2 to +0.7), and in rung B's 4D with less fed to mate (-0.26 to -0.77) and more collapses; race selection on fed and collapses then leaves attendance at the start pool's level (rung B brains minus control 2D +0.003, 4D -0.010), while selection on fed alone in rung A raised it where fed went with it (2D +0.06). Without rung A's free forced half, every tick at the post costs forage and pays into a pack brains rarely eat | finding (rung A and B race loops, 4 rounds x 3 arms) | plan-occupations "O2 rung B" results; `o2_race_loop.attending_pays` |
| **A wage brains barely earn is no calibration knob:** rung B's start pool (race-loop brains, whole shift optional) earns only 0.15-0.20 (2D) and 0.10-0.12 (4D) of the wage, whatever the wage (0.5-20), so wild food and wage move normalized starving and fed to mate together along one curve per dimension (2D: 0.25 / 0.36 / 0.45 / 0.50 with fed 0.41 / 0.26 / 0.10 / 0.07); rung A's harder target (0.35, 8%) is off that curve in both dimensions. Two-measure calibration needs two knobs that move the measures differently | finding (start pool x 3 seeds, 4 x 7 grid, nursery rules) | plan-occupations "O2 rung B" calibration; `o2_calibrate.py --sources`, `o2_target.py` |
| **Race selection on fed to mate works where nursery selection didn't:** three rounds of 6 nurseries x 20k ticks, keeping the 20 best racers by fed to mate, raise raced fed to mate over a nursery-merit control by +0.144 (2D) and +0.074 (4D); attendance follows as far as it goes with fed (2D +0.060, 4D -0.019). In 2D the fed-selected brains collapse 45% more (3.84 vs 2.64 per 1,000 ticks): full bodies, a starving nutrient | finding (backpack world, harder targets, 3 arms x 4 rounds, 8 scenarios) | plan-occupations "O2: race-based selection loop" results; `o2_race_loop.py` |
| **Zero-food-trained attenders keep attending under rung B's selection:** raced 4 rounds in rung B's world (fed + collapses), the brains arm ends above control (2D 0.670 vs 0.465, 4D 0.622 vs 0.580) and attending pays every round (Spearman with fed +0.14 to +0.92), unlike rung B's own loop; without the walk-in (rung C) round 0 attends 0.18 (2D) / 0.32 (4D) less, and selection lifts 4D's brains arm 0.32 -> 0.52 while control falls to 0.21 | finding (race loop, 3 arms x 4 rounds x 8 scenarios per dimension) | plan-occupations "O2: rung B again and rung C" |
| **A crossover child breaks when its parents' weights are far apart, and in 4D it's a threshold (5zorro's similarity factor):** children of parents within relative weight distance 0.8 race like them (4D fed -0.00 to -0.02); beyond 1.0 every 4D child loses (fed -0.49, collapses +1.27); 2D degrades gently (fed -0.03, collapses +0.5 beyond 1.0). Distance, not hall membership, decides it (a mixed-lineage hall holds pairs at 0.84); race selection narrows pools below 0.8 within 3 rounds | finding (160 pairs per dimension) | same; `o2_race_loop.cross_by_distance` |
| **The M2 pools survive today's physics and O2's forager shape:** under soil diffusion 0.1, and again with a 3-tick reaction delay, the `eat_pack` output and carry room 2, every 2D and 4D M2 pool passes every M2 goal over 10k-tick play worlds (diet moves at most 0.02, collapses within 10%); 4D diet stays 0.80-0.86 (n100 at 0.803, on its goal), so soil diffusion doesn't restore the original 0.9. Over 30k-tick runs the measures drift (4D types 2.2-2.4, older physics) | finding (6 pools x 5 seeds, two runs) | plan-occupations "O2: race-based selection loop", "M2 recheck"; `m3_ladder.py`, `m2_verdict.py` |
| **A backpack world doesn't make selection for attendance either:** rung A trained in the pack world at the harder target gave rung A minus control optional attendance 2D -0.023 (3/3), 4D +0.007 (4/8), as in the meal world (+0.001 both); one borderline 2D jumper (+0.10, race 0.28). In 2D, eating the pack on shift goes with attending (any eat takes from the pack at a bare post; Spearman 0.6 over 6 nurseries), and both trained arms eat less of the pack than naive (rung A 1.9%, control 0.9%, naive 3.1% of bites); in 4D pack bites on shift rose 1.8x (0.32 -> 0.56, 9 of 12) | finding (6 + 12 nurseries, 5 seeds x 10k; races 6 scenarios) | plan-occupations O2 "Rung A in the backpack world"; `o2_rung_a.py --set`, `o2_race.py` |
| **Rewards hit a starving ceiling; hunger doesn't:** at fixed hunger and wild food x 0.01, cutting the wage from 2.5 to 0 raises 2D starving from 6.7% to a ceiling of ~9% (reached by wage 0.5; wild food alone also stopped at 8.8%); past it the shortage moves into thin bodies (to 2.5%) and births (none below wage 1.5). Hunger x 1.25 reached 11.5% with thin 0.4%. In 4D the wage moves fed to mate (95% -> 49%), not starving (1.2% at wage 0): rewards act on the breeding channel first there | finding (naive M2 pools, 3 seeds x 10k per wage); the reasons (top-up turnover, bite efficiency) are a reading | plan-occupations O2 "Wage ladder results"; `o2_calibrate.py --wages` |

## Similar projects
- **Polyworld** (Larry Yaeger, 1990s–2010s): agents with vision and
  neural-network brains (Hebbian learning) evolving in an ecology; foraging,
  flocking and attack avoidance emerged; evolution shapes the wiring. The
  closest research ancestor of this project.
- **The Bibites** (indie game, itch.io): evolving creatures with neural-network
  brains, pheromone production and sensing, and visualized brains. The closest
  game-side relative; worth playing to see how they tune food and pheromones.
- **Creatures** (1996): already the inspiration (`docs/DESIGN.md`).
- **EvoJAX** (Google Brain, 2022): neuroevolution with the network, the
  algorithm *and the task* written as array code compiled for GPUs/TPUs; tasks
  that took hours on CPU solve in minutes. It's the model for the batched,
  many-worlds-at-once rewrite in `openitems.md` (Speed). JAX itself doesn't run
  on AMD GPUs under Windows, so the backend would differ.

## Candidate slices from this (for 5zorro)
1. ~~Mutation per genome~~: done 2026-11-04 (slice R1). 1-3 per child loses;
   10-100 is a plateau; proposed default 30 per child.
2. ~~Smell reach per dimension~~: done 2026-11-04 (slice R2). Not the cause;
   no setting added.
3. ~~Success-rate logging~~: done 2026-11-04 (slice R3). Copies beat their
   parents only 8-12% at any count, because a chosen parent's score is mostly
   luck; the 1/5 rule can't be used as-is. Led to 5zorro's lineage rule (R4) and
   track record (R5).

## Sources
- Such et al., "Deep Neuroevolution: genetic algorithms are a competitive alternative..." (arXiv 1712.06567): https://arxiv.org/pdf/1712.06567
- Stanley and Miikkulainen, NEAT parameters (JAIR 2004 appendix): https://www-ai.cs.tu-dortmund.de/DOKUMENTE/JAIR/volume21/stanley04a-html/node9.html.gz
- Evolution strategy runtime on the sphere, Jägersküpper (GECCO 2005): https://gpbib.pmacs.upenn.edu/gecco2005/docs/p849.pdf
- Ochoa, "Setting the mutation rate: scope and limitations of the 1/L heuristic" (GECCO 2002): https://www.cs.stir.ac.uk/~goc/papers/SettingMutRateGECCO02.pdf
- Doerr et al., "Self-adjusting mutation rates with provably optimal success rules" (arXiv 1902.02588): https://arxiv.org/pdf/1902.02588
- Rechenberg's (1+1)-ES with the 1/5 rule (PyPop7 docs): https://pypop.readthedocs.io/en/latest/es/res.html
- Pólya's random walk theorem (ar5iv 1301.3916): https://ar5iv.arxiv.org/html/1301.3916
- Marginal value theorem: https://en.wikipedia.org/wiki/Marginal_value_theorem
- Lévy flight foraging hypothesis: https://en.wikipedia.org/wiki/L%C3%A9vy_flight_foraging_hypothesis ; Palyulin, Chechkin & Metzler (PNAS 2014): https://www.agnld.uni-potsdam.de/papers/2014_PalCheMe_PNAS111.pdf
- Yaeger et al. 2010, Polyworld network evolution: https://www.shinyverse.org/larryy/YaegerEtAl2010_EvolutionarySelectionOfNetworkStructureAndFunction_ALife12.pdf
- The Bibites: https://thebibites.itch.io/the-bibites
- EvoJAX (arXiv 2202.05008): https://arxiv.org/abs/2202.05008v1
