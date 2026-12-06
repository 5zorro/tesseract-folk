# Plan: Reaction queue and memory net (2026-11-10)

5zorro (2026-11-10): "i think the next steps is some kind of expansion of both
the memory stack and the reaction time stack and to see how training uses
these." Then 5zorro's design (same day, replacing the AI-LLM's first draft):
1. "create the reaction time stack (maybe 3 actions). the stack itself from
   last tick is the inputs to this tick"
2. "create a memory net that manages maybe 8 memories in it. it does not have
   to be a stack. It gets all the inputs of the base forager, but it only has
   ... remember in x (overwriting whatever is there) or forget in x or do
   nothing to the memories."
3. "train those up and get a hall of fame."

The memory net is separate because "im afraid of what would happen if we try
to split the 'move and eat and avoid stink' net to also have another axis to
manage inputs" (catastrophic forgetting: teaching a trained net a new job
wrecks old skills; modular nets forget less, Ellefsen, Mouret & Clune 2015,
from memory). The single-brain version is kept as the comparison (MR4).

A research plan, not a milestone. It feeds M4 (trade needs memories of where
and who) and the game layer (the queue is where the LLM pawn or an
occupation takes over; see "The LLM pawn").

## Settled with 5zorro (2026-11-10)
- **Memory writes are chosen by a memory net,** not automatic. Automatic
  writes on each meal would turn every slot over within 8 meals ("very short
  memories which is less than ideal").
- **Think rate: every tick for now.** Slower thinking for far NPCs waits until
  the sim tick's length in game time is known.
- **Numbers:** 3 queued actions and 8 memory slots. 5zorro called them
  arbitrary; the AI-LLM's check:
  - 8 slots is close to the 9 places worth returning to (3 food types x 3
    patches; the rule is enough slots for the distinct targets). Human
    working memory, ~4 items (Cowan 2001), is a different thing: these are
    long-term place memories, and caching birds keep thousands.
  - 3 ticks of delay has no law until a tick has a length in seconds (human
    reaction time ~0.2-0.3 s). Control theory only says the delay must be
    well under the world's response time; crossing a food patch takes ~8
    ticks (radius 4), so 3 is safely under. A delay ladder (MR1) shows the
    curve.
- **Memory net outputs: 17,** not 9: remember in slot x (8), forget slot x
  (8), do nothing (1). Forget lets it clear a patch found empty.
- **Scoring:** M2's top-up worlds first (no boom and bust), births worlds
  second. 2D and 4D first, 3D later.

## Design
**One NPC = one genome with two nets:** the forager (today's brain, with more
inputs) and the memory net. Both are inherited, mutated and crossed over
together; a hall-of-fame entry holds both. They have to evolve together: a
memory net is useless until the forager reads memories, and the other way
round.

**Reaction queue (`Config.reaction_queue` Q, 0 = off, LEGACY 0):**
- A ring of Q pending actions per NPC. Each tick the forager decides an
  action and appends it; the oldest one resolves. So an action takes effect Q
  ticks after it was chosen, on senses Q ticks stale.
- **The forager senses the queue** (5zorro: "the stack itself from last tick
  is the inputs to this tick"): one-hots of the Q pending actions. Biology
  calls this an efference copy (a copy of the motor command, used to predict
  its effect); control theory's Smith predictor (1957) is the same fix for
  dead time. Both from memory.
- A newborn's queue is all "stay". Saved in snapshots. No mass.
- Q = 0 is today's rule exactly (fingerprints unchanged).

**Memory slots (`Config.memory_slots` K, 0 = off, LEGACY 0):**
- Stored per slot: position, tick, and the food amounts there (one per food
  type). Empty or full. Saved in snapshots; no mass.
- **The forager reads them** (it has to, or memories are useless): per slot,
  filled (0/1), direction (`wrapped_delta / half`), freshness
  `exp(-age / memory_tau)`, and the remembered food amounts. 2D: 1+2+1+3 = 7
  per slot; 4D: 9.
- **The memory net writes them.** It gets all of the forager's inputs
  (including the slots and the queue) and picks one of 17 outputs each tick:
  remember here in slot x, forget slot x, or nothing. Its choice resolves at
  once (thinking about memory isn't an action in the world, so no queue).
- **Starting bias:** a random net would write on ~16 of 17 ticks, and every
  slot would hold "here, just now". So a new memory net's "nothing" bias
  starts high enough that writes are ~5% of ticks (`memory_write_bias`).
  Mutation can move it.

**Input sizes** (forager): 2D 47 -> 47 + 3x14 (queue) + 8x7 (slots) = 145;
4D 65 -> 65 + 3x18 + 8x9 = 191. The memory net has the same inputs and 17
outputs. Rule of thumb hidden ~ sqrt(inputs x outputs): ~50-60 for the
forager, so 16 vs 32 hidden is tested (MR2).

**Warm start (Net2Net, Chen et al. 2016, from memory):** the forager starts
from today's hall of fame with zero weights on its new inputs, so it begins
exactly as skilled as now and only learns to use the queue and slots. The
memory net starts random, with the "nothing" bias.

## The LLM pawn (5zorro: a slow model on the player's API key)
5zorro (2026-11-10): an AI model "wants to respond to the inputs, but it is
slow. sometimes taking as many as 12 seconds... The LLM is also better able
to 'see' all the inputs and queue up several hundred queued reactions. Would
that still work with how we are building this? ... it would be cool if it was
compatible from day 1."

**Yes, with three seams built now (cheap) and the model integration later:**
1. **The queue stays Q long; long plans sit above it.** A controller (today's
   `sim.overrides` hook, `sim/controllers.py`) already supplies the action an
   NPC appends each tick instead of its brain. The LLM pawn's 300-step plan
   lives in its controller, which hands over one step per tick; the queue's Q slots
   are still the reflex lag. When the plan runs out before the next reply
   arrives, the controller returns nothing and the NPC's own brain takes
   over: the just-in-time change-out. Built now: a controller may return
   "no action" (falls back to the brain), and may replace the pending queue
   (cancel what the brain queued).
2. **The brain keeps running under a controller.** Its memory net still
   writes, and because the forager senses the queue, a brain taking back
   control sees what was queued for it. Built now: under a controller, the
   forager and memory net still run each tick; only the appended action
   changes.
3. **Replies are inputs, recorded by tick.** A reply that arrives 12 s late
   applies at the next tick boundary, and the tick it applied at is
   recorded, so a replay is exact (rule 7) and snapshots save the pending
   plan. The model call itself stays outside `sim/` (rule 8,
   `docs/SAFETY.md`; the key is never saved).

**Steering by memory, not just actions.** The LLM pawn can also write memory
slots ("there's food at this cell", or later "your post is here, shift in 40
ticks"), and the forager follows memories it was trained to follow. That
steers an NPC without the model choosing every step. Built now: a world-side
`write_memory(npc, slot, pos, food)` that controllers (and later occupations)
can call.

**Settled (5zorro, 2026-11-10): the LLM pawn's main lever is assigning
occupations,** not queuing raw actions. "the llm pawn has most power for
higher level goals when assigning an 'occupation'." An occupation overrides
most of what the forager does: the manager net may switch the forager off and
switch on a net that works through the occupation's sandbox queues while the
NPC is on the clock. Occupations the LLM pawn assigns carry no frazzled
debuff. Raw-action plans (seam 1) stay as the low-level fallback.
What this means for MR1-MR4:
- `write_memory` is the occupation's first interface: a post's location (and
  later its shift time) lands in a memory slot the forager already follows.
- **A switch of the net in charge drains the queue.** The Q actions already
  queued still play out after a switch; that Q-tick window is the natural
  place for the reaction audio and reaction animation 5zorro wants at each
  switch ("the interactions and switches between the neural nets in charge
  are great locations to queue up 'reaction audio' and 'reaction
  animations'").
- **Later (game layer, not MR1-MR4):** the manager net, the occupation duty
  net, the frazzled debuff, and an event emitted on every switch of who is
  in charge (brain, occupation net, LLM pawn, player), which the game turns
  into barks and animations. The examples are in `openitems.md`.

## Measuring (removing the noise)
5zorro (2026-11-09): "If we test, we have to test in a manner that removes the
noise, but that is doable."
- **Paired:** every variant trains on the same nursery seeds and is scored on
  the same world seeds; report each pair's difference and how many pairs
  agree in sign.
- **Metrics:** collapses, diet, food types per life, lowest nutrient,
  approach excess (plan-m2 3c), and speed (us per NPC-tick).
- **Physics tags:** new rules default off; result names carry a tag when one
  is on (`ladder.PHYSICS` pattern).

## Slices
**MR0. Baseline: do brains use today's 2 recurrent units?** Scripts only.
Score trained 2D/4D nursery brains with memory inputs held at 0 vs as trained,
and rank how much each sense group sways the action choice (a "which senses
matter" table). ~10 minutes. Prediction: barely; the senses already point the
way each tick.

**MR0 result (2026-11-10; `scripts/probe_memory.py`, 5 seeds x 10k ticks,
M2 top-up worlds at each dimension's M2 hunger, soil 0.1; `runs/mr0-memory*.txt`,
~7 min).** Paired: memory held at 0 minus trained (seeds agreeing out of 5):
| Nurseries | Collapses | Diet | Food types / life | Lowest nutrient | Births |
|---|---|---|---|---|---|
| 2D n100 | +0.007 (3) | -0.006 (4) | -0.002 (3) | -0.009 (3) | +9 (4) |
| 2D n101 | -0.054 (5) | +0.007 (4) | -0.004 (2) | +0.017 (4) | -53 of 123 (5) |
| 4D M2 n100 | +0.014 (5) | -0.042 (5) | -0.17 (4) | -0.091 (5) | +620 of 254 (5); pop 73 -> 203 |
| 4D M2 n101, n103 | ~0 | -0.006 to -0.008 | -0.02 to -0.03 | ~0 | 0 |
| 4D M2 n102 | ~0 | -0.016 (5) | -0.18 (5) | -0.015 (5) | 0 |
| 4D births n100-103 | +0.001 to +0.011 | -0.001 to -0.010 | -0.03 to +0.05 | ~0 | ~0 of ~1,200 |
- **Used, but little and briefly.** Holding memory at 0 changes foraging by
  less than seed noise in 2D and in 6 of 8 4D nurseries. Two 4D M2 nurseries
  lose ~0.17 food types per life (5/5 and 4/5 seeds). One (n100) uses memory
  to *hold back mating*: cut it and births rise from 254 to ~870 while diet
  and nutrients drop. In 2D n101 it does the opposite (births halve).
- **What memory holds:** mostly a per-NPC set-point (spread between NPCs
  0.19-0.51 vs within an NPC 0.08-0.22, over 30-tick windows) plus a short
  echo of recent senses: within-NPC r 0.3-0.8 at lag 1, ~0.1-0.2 at lag 5,
  gone by 10. Nothing that could hold a place or a heading for long.
- **Senses that sway the choice** (permutation importance, mean change in
  action probabilities): memory ranks 2nd-8th of 20 (0.04-0.16). The
  **shrine sense ranks 1st in 8 of 10 nurseries** (0.10-0.23), then scent
  gradient, body, satiation and moved. Why the shrine matters isn't known:
  a landmark for moving, or just pray/worship near shrines (split the change
  by action to tell; not done).
- **Prediction check:** right for 2D and most of 4D; missed the one 4D
  nursery that uses memory for mating.
- **A probe bug found on the way:** NPC ids repeat across a batch's worlds,
  so following NPCs by id interleaved worlds and faked a 2-tick clock in the
  first readout. Fixed (followed by world and id, with a test); the ablation
  numbers were never affected.
- **Open decision 2 (keep the 2 units?):** ablating them hurts in 2 of 4 4D M2
  nurseries, so by the rule above they stay. The 0/2/8-unit retraining ladder
  was not run: the units hold a few ticks at most, so their count won't change
  the memory net's design. Run it only if 5zorro wants the law.

**MR0b. Clocks and rhythms (5zorro, 2026-11-10).** 5zorro: "humans have a
circadian rhythem, so maybe having a 'rythem' that is a simple modulo 'clock'
in each npc based on tick alone", and "there is two rythems in a human:
circidaian rythem and ultradian rythem. ultradian is like 90 mins".
- **Correction:** the idea first came with a smoke-test finding that the
  2 recurrent units had become a 2-tick clock. That was a probe bug (NPCs
  followed by id, and ids repeat across a batch's worlds, so two worlds'
  values interleaved). Followed correctly, memory decays smoothly (4D: r 0.81
  at lag 1, ~0 by lag 7; 2D slower). No clock evolved. The ideas stand on
  their own merits.
- **Circadian = an outside clock, shared.** Sin and cos of 2pi x tick / day
  (`Config.clock_periods`, empty = off), one phase for the whole world (set by
  the sun). Its job comes with occupations: shifts ("start at hour 9"). Day
  length waits for the sim tick's game-time length (Minecraft's day is
  24,000 game ticks).
- **Ultradian = rhythms the body makes itself.** The ~90-minute
  rest-activity cycle (Kleitman's BRAC; sleep cycles; from memory) comes
  from internal feedback, not a clock. Our NPCs already have such loops:
  hunger, nutrients and the bowel rise and reset, and in 4D the bowel sense
  swings with a period of roughly 15-25 ticks (its correlation turns negative
  by lag 7). The rule-6 way to add one: a *need* (fatigue that builds; rest
  resets it), and the rhythm emerges, rather than a clock input.
- **In net terms: memory on several timescales.** Today's units forget within
  a few ticks. Leaky units with fixed time constants (e.g. 5, 50 and 500
  ticks) give a brain fast and slow memory: the fast ones for steps, the slow
  ones for "where am I in my foraging round". In robots, fast and slow units
  divided the work into motor primitives and their sequencing (Yamashita &
  Tani 2008, multiple-timescale recurrent nets; leaky-integrator nets, Jaeger
  2007; both from memory). A candidate to test against the memory net (MR2).
- **When:** the day clock comes with occupations. Multi-timescale units are
  a cheap MR2 variant (no new action, just different decay per unit).
- **Two systems, not one** (5zorro asked, 2026-11-10): the memory net's
  slots are explicit memories it writes *and* forgets on purpose; nothing
  fades out of a slot (the forager just senses its age). Multi-timescale
  units would be the forager's own recurrent memory, fading at fixed rates
  that nobody manages: a scratchpad that wipes itself, beside a notebook.

**MR1. Reaction queue.** **Engine built 2026-11-10** (both engines;
`tests/test_reaction_queue.py`, 3 `test_engines.py` cases; all six
fingerprints unchanged with the queue off):
- `Config.reaction_queue` Q (0-64; LEGACY 0; structural). `npc.queue` holds the
  pending actions oldest first; each tick the decision is appended and the
  oldest resolves. Newborns start with "stay" queued (so Q needs the stay
  action). Sensed as Q one-hots at the very end of the sense vector.
- **Seams for the LLM pawn, built:** a controller returning None leaves the
  brain's choice; the brain (and its memory) runs under a controller too; a
  controller may rewrite `npc.queue` during decide. Controller actions and
  rewritten queues are range-checked; snapshots check queued actions too.
  Not built (lives with the integration, outside `sim/`): recording replies
  by the tick they apply.
- **Warm start:** `Brain.widen` appends zero-weight inputs; `seed_brains`
  widens a pool brain that lacks exactly the queue's inputs, so pre-MR1
  nurseries seed queued worlds and choose exactly as before.
- **Cost:** +13-16% per tick at Q = 3 (2D 2.44 -> 2.84 ms, 4D 3.04 -> 3.43 ms,
  ~180 NPCs; inputs 2D 47 -> 89, 4D 65 -> 119).
- **Behavior change for controllers:** before MR1, an NPC under a controller
  didn't update its recurrent memory; now it does (seam 2). No fingerprint or
  test depends on it.

Still to do in MR1:
- ~~Build Q in both engines, the queue sense, snapshots, LEGACY, seams;
  tests~~ (above).
- **Delay ladder, running 2026-11-10** (`scripts/mr1_ladder.py`): M2
  nurseries (2D n100/101 at 1x, 4D persist n100-103 at 0.36x), Q = 0, 1, 3, 5,
  each scored *as is* (widened brains, so only the delay differs) and
  *trained* (a 20,000-tick warm-start nursery at that Q; trained at Q = 0 is
  the more-training control), 5 seeds x 10,000 ticks in M2's top-up worlds.
- **Prediction (AI-LLM, written before the results):**
  - As is, Q = 1 costs almost nothing. Q = 3 costs a little: 2D collapses
    up ~20-40%, 4D diet down ~0.02 and food types per life down ~0.1 (4D
    hardly collapses at 0.36x, so diet carries the signal). Q = 5 costs about
    twice Q = 3. No cliff before Q ~ 8 (crossing a food core).
  - Why small: a food core is ~8 cells across and food scent points the same
    way for many ticks, so a stale step is usually still a good step. Eating
    is the risk: an eat queued on a food cell lands after the NPC has moved
    on, unless it stays.
  - Trained (20k ticks) wins back about half the as-is loss at Q = 3,
    mostly by learning to stay on food (more "stay" queued after an eat).

**Delay ladder result (2026-11-10; `runs/mr1-ladder.log`, `.json`; 12 min on
16 cores).** Means over nurseries x 5 seeds; change from Q = 0 (pairs
agreeing in sign):
| Arm, Q | 2D collapses | 2D diet | 2D types | 4D diet | 4D types | 4D lowest nutrient |
|---|---|---|---|---|---|---|
| As is, 0 | 0.41 | 0.960 | 2.98 | 0.834 | 2.74 | 0.895 |
| As is, 1 | -0.035 (7/10) | +0.002 | -0.005 | +0.007 (16/20) | -0.011 | +0.008 |
| As is, 3 | -0.011 (5/10) | -0.002 | -0.003 | +0.005 (13/20) | -0.008 | +0.005 |
| As is, 5 | -0.061 (8/10) | +0.000 | +0.006 | +0.001 | -0.021 | -0.002 |
- **A delay of up to 5 ticks costs nothing measurable** for today's brains:
  every foraging change is within seed noise, and collapses even dip
  slightly in 2D. 4D's approach excess is a hair higher at every Q (15-18 of
  20 pairs). Delay is far below the time to cross a food core (~8 ticks),
  which control theory says is the safe zone; the cliff, if any, is past 5.
- **Prediction missed:** the AI-LLM expected 2D collapses up 20-40% and 4D
  types down ~0.1 at Q = 3. Measured: nothing. Likely reason (not measured):
  the brains' choices change slowly (keep heading up the scent), so an
  action chosen 5 ticks ago is usually still the right one. Checkable as
  how often an NPC's action equals its action Q ticks earlier.
- **Births and population swing, but not with Q.** They come from the two
  breeding nurseries only, and jump between a floor state and a boom state
  (M3's bistability): as-is 4D n100 has 254, 109, 84, 256 births at
  Q = 0, 1, 3, 5; trained 4D n100 at Q = 0 boomed to the cap (1,288 births,
  pop 250, types 2.00) and trained 2D n101 at Q = 3 boomed (652 births,
  collapses 1.33).
- **The trained arm says nothing yet:** each cell is one 20k-tick nursery,
  so one nursery's evolution (a boom) dominates its cell. The non-breeding
  4D nurseries (n101-n103) score the same at every Q, trained or not.
  Separating training from evolution noise needs several nursery seeds per
  cell.
- **For the game:** a reaction lag of 3 (and up to 5) is free, so the queue
  can be the LLM pawn's and the occupations' handoff point, with its Q-tick
  window for barks and animations, at no cost to survival.
- **Next:** no separate long anneal for Q = 3. The warm-started brains
  already play at Q = 3 as well as at 0, so MR2 starts from today's pools
  with the queue on (widened at load).

**MR2. Memory net.** **Engine built 2026-11-10** (both engines;
`tests/test_memory_slots.py`, 3 `test_engines.py` cases; fingerprints
unchanged with slots off):
- `Config.memory_slots` K (0-64, LEGACY 0), `memory_net_hidden` (8),
  `memory_tau` (500 ticks), `memory_write_start` (0.05). Per NPC: `mem_pos`,
  `mem_tick`, `mem_food` (per type, / food_capacity), `mem_filled`; saved and
  checked in snapshots (cells in the world, whole numbers, finite food).
- **One genome, two nets:** `Brain.memory` is the memory net. Mutation,
  crossover, JSON, hall-of-fame entries and pools carry it; the mutation
  count per child covers both nets' weights. A forager's own mutations are
  the same with or without a memory net (its draws come first).
- **Senses** (after the queue, last): per slot, filled, direction
  (`wrapped_delta / half`), freshness `exp(-age / memory_tau)`, remembered
  food. 2D: 7 per slot; 4D: 9.
- **The memory net** sees the forager's full senses and picks one of 2K + 1
  (remember here in slot k, forget slot k, nothing) with its own keyed draw
  (`keyed.MEMORY`), at the action temperature. It acts at once, before any
  controller, so the LLM pawn's `write_memory(npc, slot, pos, food)` wins.
  Counted as `memory_writes` and `memory_forgets` in the stats.
- **Start bias:** the "nothing" bias is set from `memory_write_start` and the
  action temperature. Measured: 0.05 gives writes or forgets on ~10% of
  ticks (the random weights' spread about doubles it), 0.2 gives ~34%.
- **Warm start:** `seed_brains` widens pool brains lacking the queue and/or
  slot inputs, and gives a brain without a memory net a new random one
  (keyed by pool index, so repeatable).
- **Cost:** Q = 3 with K = 8 (8 hidden) is +50-60% per tick over neither:
  2D 2.47 -> 3.90 ms, 4D 3.00 -> 4.55 ms (~180 NPCs). Genome 2D 1,040 ->
  3,929 weights, 4D 1,396 -> 5,101.

**MR2 experiment (run 2026-11-10, `scripts/mr2_experiment.py`, 25 min).** MR1
showed one nursery per cell is swamped by evolution noise, so:
- Two arms, both warm-started from the M2 pools at Q = 3: *control* (K = 0)
  and *memory* (K = 8). Three nursery seeds per pool per arm, paired by
  (pool, seed): 2D 2 pools, 4D 4 pools = 18 pairs.
- Train long enough for a random memory net to matter: 60,000 ticks.
- Score both in M2's top-up worlds (5 seeds x 10k), paired. Usage on the
  memory arm: writes and forgets per 1,000 NPC-ticks, how long a memory
  lives, the follow rate (moves toward a remembered cell holding the needed
  food, against 1 in 2·dims), and the score with slots held empty
  (ablation, like MR0).
- **Ablation is "blind",** not emptied slots: slots are still written, but
  every net reads their senses as zeros. Remembered food cells are food
  patches NPCs head for by scent anyway, so the blind arm's follow excess is
  the baseline and memory minus blind is the real use. Untrained (smoke run,
  4D): +0.029 vs +0.029, difference +0.000.
- Then the ladders: hidden 16 vs 32, K = 4 vs 8.
- **Prediction (AI-LLM, before results):**
  - Writing is free, so nothing selects against churn until memories are
    used: operations stay near the starting ~60-90 per 1,000 NPC-ticks, and
    memories live ~100-200 ticks.
  - Follow excess, memory minus blind: about 0 in 2D (patches are close and
    scent suffices) and small but positive in 4D (+0.01 to +0.03, most
    nurseries positive).
  - Scores: memory vs control within noise in 2D; in 4D at most +0.1 food
    types per life, not consistent across nurseries. 60,000 ticks from a
    random memory net is short for two nets to co-evolve a use.

**MR2 results (2026-11-10).** Read with `--report-only`. Means over pools x
nurseries x scoring seeds; "n/N" is how many paired cells moved in the
majority direction (ties count in neither, which matters in 4D, see below).

| | 2D control | 2D memory | 2D blind | 4D control | 4D memory | 4D blind |
|---|---|---|---|---|---|---|
| collapses | 0.39 | 0.64 (22/30 up) | 0.75 | 0.003 | 0.000 | 0.000 |
| diet | 0.960 | 0.958 | 0.956 | 0.827 | 0.838 (42/60) | 0.839 |
| food types per life | 2.99 | 2.96 | 2.95 | 2.70 | 2.74 (33/60) | 2.75 |
| births | 203 | 260 | 300 | 108 | 39 (13/60) | 39 |
| ops per 1,000 NPC-ticks | | 96 | 95 | | 94 | 87 |
| slots in use / memory age | | 43% / 142 | 44% / 120 | | 45% / 144 | 46% / 141 |
| follow excess | | -0.056 | -0.053 | | +0.030 | +0.030 |

- **The memory isn't used.** Follow excess, memory minus blind: 2D -0.003
  (3/6 nurseries positive), 4D +0.000 (per nursery between -0.004 and
  +0.004). In 4D, zeroing every slot sense changes nothing (blind minus
  memory: births -0.2, food types +0.017). The forager ignores its slots.
- **Writing didn't change:** ~95 ops per 1,000 NPC-ticks, the same as the
  untrained start (~10% of ticks); memories live ~140 ticks, half the slots
  in use. Nothing selected for or against writing.
- **The score gaps are bistability, not memory** (by nursery, not by cell):
  - 4D births 108 -> 39 is one nursery: n100 seed 201's control boomed (1,120
    births, population 250); its memory twin didn't (103). 9 of 12 4D
    nurseries sit at the top-up floor of 30 NPCs with about 0 births in both
    arms. The 13/60 count was ties at 0, not a consistent drop.
  - 2D births swing both ways by nursery (11 -> 645, 531 -> 47); collapses
    follow births (boom and bust), up in 5 of 6 nurseries. Same pattern as
    MR1: 6 nurseries can't separate an arm effect from which state a nursery
    lands in.
  - 4D food types +0.04 and diet +0.01 are within noise, and blind gets them
    too, so they aren't from reading memories.
- **Prediction check:** writing rates and memory ages right (no selection on
  churn); 2D follow about 0, right; 4D follow +0.01 to +0.03, **missed**
  (exactly 0); 4D scores at most +0.1 types and inconsistent, right; 2D
  scores within noise, missed on its face (collapses +0.25) but the
  by-nursery view says it's bistability noise.
- **Side finding:** at Q = 3, 4D pools barely breed in the score worlds (9
  of 12 nurseries ~0 births, held at the top-up floor). Compare M2's 4D
  births before reading 4D results as population results.
- **Reporting gap:** the per-cell sign counts treat seeds of one nursery as
  independent and ties as negative. Report by nursery (n = 6 in 2D, 12 in
  4D) with ties shown.
- **What it means:** 60,000 ticks of co-evolution found no use for a written
  memory where scent already leads to food. Two readings, not yet told
  apart: (a) the worlds give memory no job (patches are within scent range,
  food regrows in place); (b) the search is too slow (a random memory net
  must write useful cells *and* the forager must learn to read them, a
  two-step change with no reward for either half alone). The ladders
  (hidden 16 vs 32, K = 4 vs 8) can't show anything until one of these is
  fixed, so they wait.

- Build slots, the slot senses, the memory net (one genome, two nets:
  mutation, crossover, hall of fame, JSON), `write_memory`, both engines.
- Train: warm-start the MR1 hall of fame, random memory nets, co-evolve.
- Ladders: hidden 16 vs 32; K = 8 vs 4 (is 8 near the law?).
- Usage measures: writes per 1,000 ticks; how long a memory survives; the
  follow rate (share of moves closing distance to a remembered cell holding
  the needed food, against random 1 in 2·dims); the score with slots held
  empty.
- Prediction: writes fall to a few per life, near patch cores; 4D food types
  per life rise; memories live hundreds of ticks.
- Tests: write, forget, overwrite; sense size and contents in 2D/4D; genome
  round trip; old snapshots load with both off; mass unaffected; engines
  match.

**MR3. Hall of fame.** Anneal the winner of MR2 into a saved hall of fame
(2D and 4D), checked against M2's goals, as 5zorro's step 3.

**MR4. One brain vs two** (5zorro's complexity test). The same memory ops as
17 extra outputs of the forager (a second choice head on its hidden layer)
against the separate net. Compare score, how much the old foraging skill
drops while memory is learned, and compute.

**Later:** queues for slower think rates; goal-level model plans; memories
the world writes (occupation posts, shift times, gifts via `share`).

## Known gaps (pre-compaction review, 2026-11-10)
Found while the MR2 experiment ran, so not fixed yet (the run imports `sim/`
and the ladder scripts). Fix after it finishes:
- **Fixed 2026-11-11: each net now has its own budget** (`Brain.memory_rate`;
  fingerprints unchanged). What MR2 ran with:
  **Mutation budget is shared by both nets (confound for MR2).**
  `mutations_per_birth` (30) is spread over the whole genome, so adding a
  memory net cuts the forager's own mutations per child: 4D at Q = 3, the
  control forager (2,260 weights) gets ~30, the memory arm's forager (3,412
  of 5,101 weights) ~20. Both are inside R's 10-100 plateau, so probably
  harmless, but a memory-arm forager evolves a bit slower. Option: a
  separate budget per net (`memory_mutations_per_birth`).
- **`write_memory` is duplicated** in both engines (same body); move it to
  `sim/npc.py` next to `write_slot`.
- **Controllers writing `npc.mem_*` directly aren't checked** (only
  `write_memory` is). Positions aren't used as indices (only through
  `wrapped_delta`), so a bad one gives a wrong sense, not a crash, but a NaN
  `mem_food` would reach the brain. Controllers are trusted code; check after
  `decide` like `check_queue` does if that changes.
- **Untested:** the memory net acting *before* a controller (so the
  controller's `write_memory` wins); a memory net under `memory_net_hidden =
  0` with the queue on in 4D is only covered by the engine cases.
- ~~**Script naming:** `mr2_experiment.py` saves its metadata as `mr1.json`
  (it reuses `mr1_ladder.reusable`); rename to `meta.json` in both.~~ Done
  2026-11-19: all three scripts write `meta.json`; `mr1_ladder.read_meta`
  still reads an old run's `mr1.json`.
- **Probe monkeypatches:** `probe_memory.memory_held_at_zero` (decide_all) and
  `mr2_experiment.slots_blind` (sense_slots) patch `Batch` for a job's life
  and restore it; `slots_blind` calls `sense_layout()` on every sense call
  (probe-only cost). Never import them into a long-lived process.
- **The reference engine's queue** uses `np.append` per NPC per tick (slow,
  but it's only the test oracle).
- **Performance:** Q = 3 with 8 slots is +50-60% per tick, most of it the
  memory net's forward pass on 191 inputs (4D). If it pays, cheaper options:
  the memory net thinks every k ticks, or reads a smaller input set.
- **`memory_write_start` is approximate:** 0.05 gives ~10% writes/forgets
  (random logits' spread); documented in `config.py`.
- **Snapshots:** `snapshots/mr1` (24 warm-start nurseries, 51 MB) aren't
  needed again (results recorded; rerun the script to rebuild);
  `snapshots/mr2` (36) is pending the experiment. Standing rule: keep
  snapshots only if they pass M2.

## After MR2: 5zorro's direction (2026-11-11)

**MR2b, short scent (2026-11-11).** Built: each net has its own mutation
budget (MR2's confound, fixed), and `Config.scent_floor`, the nose's noise
floor: the sensed gradient is (s+ - s-) / (s+ + s- + floor). Before it, the
relative gradient pointed uphill at any distance (only 1e-12 was added), so
raising `scent_decay` alone could never hide a patch.
- **Measured reach (MR2 play worlds, 3,000 ticks, "smelled" = |gradient|
  >= 0.1 on the best axis):** meal-sized food (> a bite) covers 42% of 2D
  cells and 8% of 4D cells; the nearest meal of a type is at most 6 cells
  away (4D median 3).

  | floor | 0 | 0.1 | 0.3 | 1 | 3 | 10 |
  |---|---|---|---|---|---|---|
  | 2D cells smelled | 78% | 76% | 72% | 58% | 30% | 0% |
  | 4D cells smelled | 89% | 79% | 62% | 35% | 9% | 0% |

  The floor is soft: a net can scale up a faded gradient, but it falls off
  exponentially with distance, so that buys a cell or two.
- **Chosen: floor 1.0 in both dims** (4D smells on a third of cells, the
  median 4D NPC is 3 cells from a meal it can't smell; 2D stays mostly
  smelled, a weaker test). Same design as MR2 otherwise (Q = 3, control vs
  memory vs blind, 3 nursery seeds per pool, 60k ticks, 5 x 10k scoring),
  `--set scent_floor=1.0 --out snapshots/mr2b --csv runs/mr2b-experiment.json`.
  Report by nursery, not cell (MR2's lesson).
- **Prediction (AI-LLM, before results):**
  - Both arms forage worse than in MR2 (fewer food types per life, lower
    diet), more in 4D.
  - Use (follow excess, memory minus blind): 2D still about 0. 4D: about a
    60% chance it stays within +-0.005 (the search problem, reading (b),
    is still there); if it isn't, it's positive in at most half the 12
    nurseries, +0.01 to +0.02.
  - Writing stays near the random start (~90-100 per 1,000 NPC-ticks)
    unless memory is used; if used, writes fall and memories live longer.
  - Scores memory vs control: within nursery bistability noise in 2D; in
    4D a small gain only in nurseries that use memory.

**MR2b results (2026-11-11, 26 min;** `scripts/mr2_experiment.py
--report-only --set scent_floor=1.0 --out snapshots/mr2b --csv
runs/mr2b-experiment.json`**).**

| | 2D control | 2D memory | 2D blind | 4D control | 4D memory | 4D blind |
|---|---|---|---|---|---|---|
| diet | 0.955 | 0.956 | 0.957 | 0.833 | 0.837 | 0.841 |
| food types per life | 2.98 | 2.99 | 2.99 | 2.71 | 2.72 | 2.73 |
| births | 329 | 236 | 275 | 59 | 103 | 106 |
| writes + forgets per 1,000 NPC-ticks | | 76 + 57 | 78 + 56 | | 55 + 52 | 49 + 48 |
| follow excess | | -0.071 | -0.074 | | +0.028 | +0.029 |

- **Hiding far scent didn't hurt foraging at all.** Control food types per
  life 2.98 (2D) and 2.71 (4D) vs MR2's 2.99 and 2.70; diet the same. With
  scent smelled on a third of 4D cells, the warm-started foragers (and 60k
  ticks of training) forage as before. So far scent was never what they
  relied on: in worlds this dense (a meal within 6 cells, median 3 in 4D)
  the local food senses and short moves are enough.
- **Memory still unused.** Memory minus blind follow: 4D -0.001 (2 of 12
  nurseries positive, all within +-0.003); 2D +0.003 (5 of 6 positive, but
  +0.002 to +0.014 and one -0.030), too small and mixed to call.
- **Writing:** 4D unchanged (~100 per 1,000). 2D shifted to more writes than
  forgets (76 vs 57; MR2 46 vs 50), the same in blind, so it's from
  training, not from use; its cause is open.
- **Scores:** bistability again. 4D births 59 -> 103 is one nursery (n100
  seed 200's memory twin boomed to 1,090 births; it was the control side in
  MR2); 9 of 12 4D nurseries sit at the floor of 30 with ~0 births. 2D
  births swing both ways by nursery (697 -> 263, 193 -> 347).
- **Prediction check:** "both arms forage worse" **missed** (no change);
  4D use within +-0.005, right (the 60% branch); 2D about 0, right;
  writing near the start, right in 4D, 2D shifted; scores within noise,
  right.
- **What it means:** the short-scent test didn't test memory, because
  scent at range wasn't doing any work. Memory needs food out of reach of
  every sense, which these dense worlds don't have. Next probe (cheap,
  scoring only): score the same trained foragers at floors 0, 1, 3 and 10
  (10 = no scent anywhere) to see whether scent matters at all; if not,
  memory needs sparser food (fewer, richer patches farther apart), not a
  weaker nose.

**Scent probe (2026-11-11, `scripts/scent_floor_probe.py`).** Scoring only:
MR2's control nurseries (Q = 3, no memory, trained with full scent; 6 in 2D,
12 in 4D) scored at scent floors 0, 1, 3 and 10, plus **no scent** (both
scent senses read as zeros: the level here and the gradient; the floor
leaves the level here alone). 3 seeds x 10k ticks each, compared with floor
0 by nursery.
- **Prediction (AI-LLM, before results):** floor 1: no change (MR2b). Floor
  3 and 10: 4D food types per life fall a little (-0.05 to -0.15), 2D about
  unchanged. No scent: 4D falls clearly (-0.2 or more, diet down, most
  nurseries), 2D falls less (patches are 42% of cells; the local food
  senses still work). If no scent hurts 4D but floor 10 doesn't, the level
  here is carrying it.

**Scent probe results (2026-11-11, 12 min;** `--report-only`**).** Change vs
floor 0, mean over nurseries (down/up counts by nursery):

| | 2D types | 2D diet | 4D types | 4D diet | 4D approach+ |
|---|---|---|---|---|---|
| floor 0 | 2.99 | 0.960 | 2.66 | 0.827 | 0.0276 |
| floor 1 | -0.002 (3/2) | +0.005 (1/5) | -0.000 (7/5) | +0.003 (5/7) | +0.0015 (3/9) |
| floor 3 | +0.001 (3/2) | +0.000 (4/2) | +0.019 (5/7) | +0.005 (3/9) | +0.0013 (3/9) |
| floor 10 | -0.001 (4/2) | +0.001 (2/4) | +0.022 (3/9) | +0.006 (3/9) | +0.0019 (1/11) |
| no scent | -0.005 (4/1) | +0.000 (2/4) | +0.019 (8/4) | +0.008 (2/10) | +0.0028 (0/12) |

- **Today's foragers don't use food scent.** Taking it away entirely
  changes nothing in 2D, and in 4D diet and approach get slightly *better*
  (approach excess up in all 12 nurseries, diet in 10). Collapses, births
  and population don't move beyond nursery noise.
- **Prediction check: missed.** the AI-LLM expected no scent to cost 4D -0.2
  food types or more; it gained +0.02.
- **Why (not yet tested):** in these dense worlds (a meal within 6 cells,
  median 3 in 4D; 42% of 2D cells hold one) the local food senses find food
  in a few moves, so a long-range sense adds nothing, and its weights only
  add noise (removing it helps a little). Scent was added in M1 slice 6
  when it helped; the worlds or brains have changed since. Old pools may
  also never have learned it (warm starts carry whatever they had).
- **What it means for memory:** MR2 and MR2b asked memory to beat senses
  that were already enough. Memory (and scent) can only pay where food is
  out of reach of the local senses: sparser, richer patches farther apart.
  That's a world change (5zorro's call), and the M2 diet goals would need
  re-checking in it.

## MR2c: a sparse-food world where information pays (design, 2026-11-11)

**Parked 2026-11-18 (5zorro):** "not all nets need memory ... we are trying
to make a square peg match a round hole" with memory in foraging. The
design stays here for when a sparse world is wanted for its own sake; memory
moves to whichever net's task needs it (openitems, 2026-11-18).
5zorro: "Yes, design it." Not run yet; needs 5zorro's go-ahead.

**Why the M2 worlds give long-range information no job.** A forager with only
local senses roughly random-walks until it lands on a meal. Information
(scent, memory) can only pay when that search is long compared with the
nutrient slack, the ticks from full to empty (1 / nutrient_decay).
Measured with `scripts/sparse_food_layouts.py` (world-only runs to the food
steady state, 3 seeds; total capacity held at the baseline's by raising
`food_capacity`; random walkers from random cells to the nearest meal of a
type, meal = food > a bite):

| dims | radius | patches per type | food_capacity | meal cells | nearest meal p50 / p90 | random walk mean | / slack |
|---|---|---|---|---|---|---|---|
| 2D | 4.0 (M2) | 3 | 2.0 | 63% | 0 / 4 | 17 | 0.05 |
| 2D | 2.0 | 3 | 7.9 | 28% | 3 / 9 | 71 | 0.21 |
| 2D | 2.0 | 1 | 23.6 | 12% | 8 / 17 | 320 | 0.96 |
| 2D | 1.5 | 1 | 42.0 | 7% | 10 / 19 | 497 | 1.49 |
| 4D | 1.23 (M2) | 3 | 2.0 | 7.5% | 3 / 6 | 77 | 0.08 |
| 4D | 0.9 | 3 | 6.9 | 4.1% | 4 / 6 | 116 | 0.13 |
| 4D | 0.9 | 1 | 20.7 | 3.0% | 5 / 9 | 231 | 0.25 |
| 4D | 0.7 | 1 | 56.7 | 1.4% | 6 / 10 | 371 | 0.40 |

(Slack: 2D 333 ticks, 4D 926. Total food at steady state stays ~540-580 in
every layout, so soil doesn't limit the rich cores.)

- **Relationship:** the random search time scales like 1 / meal density
  (times a log factor in 2D, where walks revisit cells): about 5-6 / rho
  in 4D and ~15 (1/rho) ln(1/rho) in 2D for these clustered patches. In
  today's worlds a blind search costs 5-8% of the slack, which is why
  removing scent cost nothing. Information starts to matter somewhere
  around a quarter of the slack and up.
- **Proposed layouts:** 2D radius 2.0, 1 patch per type, food_capacity
  23.6 (search ~ the slack); 4D radius 0.7, 1 patch per type, food_capacity
  56.7 (0.4 of the slack; NPCs eating thin it further). Everything else as
  M2 (hunger, Q = 3, soil diffusion 0.1). No code change: all existing
  settings; mass is untouched (capacity only shapes growth).
- **Guards and side effects:**
  - One patch per type is a fixed map per world. A nursery could hard-code
    "head +x" for its own layout; scoring worlds use other seeds (other
    layouts), so only senses or memory carry over.
  - Crowding: three meeting points per world means poop and stink pile up
    at the patches (M3's boom and bust). Watch collapses by cause.
  - Zones (M2 travel metrics) use `zone_core` x food_capacity, so cores
    shrink to a cell or two; compare travel measures within MR2c only.
  - M2's diet goals and hunger were tuned for the dense worlds; check
    survival before training.
- **Steps (each needs a prediction written first):**
  1. **World check (scoring only, minutes):** today's M2 pools at Q = 3 in
     the proposed worlds: population, births, collapses by cause, diet.
     If they can't hold the top-up floor's food needs, ease hunger first.
  2. **Does information pay? (training):** control nurseries (no memory)
     trained in the sparse worlds, scored with scent and with no scent (the
     scent probe's zeroing). Pass: no scent costs food types or diet in
     most nurseries. If it doesn't, go sparser before testing memory.
  3. **Memory (training):** MR2's arms (control, memory, blind) in the
     sparse worlds with scent off for everyone (zeroed in training and
     scoring, so memory is the only long-range information), compared by
     nursery.
- Memory pays only where senses miss something (partial observability): a
  view cone, short scent, or senses that blink. Not yet chosen.
- World-written memory first candidate: a death mark (a field like the mate
  pheromone, left where an NPC dies) with heritable sensitivity; it means
  something once a danger stays put (territorial beasts). Details in
  openitems.
- Occupations use senses, not memory: frazzled debuff, a smell toward the
  post, and a ticks-until-late sense.
- **Suggested slices (not scheduled unless named):**
  - **MR2b, short scent (chosen 2026-11-11):** rerun MR2 where food scent
    can't be sensed far from patches, after splitting the mutation budget.
    Tests "memory needs hidden information" with the existing memory net.
  - **MR5, death marks:** a world field left where an NPC dies, sensed like
    the mate pheromone, with heritable sensitivity; needs a danger that
    stays put (territorial beasts) to mean "stay away".
  - **Partial senses beyond scent:** a view cone along the last move, or
    senses that blink; each needs retrained pools.
  - **Off-screen "good enough" updates** (5zorro): a per-region aggregate
    stepped every few minutes with keyed randomness; belongs to the game
    layer (openitems, LOD note 2026-11-09 and 2026-11-11), not MR.

## MR3: memory gym (relay item G1, 5zorro 2026-11-30)

**Question (5zorro, card O5r step 0 and card O3c-m):** does short-term memory get used when a
sense requires it? No brain so far has used memory beyond noise (MR0, MR2), and in today's worlds
every cue is sensed every tick, so memory has no job. 5zorro's bet: a series of races (no
nursery rounds) may find it in the existing warm brains. The chime comes first; sight-only food
behind an obstruction is later, not this slice. G1b (card O3c-m's four memory options, raced in
the chime world on two-net NPCs) follows G1a.

**The chime rule** (`sandbox_chime`, `sandbox_chime_delay`; `sim/sandbox.py` "The chime"; off by
default; fingerprints unchanged; `tests/test_sandbox.py`, `tests/test_engines.py` cases "sandbox
chime"). The AI-LLM's choices, within 5zorro's "a chime sounds for one tick and says which
station; nothing marks it after that":
- the station is drawn at random (keyed, purpose CHIME), not alternated as in O5a, so the last
  task says nothing about the next one (with alternation, remembering where one last worked
  would also predict it: a different memory test);
- the chime is two senses, a one-hot of the station, on the chime's tick only, heard by every
  worker of the post wherever it is (like O5a's task senses, which are per post);
- with the chime on, O5a's task senses (open, time left, direction to the station) stay zero;
- the **delay** is the ticks from the chime until the task can be worked; it then stays open
  `sandbox_task_ticks`. A `sandbox` action before that is refused.

**G1a, the gym** (`scripts/g1_gym.py`; its docstring has the method): O5b's world (zero food,
plain wage x0.25, 0.4 a task, hunger x0.3) with the chime; Z3's 2D hall (20 entries), each in a
deaf version and 4 with small random chime weights; delays 1, 2, 4, 8; a task stays workable 4
ticks (`--window`; short, so a worker can't find it by shuttling between the stations); memory
working, then held at its own mean (O3c's clamp). The measure is per worker and chime: stood on
the named station minus stood on the other one, while the task could be worked. Measured only,
never scored: the gym ranks nothing (rule 6). Two choices to know when reading it: shared tasks
stay as built (one task a post, first come first served), which doesn't touch this measure (it
counts where each worker stands, not who works it); and the reaction queue (3 ticks) also carries
a choice made on the chime's tick, so "memory held" doesn't remove every way to hold the chime.

**Transition points** (relay rule 7): T1 the chime rule built and committed; T2 G1a's first race
measured and recorded here; T3 the memory-units arm (2 / 4 / 8) and, if a version shows a lift,
the series of races; T4 G1b.

**Results, G1a's first race (2026-11-30, `runs/relay-G1/gym-2d.json`, 22 min; read with
`python scripts/g1_gym.py --report-only --csv runs/relay-G1/gym-2d.json`).** Measured: small random
chime weights give the warm brains no skill at any delay. Mean lift of a random version over its
own entry's deaf version, delays 1 / 2 / 4 / 8: +0.001 / +0.002 / -0.002 / +0.001 (the 80 random
versions spread 0.007-0.011, about the noise); none above the 2-standard-error bound; the best
version on half of the scenarios falls back on the other half (largest: delay 2, +0.025 -> +0.019
with the deaf version at 0.000, and +0.007 with its memory held). Workers stand on a given station
in ~12% of the worker-events. The deaf floor drifts to +0.011 at delay 8 (not explained; likely
events in one world sharing the same workers). Reading: in a race, this hall wired at random to a
chime has nothing for selection to pick, so "races first" finds nothing here; the item's
fallback is rounds. The memory-units arm (2 / 4 / 8) was not run: with no version above noise
there is nothing for more memory to improve (it waits for a brain with skill). Prediction and
HIT: the private predictions log, "item G1a".

**Results, G1a's fallback rounds (2026-12-01, `runs/relay-G1/rounds-2d.json`, 2 h; the final
brains-arm pool `snapshots/g1-rounds-best-2d` in the gym: `runs/relay-G1/gym-rounds-2d.json`).**
The AI-LLM's settings: `o2_race_loop.py` from Z3's 2D hall in the gym's world (chime delay 2,
window 4; plain wage 1.0, 0.4 a task), 6 rounds, hunger x0.3 -> x0.6 (O5b's ends at this wage,
geometric steps) and mutations 120 -> 30 (Z3's schedule), scored fed + collapses. Measured: no
worker in the final pool worked a single task (0 of 9,600 opened), and its gym skill at delay 2
is -0.001 over its deaf version. The brains arm tracked control in every round (round 5:
collapses 10.66 vs 10.76 per 1,000 ticks, attendance 0.54 vs 0.54) as the hunger ladder raised
collapses 1.5 -> 10.7 and cut attendance 0.80 -> 0.54. Reading (model): pay for a chimed task
needs three changes at once (press `sandbox`, on the named station, after the delay), the start
brains never press `sandbox` (O5b), and nothing pays a part of it, so selection sees nothing.
4D wasn't run (the item says 2D first; with 2D at zero there was nothing for 4D to compare).
G1b (the memory options for card O3c-m) needs a brain that uses memory first; what to do next
is 5zorro's (relay Shelf, card G1-a). Prediction and HIT: the private predictions log, "item
G1a rounds".

**G2a: sandboxing first, task visible (relay item G2, 5zorro 2026-12-01: two stages, "add both"
extra arms; 5zorro doubts the brains can take this selection axis).** Stage 1 of two: race-loop
rounds in the same world as G1a's rounds but without the chime, so O5a's task senses (open, time
left, direction to the station) show the task every tick. Three arms: warm brains (Z3's 2D hall),
random-seed brains, and a control (same world, no race: the loop's control arm, which keeps the
nurseries' own hall-of-fame pick). The AI-LLM's choices:
- the task stays workable `sandbox_task_ticks` = 20 (the default, O5a's), not G1a's 4: with the task
  visible, the short window was only there to stop shuttling between stations, and stage 1 should
  make a first job as easy as the world allows; stage 2 (G2b) sets its own window;
- the random arm is a second loop with `--start random` (`scripts/o2_race_loop.py`): round 0's
  nurseries keep the world's own random founders, and every nursery already tops up from its hall of
  fame below `min_population` (30), as the first nurseries did; it has its own control arm too;
- "jobs done" in a round: the arm's kept pool does at least 5% of the tasks opened in its race worlds
  (`JOBS_DONE`; the bar of G1a rounds' prediction). Task counts are measured, never scored (rule 6):
  the race still scores fed + collapses;
- the item's stop ("jobs done in 2 rounds running, or 6 rounds") is read from the finished runs; both
  loops run the full 6 rounds, so a stop met early only means spare rounds.

Command (both loops, run side by side with `--jobs 8` each):

    python scripts/o2_race_loop.py --dims 2 --food 0 --wage 1.0 --posts 2 --meal-breaks 5 \
        --nurseries 6 --train-ticks 20000 --scenarios 8 --race-ticks 1200 --founders 30 --pool 20 \
        --pairs 8 --score fed+collapses --hunger 0.3 0.345 0.397 0.456 0.524 0.6 \
        --mutations 120 91 69 52 40 30 --rounds 6 \
        --set "wage_rule=pack,eat_pack_action=true,forced_share=0,initial_food_fraction=0,carry_body_ratio=1,post_pain=0.01,unemployment_dole=true,sandbox=true,sandbox_wage=0.4" \
        --start snapshots/z3-best-2d --out snapshots/g2a-warm-2d --csv runs/relay-G2/warm-2d.json
    # random arm: the same with --start random --out snapshots/g2a-random-2d --csv runs/relay-G2/random-2d.json
    python scripts/o2_race_loop.py --report-only --csv runs/relay-G2/warm-2d.json   # the jobs table is near the end

A smoke run (2 nurseries x 3,000 ticks, races of 300 ticks) showed random founders pressing `sandbox`
~540 times per race world, every press refused (off the station or no task open), and no task done.
Prediction: the private predictions log, "item G2a".

**Results, G2a (2026-12-02, `runs/relay-G2/warm-2d.json` and `random-2d.json`, 3 h 20 min side by
side; reports `runs/relay-G2/*-report.txt`).** Measured: random-seed brains find jobs and warm brains
don't. Tasks done / tasks opened in the race worlds of each arm's kept pool, rounds 0-5:

| loop, arm | r0 | r1 | r2 | r3 | r4 | r5 |
|---|---|---|---|---|---|---|
| random, brains (raced) | 0.22 | 0.41 | 0.53 | 0.53 | 0.50 | 0.45 |
| random, halls | 0.29 | 0.30 | 0.12 | 0.08 | 0.02 | 0.04 |
| random, control (no race) | 0.17 | 0.17 | 0.12 | 0.04 | 0.10 | 0.03 |
| warm, brains (raced) | 0.002 | 0.001 | 0.008 | 0.005 | 0.007 | 0.000 |
| warm, control (no race) | 0.000 | 0.001 | 0.001 | 0.001 | 0.002 | 0.004 |

- **How random brains do jobs:** by pressing `sandbox` on most ticks near the post. In round 0, with no
  selection yet, random founders did 17% of the tasks with ~1,800 refused presses per race world; the
  final random pools press ~4,800 times for ~21 tasks done (~230 presses a task). A refused press costs
  nothing (gotchas.md, "A pressed `sandbox` costs nothing"), so this is a cheap route to the pay, not
  skill at going to the open station.
- **Selection saw it:** across the random loop's raced brains, a brain's job share went with its
  fed share (Spearman +0.55 / +0.71 / +0.77 in rounds 0-2), and the raced arm kept and raised the
  share while the unraced control lost it (0.17 -> 0.03) as hunger rose. So the race's score (fed +
  collapses) carries the task pay when enough brains already press.
- **Warm brains stay in their old habit:** Z3's hall started at 2.8 refused presses per world; the
  raced arm explored (176-299 by rounds 3-5) but never passed 2% of tasks. Warm brains attend more
  (round 5: 0.57 vs 0.49) and collapse less (9.8 vs 11.6 per 1,000 ticks) than random ones; neither is
  fed well at hunger x0.6 (the race's fed measure 0.03 warm, 0.04 random).
- **The item's stop** ("jobs done in 2 rounds running") held in the random loop from rounds 0-1; the
  6 rounds ran anyway (both loops were launched for 6). 4D was not run (2D first).
- **G2b's start pool** ("G2a's best pool"): the random loop's brains arm, round 5 kept pool, exported
  to `snapshots/g2a-best-2d` (`--export brains`). The AI-LLM chose round 5 (the last) over round 3
  (0.53 vs 0.45, within the rounds' spread), since it is the one trained at the hardest hunger.
- Reading (model): for the chime, a spamming pool turns "press, on the named station, after the delay"
  into one missing part, where to stand: pressing every tick covers the delay and the press.

**G2b: learned vs scripted memory for the chime (relay item G2b, 5zorro 2026-12-01: "race both").**
Two arms from G2a's best pool (`snapshots/g2a-best-2d`): arm 1, learned memory (the brain's own 2
memory units), with a visible cue faded out over the rounds; arm 2, scripted memory, a per-NPC chime
buffer read as a sense (openitems, "Brainstorm (5zorro, 2026-12-01): memory as anatomy"). The rules
(`sim/sandbox.py` "G2b's two additions", both engines through the shared helpers, off by default,
fingerprints unchanged; tests in `tests/test_sandbox.py` and `tests/test_engines.py` "G2b" cases). The
AI-LLM's choices:
- **the cue** `sandbox_chime_cue` (0-1): with the chime on, the task senses (open, time left,
  direction) at this strength, from the chime's tick to the task's end; 0 is G1's dark task. While the
  task waits out its delay, "time left" reads above 1 (it counts to the end of the workable window);
- **the buffer** `sandbox_chime_memory` (ticks; 0 = none): each NPC holding the post when its chime
  sounds keeps its own (tick heard, station); 2 more senses, the heard station's slot reading
  1 - age / memory (linear fade; 1 on the chime's tick), kept whatever became of the task (an NPC
  without a post senses none of it, as in both engines; posts are never released today); a later chime
  overwrites it; dead and faded entries are dropped once a day; saved in snapshots;
- **the seeding fix** (openitems, review 2026-12-01): `seed_brains` now treats the task, chime and
  buffer senses as separate trailing groups (`sandbox.input_groups`), so a sandbox pool seeds a chime
  world, the new senses at zero weight.

Planned run settings (the AI-LLM's, for T2; changeable before the runs): G1a's chime world (delay 2,
window 4, plain wage 1.0, 0.4 a task), G2a's hunger and mutation schedules (x0.3 -> x0.6, 120 -> 30,
6 rounds, fed + collapses); **both arms get the same cue schedule** 1, 0.5, 0.25, 0, 0, 0 (three rounds
without the cue), so the buffer is the only difference between them; arm 2's buffer lasts 12 ticks
(delay 8 + window 4, the gym's longest, so it never fades before the task ends). Measured per round:
tasks done / opened (the loop's jobs table); then each arm's final pool in the gym at delays 1, 2, 4, 8
(as trained vs deaf, memory working vs held; needs `g1_gym.py` to take the cue and buffer settings).
The question: which arm keeps doing jobs once the cue is gone, and which shows chime skill in the gym.

**Transition points** (relay rule 7): T1 the rules built in both engines, tests and fingerprints
passing, committed; T2 the loop's cue schedule and the gym's settings built, prediction written, both
arms launched; T3 the runs and the gym measured and recorded here.

**Results, G2b (2026-12-02; runs as planned above: `runs/relay-G2/g2b-{learned,buffer}-2d.json`, 3 h 20 min
side by side; final brains-arm pools `snapshots/g2b-{learned,buffer}-best-2d` in the gym,
`runs/relay-G2/gym-{learned,buffer}-2d.json`).** Measured: **neither arm learned the chime.**
- Gym lift (as trained minus deaf, chime and buffer senses zeroed) at delays 1 / 2 / 4 / 8: learned
  +0.001 / +0.003 / +0.000 / -0.000; buffer -0.002 / -0.004 / -0.003 / -0.003. None above 2 standard
  errors, and holding memory changes nothing. The scripted buffer, a sense that points at the named
  station for 12 ticks, was not followed after 6 rounds.
- Kept pool's tasks done / opened, rounds 0-5 (cue 1, 0.5, 0.25, then 0): learned 0.30 / 0.27 / 0.30 /
  0.27 / 0.22 / 0.21; buffer 0.31 / 0.38 / 0.42 / 0.39 / 0.33 / 0.31. The unraced controls: learned
  0.27 -> 0.01, buffer 0.31 -> 0.31. The buffer loop's lead opened in rounds 1-2, while the cue was
  still on, and in its control too, so it isn't chime use (its trained buffer weights do nothing in the
  gym). Reading (model): the two loops' nurseries draw differently (their brains differ in input
  count), and one-station pressing survived in one lineage and not the other; untested: rerun with more
  nursery seeds per arm, where a buffer effect would keep the order and luck would flip it.
- The jobs share falls from G2a's ~0.5 to ~0.3 with random stations and a 4-tick window, as a
  one-station presser would (model).
- Prediction MISS on its jobs-share clause (the core "neither learns" held), the second in a row on
  the item; slow thinking in the private predictions log, "item G2b". What next is 5zorro's (relay
  Shelf card G2-a).

**Check e: where the jobs come from (Shelf card G2-a option e, 5zorro 2026-12-02: "run e"; attended
session; `scripts/g2_jobs_source.py`, `runs/relay-G2/check-e-2d.json`, ~1 min).** Every `sandbox` press
by the three final pools (`g2a-best-2d`, `g2b-learned-best-2d`, `g2b-buffer-best-2d`; 20 brains x 4
clonal worlds each, the gym's world at hunger x0.3, chime delay 2 and window 4; G2a's pool without the
chime and with its 20-tick window) is sorted by where the presser stood. Measured:

| Pool | jobs / opened | presses a job | away from the area | no post | area, off the stations | station, no task | other station | early (chime delay) |
|---|---|---|---|---|---|---|---|---|
| G2a best | 0.50 | 185 | 0.46 | 0.21 | 0.22 | 0.07 | 0.04 | - |
| G2b learned | 0.27 | 538 | 0.39 | 0.43 | 0.13 | 0.04 | 0.01 | 0.005 |
| G2b buffer | 0.32 | 221 | 0.47 | 0.13 | 0.23 | 0.11 | 0.04 | 0.015 |

(Shares of all presses; a job is 0.2-0.5% of presses: G2a 0.54%, learned 0.19%, buffer 0.45%.)
- **Pressing, not parking.** Most presses are made away from the post's area or by NPCs with no post at
  all; 6-18% are made standing on a station (G2a 11%, learned 6%, buffer 18%). The pools press `sandbox`
  nearly everywhere, all the time; the reading (model, untested) is that a refused press costs nothing (gotchas.md, "A pressed `sandbox` costs nothing").
- **But each job-doer works one station:** on average 98-100% of each one's jobs are at its favourite
  station (>= 80% for 94-99% of job-doers), and its station presses are 94% at that station. Jobs are spread over
  many NPCs (the top 10% of job-doers do ~25%), so this is each NPC's own route crossing one station, not
  a few specialists.
- **The far station is favoured** in G2b's pools: station 1 (the area's far corner) gets 78-89% of jobs
  and of station presses (G2a: 57%). Why is untested (model: G2b's random stations and 4-tick window
  favour whatever route lingers in the corner).
- Reading (model): options a-c of card G2-a rested on "parked on one station"; the cheaper reading is
  "press everywhere, wander, and cross one station often". A press cost (option a) targets both, and the
  away and no-post presses (60-80% of all) are the first it would remove.
- Prediction: the private predictions log, "card G2-a option e": the one-station clause held, the
  parking clause missed.

**Option a: effort (Shelf card G2-a, 5zorro 2026-12-02: "yes, build a. Perhaps the action is 'effort'
and effort ticks up hunger for exactly 1 tick? For humans 'effort is adverse'").** Rule `sandbox_effort`
(`sim/config.py`; `sim/sandbox.py` "Effort", in `act`, so both engines share it; off by default,
fingerprints unchanged; tests `test_effort_costs_every_press_done_or_refused` and the engine case
"sandbox effort (G2-a option a), 2d"): every press, done or refused, burns `sandbox_effort` extra ticks
of `nutrient_decay` at once. Nutrients are levels, not mass, so rule 1 is untouched. The AI-LLM's
choices: done presses cost too (effort is the act, not the miss), and the cost scales with the world's
`nutrient_decay`, so the race loop's hunger ladder scales it as well.
- Run (started 2026-12-02, attended): G2a's random loop as above with `sandbox_effort=1.0` added to
  `--set`, `--out snapshots/g2a-effort-random-2d --csv runs/relay-G2/random-effort-2d.json --jobs 12`
  (log `runs/relay-G2/random-effort-2d.log`; G2a's two loops side by side took 3 h 20 min). Then the
  final pool would be checked with `scripts/g2_jobs_source.py`; it wasn't, since it did almost no jobs
  (below). Not exported: `snapshots/g2a-effort-best-2d` holds the trainer's-order pool (next bullet but one),
  so don't export this run there.
  Prediction: the private predictions log, "card G2-a option a" (MISS).
- **Results (2026-12-02, `runs/relay-G2/random-effort-2d-report.txt`): effort from random brains kills the jobs.**
  Kept pool's tasks done / opened, rounds 0-5: raced 0.07 / 0.02 / 0.01 / 0.004 / 0.04 / 0.05 (G2a without
  effort: 0.22 / 0.41 / 0.53 / 0.53 / 0.50 / 0.45); halls up to 0.09 in round 5; control 0.04 / 0.02 / 0.01 / 0.02 /
  0.04 / 0.05. Refused presses per race world fell (1,600 in round 0, 300-1,000 after across the arms; G2a
  1,200-4,600), but jobs fell faster, so presses per job in the races rose (round 5 raced: ~435; G2a's own
  round 5 race: ~225, `runs/relay-G2/random-2d-report.txt`).
- Reading (model): from random brains, pressing is spam before it is skill, so a cost removes pressing itself
  before the right-place, right-time press can form: the needle again. The animal trainer's order is the
  other one: first get the act, then make it cost (G2a's pool already presses), or raise the cost over rounds.
  Untested: G2a's best pool raced with effort on (`--start snapshots/g2a-best-2d`), or effort laddered up.
  The pool was not exported or put through the press check (no jobs to sort).
- **The trainer's order (5zorro 2026-12-04: "yes, run it"; attended):** the same loop from G2a's best
  pool, which already presses and does jobs: `--start snapshots/g2a-best-2d --out
  snapshots/g2a-effort-from-best-2d --csv runs/relay-G2/best-effort-2d.json --jobs 14`, `sandbox_effort=1.0`
  (log `runs/relay-G2/best-effort-2d.log`). Two predictions in the private log ("the trainer's order"): the
  kept pool keeps >= 0.20 of tasks every round; refused presses in round 5 fall under half of round 0's.
  **Results (2026-12-04, `runs/relay-G2/best-effort-2d-report.txt`; final raced pool exported to
  `snapshots/g2a-effort-best-2d` with `o2_race_loop.py --report-only --csv runs/relay-G2/best-effort-2d.json
  --export brains snapshots/g2a-effort-best-2d`, press check `runs/relay-G2/check-e-effort-2d.json`):** jobs survive but shrink.
  Kept pool's tasks done / opened, rounds 0-5: raced 0.42 / 0.46 / 0.36 / 0.35 / 0.29 / 0.19; halls 0.41 / 0.52 /
  0.56 / 0.53 / 0.43 / 0.31; control 0.37 / 0.10 / 0.22 / 0.26 / 0.16 / 0.14 (G2a without effort ended at 0.45 on
  the same ladder). Refused presses per race world, round 0 -> 5: raced 1,997 -> 926, halls -> 1,602; presses
  per job in the races: raced arm 122 / 85 / 85 / 75 / 80 / 114 over rounds 0-5, halls 98-122. In the gym's world the final pool presses ~9x less than G2a's pool for
  ~3x fewer jobs (67 presses a job vs 185), and where it presses is unchanged (on a station 13% vs 11%; away or
  no post 0.58 vs 0.67). Predictions: jobs >= 0.20 every round MISS (0.19 in round 5); presses halved HIT;
  slow thinking in the private log ("the trainer's order"); its check HIT.
- Reading (model): effort turns the press rate down as one knob (where presses land doesn't change), and jobs
  fall with it; the 3x better presses per job in the gym hints at timing (pressing when a task is open, a
  sense visible off the station), not place. Untested: a smaller effort, or effort raised over rounds, and
  whether the halls arm (0.31) is the better start for the chime arms.
- **Smaller effort (5zorro 2026-12-04: "smaller effort first"; attended):** the same loop at
  `sandbox_effort` 0.25 and 0.5, side by side with `--jobs 8` each: `--out
  snapshots/g2a-effort{025,05}-from-best-2d --csv runs/relay-G2/best-effort{025,05}-2d.json` (logs beside
  them). With G2a (0) and the 1.0 run, that gives jobs share against effort size. Predictions in the private
  log ("smaller effort").
  **Results (2026-12-05, reports `runs/relay-G2/best-effort{025,05}-2d-report.txt`), from G2a's pool:**

  | effort | raced kept pool, rounds 0-5 | mean rounds 1-5 | refused presses per race world, mean rounds 1-5 |
  |---|---|---|---|
  | 0.25 | 0.51 / 0.55 / 0.54 / 0.56 / 0.51 / 0.28 | 0.49 | 3,330 |
  | 0.5 | 0.44 / 0.40 / 0.47 / 0.50 / 0.48 / 0.43 | 0.45 | 2,430 |
  | 1.0 | 0.42 / 0.46 / 0.36 / 0.35 / 0.29 / 0.19 | 0.33 | 1,100 |

  (G2a without effort ended at 0.45, but from random brains, so it is not the same start.) Presses fall
  steadily with effort; jobs hold to 0.5 and then fall: **a threshold between 0.5 and 1.0**. Effort 0.5 keeps
  jobs within ~0.04 of 0.25 with ~27% fewer presses. One round alone is a noisy reading (0.25's round 5
  dropped to 0.28 after 0.51-0.56): predictions "smaller effort" A MISS on a single round, ordered on the
  mean; B (0.5 stays >= 0.25 every round) HIT. Pools: `snapshots/g2a-effort{025,05}-from-best-2d`. 0.5's
  final raced pool was exported on 2026-12-05 for the viewer (`view-2d.bat`, problem case 5) to
  `snapshots/g2a-effort05-best-2d`, with `o2_race_loop.py --report-only --csv runs/relay-G2/best-effort05-2d.json
  --out snapshots/g2a-effort05-from-best-2d --export brains snapshots/g2a-effort05-best-2d` (0.25 not exported). **Next (5zorro, Shelf card G2-a,
  2026-12-05):** the scripted chime (G2b's buffer arm) from the effort 0.5 pool, relay item G3.

**G3: the scripted chime where guessing costs (relay item G3, 2026-12-06, leg-20261206-040418).** G2b's
buffer arm already was this script (a per-NPC chime buffer read as a sense, `sandbox_chime_memory = 12`), run
while presses were free. G3 reran it with presses costing: G2b's buffer loop (same chime world, cue schedule 1,
0.5, 0.25, 0, 0, 0, hunger x0.3 -> x0.6, mutations 120 -> 30, 6 rounds) started from the effort-0.5 pool
(`snapshots/g2a-effort05-best-2d`) with `sandbox_effort=0.5` added; the final raced pool
(`snapshots/g3-buffer-best-2d`) in the G1 gym as G2b's, with `sandbox_effort=0.5` in the gym's world too so it
matches training (the AI-LLM's choice). Commands: `runs/relay-G3/commands.txt`; 2 h at `--jobs 14` alone.
- **No chime skill.** Gym lift (as trained minus deaf) at delays 1 / 2 / 4 / 8: -0.005 / -0.002 / -0.003 /
  +0.007 (G2b's buffer: -0.002 / -0.004 / -0.003 / -0.003); 1 of 20 versions above 2 se at delay 2, about
  chance; hits 0.164 vs wrongs 0.158 per worker-event at delay 2 (`runs/relay-G3/gym-buffer-2d.log`).
- Jobs held while the cue faded and fell at the end: raced kept pool's tasks done / opened, rounds 0-5, 0.42 /
  0.39 / 0.39 / 0.36 / 0.31 / 0.19 (halls 0.41 -> 0.14, unraced control 0.30 -> 0.20;
  `runs/relay-G3/g3-buffer-2d.log`).
- Predictions (the private log, "item G3"): no lift at delay 2 HIT; jobs share >= 0.20 on the mean of rounds
  1-5 HIT (0.33).
- Reading (model, untested): a press cost alone doesn't make the chime worth following. Two causes remain on
  the table: about 15 workers share each post's one task (card O5r, measured), so following the chime pays one
  worker in about 15; and with the cue gone the buffer names the station but not its direction. Per-NPC tasks
  (relay item O5s, step 1; plan-occupations slice O5 "O5s") remove the first; the chime in that world is the
  next test the relay proposes (Shelf card G3-a).

## Open decisions (5zorro)
1. ~~LLM pawn plans~~: settled 2026-11-10, occupations (above).
2. ~~Keep today's 2 recurrent units?~~ MR0 (2026-11-10): keep; ablating
   them hurts in 2 of 4 4D M2 nurseries.
