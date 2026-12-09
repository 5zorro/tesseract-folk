# Plan: occupations and a second net switched by the shift (O)

Status: **draft, 2026-11-18.** Nothing built. 5zorro asked for this plan
("yes, write the plan") after the memory work (`plan-memory-reaction.md`)
showed that foraging in today's worlds needs neither memory nor even food
scent.

## Why
5zorro (2026-11-18): "humans have several different nets that are either on
or off depending on the time of day. the foraging brain is not the same as
the 'social complexities' brain. Different ultradian rhythms would
prioritize different nets. not all nets need memory."

The game layer 5zorro has described since 2026-11-03 needs exactly this:
- **Posts must be filled** (a shopkeeper at the shop, a priest at the
  shrine), like Skyrim's choreographed roles.
- **Volunteer first, script as the fallback** (5zorro, 2026-11-03): a forager
  who gets to work on time has a normal shift; one who would be late is
  walked there by the script and arrives **frazzled**.
- **The LLM pawn's main lever is assigning occupations**, with no frazzled
  debuff (2026-11-10), and a manager decides which net is in charge.
  Switches of the net in charge are where barks and reaction animations go.
- **Senses, not memory** (2026-11-11): a smell toward the post and a "ticks
  until late" sense, not a remembered location and time.

Precedent for one net per job, switched by a gate (all from memory): mixtures
of experts (Jacobs, Jordan, Nowlan & Hinton 1991); separate modules stop one
skill overwriting another (Ellefsen, Mouret & Clune 2015); duplicated modules
specialize (Calabretta et al. 2000); the brain's sleep/wake "flip-flop"
switch (Saper et al. 2001); fixed-priority behavior layers (Brooks's
subsumption architecture, 1986).

## Questions this plan answers
1. Can evolution make NPCs punctual when lateness has a real cost, using
   only senses (direction to the post, ticks until the shift)?
2. **One brain or two** (5zorro's MR4 question, now on a real second job):
   the forager with shift inputs added, against a forager plus a worker net
   that the shift switches on. Compare punctuality, foraging (diet,
   collapses), how much the old skill drops while the new one is learned,
   and compute.
3. Does switching nets cost anything (a bad first few ticks after a switch)?
   That window is also where barks and animations play.

## Design (proposed; open points marked)
**The clock.** A day of `day_length` ticks (proposed 300: an NPC lives ~1,500
ticks, so ~5 days a life). The world tick modulo the day is shared time,
5zorro's circadian clock. Later, each NPC can carry its own phase or
ultradian cycles (rest, social); not in the first slices.

**Posts.** A post is a cell with a shift (start tick within the day, length,
proposed a third of a day) and one assigned NPC. Posts are world features
like shrines: placed at world build, saved in snapshots, N-dimensional.
`n_posts` per world (0 = off, the default; fingerprints unchanged).

**Assignment.** At adulthood, an NPC without a post takes a free one
(keyed draw, rule 7). When the holder dies, the post frees up and the next
adult takes it (5zorro's reassignment case). A controller (the LLM pawn) can
assign or move a post at any time; those assignments carry no frazzled
debuff.

**Senses** (one group, after the slots, last; warm starts widen brains):
- on shift now (0/1);
- ticks until the next shift starts, scaled to 0-1 over a day;
- direction to the post (`wrapped_delta / half` per axis) and whether it's
  within reach, like the memory slots' direction;
- frazzled level (0-1).
Open: a real smell field per post (spreads and fades like the pheromone, so
range is limited) or the direct direction above (exact, cheap, any
distance). Proposed: direct first; a smell field only if 5zorro wants posts
that must be found.

**Being on time.** At the shift start, an NPC within reach of its post (its
cell or one step away, the same reach as `share` and mating) is on time. Otherwise the **fallback** takes over:
the code walks it to the post (one step per tick along the shortest wrapped
path; "nets choose, code walks"), its brain's choices are ignored meanwhile,
and it arrives **frazzled**. Rule 6 holds: the script only guarantees the
post is filled; getting there is the brain's choice, and lateness costs.

**Frazzled** (`frazzled_ticks`, `frazzled_*` effects). Proposed effects, all
world rules, none a reward: hunger drains faster (metabolism x 1.5) and the
action draw is noisier (temperature x 2) for `frazzled_ticks` (proposed 100).
Shown to the game as a state for barks and animations.

**On shift.** The NPC must stay within reach of the post until the shift
ends; leaving counts like lateness (the fallback walks it back, frazzled).
What it does there in the first slices: nothing but stay (eat from its hands,
poop if needed). Sandbox duties come later (O5).

**Wages (open, 5zorro decides).** Without a wage, the only cost of lateness
is the frazzled debuff and the lost control. A wage makes work worth
choosing: food paid into the hands at the shift's end for every shift
completed, from a post store filled from soil the way secret caches are
(exact transfers, mass conserved). Proposed: a small wage, so a punctual
worker is a little better fed than a late one. It's a game mechanic for
the job itself, not a reward for an emergent behavior.

**Two nets** (slice O3). The genome gains a worker net (the same shape as the
forager by default) in `Brain`, beside the memory net, with its own mutation
budget. The **switch**: off shift the forager acts; from `lead_ticks`
before the shift until its end the worker net acts (the lead time is when
it should be walking to work). Both nets see the same senses; only the
acting one's output is queued. The forager keeps its recurrent memory
running (like a brain under a controller). Each switch emits an event
(who was in charge, who is now, chosen or forced) for barks.

**Controllers stay above everything:** a controller (LLM pawn, player
script) overrides both nets, as today.

## Next: 5zorro's direction after O1 (2026-11-18, superseded the same day by O2 below)
1. **Don't train foraging while training occupations:** train the worker
   net in its own nursery with the forager frozen (O3's second net, trained
   apart).
2. **A graded goal, not an all-or-nothing wage:** credit for each tick in
   the occupation area, extra for sandbox tasks done (forge, then
   grindstone, then quencher), so training has a ramp.
3. **Mask moves that leave the area during a shift** (invalid-action
   masking): only moves back toward work or along the area's edge are
   available, so being at work is guaranteed and the net learns the
   sandbox queue.
Needs an occupation area of several cells with timed sandbox tiles (O5
moves up), a worker-nursery score (area ticks + tasks), and 5zorro's call
on rule 6 (a designed job's task score vs a reward for emergent behavior).
Details and the AI-LLM's notes in openitems (2026-11-18).

## O2: work feeds them, then the support comes off (5zorro, 2026-11-18)
5zorro: "I don't want to add any other kinds of 'task scoring' or similar
complexity until we have the basics down, then we can add complexity
incrementally and see if any kinds of emergent behavior comes." So no task
score, no masking and no second net yet. Work is how they forage: food is
the only reward, as it was for foraging, and the hall of fame stays as it
is (collapses, lifespan, births).

**Design (5zorro's, with the AI-LLM's proposed details marked "proposed"):**
1. **Reaction queue on** (Q = 3, as in O1).
2. **The script brings the brain to work** at the shift start (O1's
   fallback walk).
3. **Forced part:** for the first part of the shift, a worker who leaves
   gets "return to work" steps put in its reaction queue until it is back.
   Proposed: each tick off post, the queue's entries are replaced by the
   walk step (the brain's own choices come out only after arrival + Q
   ticks), so nothing stale fires on arrival.
4. **Optional part:** the rest of the shift. Nothing brings them back.
5. **Pay (5zorro, 2026-11-19):** the forced part pays the same as the
   optional part ("no pay during the forced part ... will be too harsh and
   no brains will survive long enough to adapt"). The wage is graded, not
   all or nothing: "count of ticks in the area gives a % of the potential
   ending wage of food", paid at the end of the shift (the food rich in the
   worker's lowest nutrient, into its hands up to carry room, from the soil
   as today). So everyone earns the forced part's share, a floor to
   survive on, and selection acts on the optional part's share. If an
   end-of-shift wage is too delayed to select for, the fallback is food
   paid into the inventory each tick at the post: less like reality, so
   for early rungs only.
6. **Off shift:** forage and mate as usual. Wild food is scarce enough that
   a brain that skips the optional part barely survives and rarely breeds
   (5zorro: "yup food supply"), while one that stays has plenty to eat and
   share. Set by the food supply, never by a rule like "only workers may
   mate".
7. **Enough jobs for every brain in training** (5zorro: many could work one
   shift at once, e.g. miners in a mineshaft). Proposed: a post becomes a
   workplace with no cap; every adult gets one (the one with the fewest
   workers, lowest index on a tie). Training worlds may use one workplace.
   Play worlds and manager nets may have fewer jobs than workers (later).
8. **Frazzled off** (`frazzled_ticks` 0) for the basics.
9. **One brain.** The worker net (O3) waits until the basics work.

**The ladders** (5zorro: "potentially 3 ladders, but we might be able to get
there sooner or with one"). Each rung warm-starts from the last passing
rung's best brains (its M2 pools for the first), and is scored against
those same brains before the rung's training (**naive**), by nursery:
- **A. Forced first part, optional second part** (proposed: half and half).
- **B. All of the shift optional:** the script still brings them at the
  shift start, then lets go.
- **C. No help getting there:** no walk at all; they come on their own
  (the time-to-shift and direction senses are already there).
If a rung fails, add a rung between it and the last passing one (e.g.
forced share 0.25 between A and B; for C, pay from the shift start so
arriving early pays more, with the walk starting later each rung).
Rung A's split: forced first half, optional second half (5zorro: "rung a
works"). **No binary pass bar** (5zorro, 2026-11-19): each rung reports the
share of the wage earned (= the share of shift ticks at the post) by
nursery against naive, and 5zorro reads the trend and decides when to move
to the next rung.

**Steps:**
0. **Measure first (no rule change):** how much food a forager eats per
   tick today in 2D and 4D, and how births fall as wild food gets scarcer
   (`food_growth_rate` or hunger). This sets the full-shift `wage` (proposed:
   two to three times what a forager eats in a shift) and the scarcity where foragers
   without work rarely breed. Also time the work phase at ~40-60 workers
   per world: O1's per-worker loop (Known gaps) may need vectorizing first.
   - **Run** (`scripts/o2_step0.py`, 2026-11-19): M2 pools, Q = 3, no
     posts, `food_growth_rate` x 1, 0.7, 0.5, 0.35, 0.25, 3 seeds x 10k per
     pool, measured over the late half; then batch seconds per tick with 0,
     10 and 50 posts (every NPC an adult).
   - **Prediction (AI-LLM, before results; a smoke run already showed 2D
     eats ~0.013 per NPC per tick at x 1):** 2D ~1.3 per 100-tick shift,
     so O1's wage of 0.4 was under a third of what a shift of foraging
     brings (one reason O1 learned nothing). 4D eats less per tick (hunger
     0.36x): 0.4-0.6 per shift. Births fall and top-ups rise as food gets
     scarcer; 2D births near the floor by x 0.35, 4D sooner (its worlds are
     sparser). Intake per tick falls less than births (NPCs that live eat
     about what they need). 50 posts adds ~1 ms per tick per 4 worlds in
     2D (smoke: 2.9 -> 5.5 ms), a large share but not a blocker.
   - **Results (2026-11-19;** `--report-only`**).** Mean over pools and
     seeds, late half:

     | food growth | 2D eaten/shift | 2D births | 2D top-ups | 2D at floor | 4D eaten/shift | 4D births | 4D top-ups | 4D at floor |
     |---|---|---|---|---|---|---|---|---|
     | x 1 | 1.53 | 52 | 50 | 62% | 1.55 | 5.5 | 58 | 91% |
     | x 0.7 | 1.54 | 76 | 48 | 58% | 1.53 | 5.3 | 59 | 90% |
     | x 0.5 | 1.54 | 29 | 57 | 62% | 1.50 | 5.3 | 59 | 90% |
     | x 0.35 | 1.47 | 51 | 55 | 63% | 1.50 | 3.0 | 62 | 98% |
     | x 0.25 | 1.47 | 24 | 63 | 73% | 1.46 | 4.9 | 60 | 92% |

     Work phase, batch of 4 worlds: 2D 3.0 / 3.5 / 5.5 ms per tick with 0 /
     10 / 50 workers per world; 4D 6.7 / 7.2 / 9.0 ms.
     - **A forager eats ~1.5 food per 100-tick shift in both 2D and 4D**,
       about the same at every food level: intake is set by how often they
       eat, not by the hunger level (4D's is 0.36x) or the supply.
     - **Wild food down to x 0.25 doesn't limit them:** intake falls ~5%;
       2D births are noisy (lowest at x 0.25, top-ups up 50 -> 63); 4D is on
       the top-up floor ~90% of the time at every level with ~5 births.
       Food isn't what limits breeding in these worlds at x 0.25 or above.
     - **A wage worth 2-3 shifts of foraging (3-4.5 food) doesn't fit in
       the hands:** `carry_capacity` is 1.0. An end-of-shift wage needs
       another way to arrive (5zorro decides: eaten as a meal at the end of
       the shift, a bigger carry for wages, or the per-tick fallback).
     - **Timing is not a blocker:** 50 workers per world adds ~2.5 ms per
       tick per 4 worlds (2D +83%, 4D +34%). Vectorizing can wait.
     - **Prediction check:** 2D intake about right (1.5 vs ~1.3). 4D
       **missed** (predicted 0.4-0.6 per shift, got 1.5). "Births fall as
       food gets scarcer" **missed** down to x 0.25; "intake falls less than
       births" held. Timing as predicted.
   - **Step 0b (2026-11-19):** food growth x 0.25, 0.1, 0.05, 0.02,
     0.01, adding the share of adult time with the body mass to mate
     (`reproduce_min_mass`), to find where food starts to limit breeding.
     **Prediction (AI-LLM):** intake holds near 1.5 until x 0.05, then
     drops; fed-to-mate share falls before intake does; 2D births near
     zero by x 0.02. In 4D, breeding is already rare at x 1 with NPCs well
     fed (lowest nutrient 0.9), so the fed share is high and births are
     limited by finding partners, not food: scarcity can't be the lever
     there until it bites far down.
   - **Step 0b results** (`--report-only --csv runs/o2-step0b.json`):

     | food growth | 2D eaten/shift | 2D fed to mate | 2D births | 2D collapses | 4D eaten/shift | 4D fed to mate | 4D births | 4D collapses |
     |---|---|---|---|---|---|---|---|---|
     | x 0.25 | 1.47 | 71% | 24 | 0.30 | 1.46 | 99.6% | 4.9 | 0.0009 |
     | x 0.1 | 1.38 | 64% | 16 | 0.42 | 1.34 | 99.4% | 2.7 | 0.0011 |
     | x 0.05 | 1.28 | 54% | 8.8 | 0.58 | 1.16 | 99.2% | 2.8 | 0.0005 |
     | x 0.02 | 1.07 | 32% | 2.7 | 1.30 | 0.83 | 96% | 1.3 | 0.006 |
     | x 0.01 | 0.77 | 8% | 0 | 2.25 | 0.56 | 74% | 0.7 | 0.025 |

     - **In 2D, food gates breeding below x 0.1:** the share of adult time
       with the body to mate falls 71% -> 32% -> 8%, births 24 -> 2.7 -> 0,
       collapses 0.3 -> 1.3 -> 2.2. "Barely survive, rarely breed" is about
       x 0.02 (x 0.05 is gentler: half the adults fed, births ~9).
     - **In 4D, food doesn't gate breeding:** adults are fed to mate 96-99%
       of the time down to x 0.02, yet 3 of 4 pools never breed at any food
       level (only n100 does: 20 births at x 0.25). Breeding there is
       limited by something else (finding partners in 4D, most likely), so
       a 4D wage can only select through collapses (the hall of fame), which
       barely move until x 0.01.
     - **Prediction check:** fed share falls before intake (2D) held; 2D
       births near zero by x 0.02 held (2.7); 4D fed and partner-limited
       held. "Intake holds near 1.5 until x 0.05" roughly (1.28 2D, 1.16 4D).
   - **5zorro's decisions after step 0 (2026-11-19):**
     - **The wage is eaten as a meal** at the end of the shift ("if we ever
       get bartering up, then we can give coins that can be exchanged").
     - **Wild food x 0.02** for 2D: "collapses and births are the thing that
       really puts on selection pressure".
     - **4D:** 5zorro's guess is population density: "if they are full from
       wages, but they don't know how to sniff out a mate, then they cant
       learn to mate. we could put the occupation areas in a 'ring' and see
       if this allows 'two full adults' to be more likely to find each
       other." So 4D gets workplaces placed on a ring, and the check
       (step 2) measures whether fed workers gathered at work breed.
1. **Build:** workplaces without a cap and assignment for every adult; the
   forced part through the queue (`forced_share` of the shift, plus
   `walk_to_shift` on or off for rung C); the wage graded by ticks at the
   post (per-tick pay as the fallback); both engines, tests, fingerprints unchanged with posts off. Fix
   the O1 known gaps that touch it (`set_rule` checks, `meta.json`).
   - **Built (2026-11-19):** `Config.workers_per_post` (0 = no cap; adults
     take the post with the fewest workers), `forced_share`, `walk_to_shift`,
     `wage_rule` "meal" (wage x ticks within reach / shift_length, taken from
     the soil and eaten bite by bite at the shift's end: `work.meal`),
     `post_layout` "ring" (radius size / 4, axes 0-1), `NPC.shift_ticks`,
     counters `work_shift_ticks` and `work_post_ticks` (their ratio is the
     wage share). O1's defaults are unchanged (cap 1, forced 1, "clean").
     The walk is O1's mechanism (it overrides the action and holds the queue
     at "stay"), which is what "return to work added to the queue" does.
     `set_rule` now refuses `day_length` with posts on and re-checks the work
     settings (O1 known gap). Both engines; 452 tests pass (new: shared
     workplaces, graded meal, forced share, walk switch, ring, refusals,
     set_rule; engine cases O2 2D ring and 4D no walk; a batch with O2);
     fingerprints unchanged.
2. **Check before training:** a hand-built "stay while on shift and within
   reach" controller in these worlds earns food, breeds well above a
   forager that skips work, and attends the optional part ~100%. If it
   doesn't, the world is wrong, not the brains.
   - **Script:** `scripts/o2_check.py` (arms no work / naive / worker, the
     worker arm a hand-built `StayAtWork` controller on shift; 2D random
     workplaces, 4D a ring; 2 workplaces, wage 2.5, food x 0.02).
   - **Smoke run (1 seed x 700 ticks) found a conflict before the real
     run:** the hand-built worker earned only 58% (2D) / 76% (4D) of the
     wage and collapsed more than naive (2D 3.6 vs 1.5). Standing at the
     post is idling: after `idle_grace_ticks` (5) of not moving, hunger
     runs `idle_hunger_multiplier` (2.5x) faster, so a worker who stays put
     for a shift burns food 2.5x faster than one who wanders. The wage share
     is also capped by the walk in (about half the world away at the shift
     start). 5zorro decides whether working at the post counts as busy.
   - **5zorro (2026-11-19):** "idling should not be penalized ... i don't
     want to penalize idling for foragers or occupationers"; for backward
     compatibility, only standing within reach on shift counts as busy
     (`work.tend` resets `idle_streak`). Foragers still pay idle hunger.
   - **Check run** (3 seeds x 10k per pool, late half). **Prediction
     (AI-LLM, before results):** the worker arm earns 75-85% of the wage
     (the walk in caps it), naive 45-55%. In 2D the worker arm is fed to
     mate clearly more than no work (32% at x 0.02 in step 0b): 50-70%,
     with births several times no work's and collapses below it. Naive in
     between. 4D: all arms fed to mate ~95%+; births stay rare in 3 of 4
     pools even in the worker arm (a ring of 2 workplaces gathers workers
     for a third of the day; I expect it not to be enough), so 4D births
     up only where n100 already breeds.
   - **Check results (2026-11-19;** `scripts/o2_check.py --report-only`**).**
     Mean over pools and seeds, late half (collapse causes from the same
     runs):

     | | 2D no work | 2D naive | 2D worker | 4D no work | 4D naive | 4D worker |
     |---|---|---|---|---|---|---|
     | wage share | - | 33% | 62% | - | 37% | 79% |
     | fed to mate | 32% | 45% | 41% | 96% | 98% | 98% |
     | births | 2.7 | 11.7 | 5.0 | 1.3 | 15 | 2.4 |
     | top-ups | 110 | 102 | 152 | 61 | 72 | 118 |
     | collapses | 1.30 | 1.30 | 2.81 | 0.006 | 0.046 | 1.43 |
     | collapses from stink | 0% | 45% | 73% | 0% | 100% | 100% |
     | collapses from hunger | 97% | 51% | 18% | 98% | 0% | 0% |

     - **The wage feeds them:** hunger collapses fall from ~all to half
       (naive) or a fifth (worker) in 2D, and to none in 4D.
     - **The workplace becomes a latrine:** workers gather, are fed, and poop
       there; stink then causes 45-100% of collapses, and the more a worker
       stays (the hand-built one), the more it collapses (2D 2.8 vs 1.3; 4D
       1.4 vs 0.05). So the perfect worker does worse than the wandering one.
     - **Work helps 4D breeding when it doesn't poison them:** naive 4D
       births 1.3 -> 15 (n100 58, two other pools 1-2, from 0).
     - **Prediction check:** wage share 2D worker 62% (predicted 75-85%,
       missed low), 4D 79% (held); naive 33-37% (predicted 45-55%, missed
       low). Worker fed to mate 41% in 2D (predicted 50-70%, missed);
       worker births several times no work's **missed** (5.0 vs 2.7) and
       collapses below no work's **missed** (the stink, not foreseen). 4D
       "births up only where n100 breeds" roughly held (naive).
   - **5zorro (2026-11-19): measure first, and an outhouse.** "can one of
     the 'occupations' be a forced visit to a sanitation location. workers
     can have shifts that are staggered. There can be an outhouse that is a
     forced 'occupation' to visit just in time to poop. it can be one of the
     last ones that becomes optional." And: "the sanitation location would
     have zero stink spreading from the location", "but while in the
     location, it doesn't hurt for the minimum amount of time it takes to
     poop." Proposed shape (not built): an outhouse cell per world (or per
     workplace); when a bowel nears `bowel_capacity`, the fallback walk takes
     the NPC there (like a late worker) and it poops; poop in the outhouse
     emits no stink outward (mass still conserved: it decomposes to soil as
     usual), and an NPC in it takes no stink damage for the ticks a poop
     takes. A later rung drops the walk, as with shifts.
   - **Stink probe** (`scripts/o2_stink.py`, the check's worlds, 2 seeds x
     10k per pool). **Prediction (AI-LLM, before results; a 400-tick smoke
     already showed poop ~6x denser near 2D workplaces and ~36-50x in
     4D):** poop near workplaces 4-8x (2D) and 20-50x (4D) the world's
     density; workers on shift stand in hurting stink 30-70% of the time
     against a few percent off shift; the worker arm worse than naive.
     Accidents (bowel overflow) are about as common as chosen poops are
     rare at work, so most workplace poop is accidents.
   - **Stink probe results (2026-11-19;** `scripts/o2_stink.py --report-only`**).**

     | | 2D naive | 2D worker | 4D naive | 4D worker |
     |---|---|---|---|---|
     | poop density near workplaces (x world) | 11x | 18x | 76x | 167x |
     | stink near workplaces (x world mean) | 4.5x | 7.1x | 16x | 33x |
     | cells near work above the hurt threshold | 53% | 83% | 8% | 23% |
     | on shift, standing in hurting stink | 35% | 57% | 19% | 52% |
     | off shift, same | 1.9% | 7.5% | 0.1% | 3.1% |
     | chosen poops / accidents per 1k NPC-ticks | 45 / 16 | 33 / 17 | 7 / 19 | 6 / 21 |

     (No work: 49 / 11 in 2D, 7 / 16 in 4D; off-shift stink 0.3% / 0.01%.)
     - **Confirmed: the stink is at work.** Poop piles up 11-167x denser
       near workplaces than across the world; workers spend a third to over
       half of each shift in stink that hurts, against a few percent off
       shift. The hand-built worker, who never leaves, is worst.
     - **Accidents:** in 4D most pooping is bowel overflow (about 3 in 4);
       in 2D most is chosen (about 3 in 4). The hand-built worker never
       chooses `poop` on shift, so its workplace poop is accidents (or the
       brain's queued poops). Where each kind lands wasn't measured.
     - **Prediction check:** concentration higher than predicted (2D 11-18x
       vs 4-8x, 4D 76-167x vs 20-50x); on-shift exposure 19-57% (predicted
       30-70%, 4D naive below); off shift a few percent held; worker worse
       held. "Most workplace poop is accidents" held for 4D and the worker
       arm; 2D's chosen poops dominate overall (not split by place).
     - **Reading:** a just-in-time outhouse visit (walk there before the
       bowel overflows) would remove the accidents at work, which are most
       of 4D's and all of the hand-built worker's. 2D brains' chosen poops
       would still land wherever they choose, until a rung teaches the
       outhouse.
   - **Outhouses built (2026-11-19, 5zorro: "Build the outhouse"):**
     `Config.outhouses`, one beside each post (the post cell + 1 on axis 0,
     so within reach of it). A worker is walked there just in time: when
     the ticks until its bowel overflows (at its body's current rate) are no
     more than the way there + `outhouse_margin` (2); this replaces the
     proposed fixed 80% trigger, since a far worker needs to leave earlier.
     It poops the whole bowel on arrival. Outhouse cells emit no stink
     (`World.quiet`) and stink there doesn't hurt the NPC that poops there,
     on that tick only (changed 2026-11-19, below); poop there decomposes to
     soil as usual. The outhouse walk takes priority over the shift walk.
     NPCs without a post don't use it. Both engines; tests and engine cases
     (2D, 4D, a batch).
   - **Check with outhouses** (`o2_check.py --outhouses --csv
     runs/o2-check-outhouses.json`). **Prediction (AI-LLM, before
     results):** accidents fall by most of their number for workers (the
     hand-built worker's to near zero); stink's share of collapses drops
     from 73-100% to under a third; the worker arm's collapses fall below
     naive's, and its births rise above naive's in 2D (fed and no longer
     poisoned). 4D births up in the worker arm too, still mostly in n100.
   - **Check with outhouses: results (2026-11-19;** `--report-only --csv
     runs/o2-check-outhouses.json`**).** 461 tests pass; fingerprints
     unchanged.

     | | 2D naive | 2D worker | 4D naive | 4D worker |
     |---|---|---|---|---|
     | wage share | 42% (33%) | 81% (62%) | 42% (37%) | 93% (79%) |
     | births | 8.3 (11.7) | 28 (5.0) | 76 (15) | 152 (2.4) |
     | collapses | 1.75 (1.30) | 2.06 (2.81) | 0.021 (0.046) | 0.068 (1.43) |
     | from stink / hunger | 11% / 82% | 4% / 81% | 39% / 1% | 89% / 0% |
     | fed to mate | 20% (45%) | 32% (41%) | 90% (98%) | 95% (98%) |
     | accidents (no work: 2D 1,657, 4D 2,510) | 615 | 645 | 400 | 435 |

     (In brackets: the same arm without outhouses.)
     - **The outhouse fixed the stink:** accidents fell by 60-85%; in 2D
       stink's share of collapses fell from 45-73% to 4-11%; 4D worker
       collapses from 1.43 to 0.07. The perfect worker now earns 81-93% of
       the wage.
     - **Breeding responds:** 2D worker births 5 -> 28 (no work 2.7); 4D 2.4
       -> 152 (n100 607; the other three pools still 0), and 4D populations
       rise off the floor (worker arm 70 vs 30). Fed workers gathered at
       work do breed where the pool's brains mate at all.
     - **New limit, hunger in 2D:** 81% of 2D collapses are now hunger, and
       workers collapse more than no work (2.06 vs 1.30). Cause found: one
       meal is mostly wasted by satiation. A 2.0 meal eaten at once raises
       each nutrient by only 0.32 (satiation hits 1.0 after ~3 bites per
       food type; it recovers 0.01 a tick), while a day burns ~0.9 per
       nutrient. So a bigger wage can't fix it: a lump meal gives at most
       ~0.33 per nutrient, whatever its size. Spread over time, the same
       food would feed ~1.7x as much.
     - **Prediction check:** accidents mostly gone held (60-85% fewer);
       stink under a third held in 2D, **missed** for the 4D worker (89% of
       a now tiny collapse rate); worker collapses below naive **missed**
       (2D hunger, above); worker births above naive in 2D held (28 vs 8);
       4D up mostly in n100 held.
   - **Meal breaks (5zorro, 2026-11-19: "Meal breaks on shift"):**
     `Config.meal_breaks` meals per shift, evenly spaced, the last at the
     first tick off shift; each pays wage x (ticks within reach since the
     last meal / shift_length), so the shift's total is unchanged. 1 = one
     meal at the end (as before).
   - **Check with outhouses and 5 meal breaks** (one every 20 ticks;
     `--outhouses --meal-breaks 5 --csv runs/o2-check-breaks.json`).
     **Prediction (AI-LLM, before results):** 2D hunger collapses in the
     worker arm fall well below no work's (from 2.06 to under 1.0), so its
     collapses drop below naive's; fed to mate rises (32% -> 50%+) and births
     rise again (28 -> 40+). Naive improves less (it's at work 42% of the
     time). 4D changes little (hunger wasn't its limit).
   - **Meal-break check results (2026-11-19;** `--report-only --csv
     runs/o2-check-breaks.json`**).** 464 tests pass; fingerprints
     unchanged. Outhouses on, 5 meals a shift:

     | | 2D no work | 2D naive | 2D worker | 4D no work | 4D naive | 4D worker |
     |---|---|---|---|---|---|---|
     | wage share | - | 45% | 90% | - | 43% | 93% |
     | births | 2.7 | 10.7 | 44.5 | 1.3 | 59 | 113 |
     | top-ups | 110 | 101 | 56 | 61 | 50 | 49 |
     | collapses | 1.30 | 1.30 | 0.85 | 0.006 | 0.011 | 0.044 |
     | fed to mate | 32% | 22% | 38% | 96% | 94% | 98% |

     - **The world now rewards working:** the hand-built worker collapses
       less than no work and naive in 2D (0.85 vs 1.30), breeds 4x naive
       (44.5 vs 10.7) and needs half the top-ups; in 4D it breeds 2x naive
       (113 vs 59, nearly all in pool n100). So there is a gradient for
       selection to climb: brains that stay at work should out-breed and
       out-survive brains that wander. This is the step-2 check passing.
     - **Still open:** 3 of 4 4D pools don't breed at all, in any arm;
       their selection runs through collapses only, which are tiny.
     - **Prediction check:** 2D worker collapses below no work and naive
       held (0.85); births 40+ held (44.5); fed to mate 50%+ **missed**
       (38%); naive improves less held; 4D little change held (113 vs 152,
       within pool noise).
   - **Outhouse safe only on the poop tick (2026-11-19, gap fix before
     rung A).** As first built, stink never hurt anyone on an outhouse cell,
     and the cell is within reach of the post: standing on it all shift was
     both "at work" and stink-proof, a reward training could find. Now only
     the NPC that pooped there this tick is spared (`Simulation.relieved`,
     both engines), per 5zorro's "the minimum amount of time it takes to
     poop". `StayAtWork` stays wherever it reaches the post, often the
     outhouse after a visit, so the check above leaned on the old rule.
     Re-run: `o2_check.py --outhouses --meal-breaks 5 --csv
     runs/o2-check-poop-tick.json`. **Prediction (AI-LLM, before results):**
     the worker arm still out-breeds naive (2D 2x+, 4D 1.5x+) and stink's
     share of collapses rises in both arms.
   - **Re-check results (2026-11-19;** `--report-only --csv
     runs/o2-check-poop-tick.json`**),** new rule (old rule in brackets):

     | | 2D naive | 2D worker | 4D naive | 4D worker |
     |---|---|---|---|---|
     | births | 12 (10.7) | 49.5 (44.5) | 59 (59) | 99 (113) |
     | collapses | 1.29 (1.30) | 0.90 (0.85) | 0.011 (0.011) | 0.034 (0.044) |
     | from stink | 17% (16%) | 0.7% (0.9%) | 60% (55%) | 85% (92%) |
     | wage share | 46% | 90% | 43% | 93% |

     - **The gradient doesn't rest on the safe cell:** the worker still
       breeds 4.1x naive in 2D and 1.7x in 4D; every change is within pool
       and seed noise (4D births are nearly all pool n100). Workers weren't
       camping on the outhouse enough to matter.
     - **Prediction check:** worker out-breeds naive 2D 2x+ and 4D 1.5x+
       **held**; stink's share rising in both arms **missed** (naive rose a
       little, the worker's fell; 4D shares come from a handful of
       collapses).
3. **Rung A experiment** (2D and 4D, 3 nursery seeds per M2 pool, as O1),
   prediction written first; then B and C if it passes.
   - **Set-up (`scripts/o2_rung_a.py`, 2026-11-19, 5zorro: "Yes, build
     rung A"):** each M2 pool trains nurseries (NURSERY_RULES, Q = 3,
     60k ticks, nursery seeds 200-202) in two arms with the same scarce
     food (x 0.02): **rung A** (o2_check's world: 2 shared workplaces,
     forced half, wage 2.5 as 5 meals, outhouses, 2D random / 4D ring,
     frazzled off) and **control** (no work). The control separates "60k
     more ticks of scarce-food selection" from "selection at work". Scored
     in rung A's play world (5 seeds x 10k ticks, late half) with three
     brain sets: **naive** (the M2 pool as it is), **control**, **rung A**.
     Measures by nursery: attendance in the optional half (share of
     optional worker-ticks within reach of the post: the part selection
     can move), attendance in the forced half, wage share, births, top-ups,
     collapses, fed to mate. No pass bar: 5zorro reads the trend.
   - **Prediction (AI-LLM, before the script ran; revises the one below
     with what the check showed):**
     - Naive optional attendance is low: 2D and 4D 3-15% (its overall wage
       share is ~45%, almost all from the forced half).
     - Control-trained brains attend like naive (within 5 points): nothing
       in their training rewarded the post.
     - Rung A raises optional attendance above both naive and control in
       most nurseries (at least 4 of 6 in 2D and 8 of 12 in 4D), but
       modestly after one 60k rung: 2D 15-40%, 4D 10-30%. O1 learned no
       punctuality; here every optional tick is food in a scarce world and
       the hand-built worker breeds 4x naive, so there is a gradient, but
       60k ticks is only some tens of generations.
     - Births rise with attendance in 2D (food-gated); 4D births stay
       pool-bound (n100 only), so 4D shows attendance, not births.
   - **Built, not yet run (2026-11-19).** Tests: `Attend` matches a
     hand count; `compare` pairs nurseries with their pool. A smoke run
     (300 training ticks, 1 nursery seed, 2 x 400 scoring ticks) ran end to
     end and saved `meta.json`. Noted after the prediction, from smoke data
     only: one 2D pool's naive brains, 1 seed x 1000 ticks, attended 21% of
     the optional half (forced 70%, wage share 43%), above the predicted
     3-15%; the 4D smoke showed ~14%. The prediction stands as written.
     Cost: 36 nurseries x ~2-3 min (one core each), then 42 brain sets x 5
     seeds x 10k ticks. Run: `python scripts/o2_rung_a.py` (waits for
     5zorro's go-ahead).
   - **Rung A results (2026-11-19, 5zorro: "Yes, run it";** `--report-only`,
     `runs/o2-rung-a.json`, snapshots/o2a**).** Means over nurseries (naive
     over pools), late half of scoring:

     | | 2D naive | 2D control | 2D rung A | 4D naive | 4D control | 4D rung A |
     |---|---|---|---|---|---|---|
     | optional attendance | 24% | 28% | 21% | 13% | 13% | 24% |
     | forced attendance | 72% | 73% | 71% | 74% | 74% | 77% |
     | births | 19 | 15 | 17 | 66 | 70 | 182 |
     | top-ups | 95 | 103 | 95 | 51 | 52 | 45 |
     | collapses | 1.33 | 1.40 | 1.25 | 0.018 | 0.034 | 0.113 |

     Per nursery, optional attendance (births), naive -> control / rung A:
     - 4D pool n100: 0.15 (264) -> control 0.14-0.15 (156-289), **rung A
       0.52-0.60 (718-733), all three nurseries**. Pools n101-n103: 0.12-0.14
       in every arm, no births, no change.
     - 2D: rung A 0.16-0.25 against naive 0.23-0.24 and control 0.19-0.44;
       no rise.
     - **The relationship: attendance rose only where the training
       population bred off the floor.** The three 4D n100 rung A nurseries
       ended at 149-250 NPCs and ~160 generations; every other nursery, in
       both arms and both dimensions, ended at the 30-NPC top-up floor
       (37-96 generations, mostly top-ups from the hall of fame). At the
       floor, who enters the next generation is picked by the hall of
       fame (collapses, lifespan, births), and in these worlds that didn't
       pick for attendance; once births carry the population, the
       attenders' brains spread (rung A's 4D births 2.7x naive). In 2D even
       the hand-built worker barely lifts the population off the floor
       (pop 31 vs 30 in the check), so 2D has births to select with but
       top-ups still outnumber them.
     - **Prediction check:** naive 3-15% **missed** in 2D (24%), held in 4D
       (13%); control ~ naive held; rung A above both in most nurseries
       **missed** (2D 2 of 6 up; 4D 7 of 12 vs control, but only the 3
       n100 nurseries truly moved); 2D 15-40% missed in substance (21% but
       below naive); 4D 10-30% held on the mean but hides a split (52-60%
       vs flat); "4D shows attendance, not births" **missed**: births rose
       2.7x with attendance in n100.
   - **Open, before rung B (proposed, for 5zorro):** measure why the floor
     blocks it (no goalposts moved yet): in 2D rung A nurseries, does a
     brain's optional attendance predict whether it gets into the next
     generation (as a parent, or as a hall-of-fame pick for top-ups)? If
     not, the lever is the food/wage balance that keeps 2D at the floor,
     not the rung. 4D pools n101-n103 never breed, so they can't climb
     either (the open 4D question).
   - **Floor probe (5zorro, 2026-11-19: "Yes, measure it"; no rule
     change).** How the nursery picks the next generation: births (two
     parents) or, below `min_population` (30), top-ups: a tournament of 3
     among the hall of fame (20 finished lives) and the living, scored by
     track record = minus collapses per 1,000 ticks above the population's
     (`hall_of_fame_birth_weight` 0: births and lifespan don't count).
     `scripts/o2_floor.py` continues each 2D rung A nursery (and 4D n100's
     as the contrast) from its snapshot for 20k ticks and records every
     finished life: optional attendance, collapses per 1,000 ticks,
     offspring, whether it entered the hall of fame, and top-up copies made
     from its entry; and where new NPCs came from (births, copies of hall
     entries, copies of the living). **Prediction (AI-LLM, before the
     probe):**
     - 2D: top-ups are most new NPCs (70%+). Attendance barely predicts
       collapse rate (Spearman -0.2 to 0), so hall-of-fame entry and
       copies barely depend on it; it predicts offspring a little (+0.1 to
       +0.3), but births are few. Net: selection on attendance near zero.
     - 4D n100: births are 90%+ of new NPCs and attendance predicts
       offspring (+0.3 or more).
   - **Floor probe results (2026-11-19;** `o2_floor.py --report-only`,
     `runs/o2-floor.json`**).** 20k ticks per nursery, finished lives with
     50+ optional-half ticks:

     | | 2D rung A (6 nurseries) | 4D n100 rung A (3) |
     |---|---|---|
     | finished lives | 3,083 | 8,332 |
     | new NPCs: births / hall copies / living copies | 20% / 28% / 52% | 100% / 0 / 0 |
     | optional attendance, mean | 22% | 60% |
     | Spearman with offspring | -0.04 (per nursery -0.02 to +0.09) | +0.27 (+0.25 to +0.30) |
     | Spearman with collapse rate | +0.12 pooled; per nursery -0.16 to +0.11, mean -0.03 | +0.07 |
     | selection differential, all channels | **-0.002** | **+0.059** |
     | offspring, low vs high attendance quarter | 0.47 vs 0.37 | 1.45 vs 2.51 |
     | lowest nutrient, low vs high quarter | 0.42 vs 0.42 | 0.66 vs 0.60 |
     | ticks in harmful stink, low vs high quarter | 9% vs 12% | 6% vs 8% |

     (Selection differential: mean attendance weighted by the next
     generation each life made, minus the plain mean, per generation. 2D
     can attribute only the hall-of-fame copies, 28%; the living copies,
     52%, are scored the same way, by collapse rate.)
     - **The relationship: selection on attendance follows whether
       attending changes what a life passes on.** In 4D n100 the wage feeds
       the body (the breeding gate) and mates are near: high attenders
       have 1.7x the offspring, and attendance climbs about +0.06 a
       generation. In 2D attending changes nothing that is selected:
       within a nursery it doesn't predict collapses (the top-up score,
       80% of new NPCs) or offspring, and high attenders are no better fed
       (lowest nutrient 0.42 vs 0.42). So the differential is ~0.
     - **The floor isn't the block by itself:** two 2D nurseries (n202 in
       both pools) got 64% of their new NPCs from births and still showed
       no offspring link (+0.09, -0.02). The block is that 2D attendance
       varies over a narrow range (10th-90th percentile of lives 10-38% of
       the optional half, against 19-99% in 4D n100), so the optional half
       adds about 0.1-0.5 food a shift on top of ~1.5 foraged, and that
       difference is lost in 2D's hunger and stink. The hand-built worker
       (90%+) did out-breed naive 4x, so the gradient exists at the top,
       but selection can't see it in the small steps it has to take.
     - **The pooled +0.12 with collapse rate is a between-nursery mix**
       (nurseries that attend more collapse more), not attenders
       collapsing more within a nursery.
     - **Prediction check:** 2D top-ups 70%+ **held** (80%); attendance vs
       collapse rate -0.2 to 0 held within nurseries (mean -0.03),
       **missed** pooled (+0.12); offspring +0.1 to +0.3 **missed** (-0.04);
       net selection near zero **held** (-0.002); 4D births 90%+ **held**
       (100%); 4D offspring +0.3 or more **narrowly missed** (+0.27).
     - **Levers this points to (5zorro's call; none taken):** make a small
       step in attendance matter in 2D, e.g. a bigger wage relative to wild
       food (the wage share of a life's food), or count births in the
       top-up score (`hall_of_fame_birth_weight` > 0) so the 20-64% births
       channel and the top-ups pull the same way. Either is a setting, not
       a rule. 4D: the open question stays why pools n101-n103 never breed;
       they can't climb this way.
   - **2D food and hunger ladder (5zorro, 2026-11-19: "lets make the wild
     food scarcer and then ladder up hunger").** Measured before training:
     the six 2D rung A nurseries continue 20k ticks in the floor probe with
     wild food halved (x 0.01, from x 0.02) and hunger (`nutrient_decay`,
     0.003) x 1, 1.25, 1.5, 2 and 3. Each rung reports the selection
     differential, attendance vs offspring and vs collapse rate (within
     nursery), how fed high vs low attenders are, the births share and
     collapse rate. Then train rung A at the lowest rung where the
     differential is clearly positive (+0.02 a generation or more) without
     the nursery breaking down. **Prediction (AI-LLM, before the probe):**
     - Food x 0.01, hunger x 1: the wage is a bigger share of a life's
       food, so high attenders are now better fed than low ones and the
       differential turns slightly positive (+0.005 to +0.02).
     - Up the hunger ladder the differential rises to a peak around x 1.5-2
       (+0.02 to +0.05) as births fall toward 0-10% of new NPCs and
       collapses rise; at x 3 collapses jump and the differential falls back
       toward noise (workers starve too).
   - **Ladder results (2026-11-19;** `o2_floor.py --report-only --csv
     runs/o2-floor-ladder.json`**).** Six 2D rung A nurseries x 20k ticks
     per rung; food x 0.02 / hunger x 1 is the floor probe above:

     | food, hunger | births | collapses / 1k | differential | rho rate | rho offspring | in hall lo/hi q | copies lo/hi q | low nutr lo/hi q |
     |---|---|---|---|---|---|---|---|---|
     | x0.02, x1 | 20% | 1.10 | -0.002 | -0.03 | +0.06 | 0.31/0.33 | 0.17/0.24 | 0.42/0.42 |
     | x0.01, x1 | 6% | 1.68 | +0.015 | -0.13 | +0.05 | 0.26/0.38 | 0.21/0.48 | 0.35/0.37 |
     | x0.01, x1.25 | 2% | 2.88 | +0.022 | -0.16 | +0.04 | 0.27/0.41 | 0.16/0.30 | 0.31/0.32 |
     | x0.01, x1.5 | 0% | 3.75 | +0.043 | -0.19 | +0.05 | 0.31/0.42 | 0.14/0.31 | 0.28/0.29 |
     | x0.01, x2 | 0% | 5.30 | +0.037 | -0.16 | +0.02 | 0.33/0.44 | 0.18/0.32 | 0.25/0.25 |
     | x0.01, x3 | 0% | 9.74 | +0.077 | -0.12 | -0.01 | 0.26/0.37 | 0.12/0.32 | 0.21/0.21 |

     (rho: Spearman with attendance within a nursery, averaged; lo/hi q:
     lowest vs highest quarter of attendance. The differential here comes
     from births and hall-of-fame copies only; copies of the living, 53-81%
     of new NPCs, are scored the same way but can't be attributed.)
     - **Halving wild food is what turned selection on:** at x 0.01 high
       attenders collapse less within a nursery (rho -0.13 vs -0.03), so
       the top-up tournament favors them: they enter the hall of fame more
       (0.38 vs 0.26) and get 2.3x the copies. The differential goes from
       -0.002 to +0.015 with no hunger change.
     - **Hunger raises it further but trades births for collapses:** the
       differential climbs to +0.02-0.04 at x 1.25-2 and +0.08 at x 3, while
       births go from 6% to 2% to none from x 1.5 up, and collapses rise
       about 1.7x per rung. Selection then runs entirely through top-ups,
       so mating is no longer selected at all.
     - **Prediction check:** x 1 slightly positive (+0.005 to +0.02)
       **held** (+0.015) and high attenders better fed held (0.37 vs 0.35,
       small); peak +0.02-0.05 at x 1.5-2 held on the values (+0.043,
       +0.037) but **missed** on the shape: x 3 is the highest (+0.077), not
       falling back; births to 0-10% held; collapses rise held.
     - **The rung for training, by the rule written before the probe**
       (lowest rung at +0.02 or more without the nursery breaking down):
       **food x 0.01, hunger x 1.25** (+0.022, births still 2%). From x 1.5
       births stop, which I count as breaking down for a world that later
       has to breed. Training there waits for 5zorro's go-ahead.
   - **Equivalence: hunger vs rewards (5zorro, 2026-11-19: "the relevant
     hunger will eventually need to be normalized" ... "yes, we need to test
     the equivalence").** Long term, seasons (forage only; work with little
     forage; hunting) should share one hunger, a property of the body, and
     differ only in rewards. Hypothesis (research-tuning relationships):
     hunger x k ~ every reward / k. Test in the floor probe on the six 2D
     rung A nurseries, 20k ticks: for k = 1.25, 1.5, 2, the **hunger arm**
     (food x 0.01, wage 2.5, hunger x k) against the **reward arm** (hunger
     x 1, food x 0.01 / k, wage 2.5 / k). Both arms rerun together, now also
     recording each life's mean body mass. **Prediction (AI-LLM, before the
     probe):**
     - What runs on nutrients matches: selection differential within 0.01,
       collapse rate within 15%, lowest nutrient within 0.02, attendance vs
       collapse rate within 0.05.
     - Body mass doesn't: rewards build body, hunger doesn't drain it, so the
       reward arm's mean body is lower (by 10-30%) and its births share no
       higher than the hunger arm's (both are already 0-2%).
     - So: equivalent for selection on attendance, not for breeding; the
       normalization will need need in two units (nutrients and body mass)
       or the breeding gate scaled with rewards.
   - **Equivalence results (2026-11-19;** `o2_floor.py --report-only --csv
     runs/o2-floor-equivalence.json`**).** The hunger arm reproduces the
     ladder's numbers exactly (the probe is deterministic).

     | k | arm | collapses / 1k | lowest nutrient | body | differential | rho rate | attendance |
     |---|---|---|---|---|---|---|---|
     | 1.25 | hunger x k | 2.88 | 0.31 | 0.91 | +0.022 | -0.16 | 0.19 |
     | 1.25 | rewards / k | 2.10 | 0.33 | 0.80 | +0.013 | -0.12 | 0.17 |
     | 1.5 | hunger x k | 3.75 | 0.28 | 0.93 | +0.043 | -0.19 | 0.20 |
     | 1.5 | rewards / k | 2.43 | 0.32 | 0.73 | +0.017 | -0.16 | 0.15 |
     | 2 | hunger x k | 5.30 | 0.25 | 0.95 | +0.037 | -0.16 | 0.22 |
     | 2 | rewards / k | 2.95 | 0.31 | 0.65 | -0.005 | -0.09 | 0.14 |

     (Births 0-2% in every row. Hunger x 1, food x 0.01, wage 2.5, from the
     ladder: collapses 1.68, lowest nutrient 0.36, differential +0.015.)
     - **Not equivalent: cutting rewards by k is much gentler than raising
       hunger by k.** Collapses rise with hunger 1.7x per step but only
       ~1.2x per step of reward cut (2.10, 2.43, 2.95); the lowest nutrient
       falls with hunger (0.31 -> 0.25) and barely moves with rewards
       (0.33 -> 0.31). Body mass does the reverse: it falls with rewards
       (0.80 -> 0.65) and not with hunger (0.91-0.95).
     - **Why (reading, from the rules):** nutrients aren't linear in food.
       Hunger drains every nutrient at a fixed rate, but less food is eaten
       more efficiently: each bite's nutrition is scaled by (1 - satiation),
       so fewer bites waste less, and foragers find standing food that
       doesn't shrink in step with the growth rate. Body mass has no such
       buffer: it is the food's mass, so it falls with rewards.
     - **Prediction check:** nutrient measures match **missed** (collapses
       27-44% lower, lowest nutrient 0.02-0.06 higher with rewards cut);
       body 10-30% lower **held** (11-32%); births no higher **held**;
       differential within 0.01 held at k = 1.25 only.
     - **What it means for normalizing (5zorro's question):** hunger can
       still be the fixed body constant, but rewards can't be set by
       dividing knobs. They have to be calibrated against a measured
       outcome at that hunger, e.g. each season's food supply tuned until
       the measured shortfall (lowest nutrient, or intake / burn) hits a
       target, and body mass checked separately because it follows food
       mass, not nutrients.
   - **Shortfall: a definition to calibrate rewards against (5zorro,
     2026-11-19: "Yes, define shortfall").** Hunger and rewards act on a
     life only through the two states the rules punish: a nutrient below
     `starving_threshold` (0.1: starvation damage 0.02 a tick) and a body
     below `min_body_mass` (0.3: the same damage). Proposed:
     - **nutrient shortfall** = the share of a life's ticks with its lowest
       nutrient under `starving_threshold`;
     - **body shortfall** = the share of its ticks with body under
       `min_body_mass`;
     - and, separately for breeding, **fed to mate** = the share of adult
       ticks with body at `reproduce_min_mass` or more (already measured).
     These are read off the body, not the knobs, so they should mean the
     same in every season and dimension. A season's rewards would be tuned
     until a fixed **reference population** (not the brains being trained,
     whose shortfall falls as they improve; e.g. the naive M2 pool, or a
     hand-built forager) shows the target shortfall. Collapse rate itself is
     an outcome (it also counts stink), so it is the check, not the target.
   - **Test:** a good shortfall measure puts both arms of the equivalence
     test on one curve: the hunger arm (x 1 to x 3) and the reward arm (/
     1.25 to / 2), plus wild food x 0.02. Rerun them with the probe now
     also recording each life's nutrient and body shortfall and each
     nursery's collapses by cause; compare how well each candidate (nutrient
     shortfall, lowest nutrient) predicts hunger collapses and the selection
     differential in both arms. **Prediction (AI-LLM, before the run):**
     - Nutrient shortfall puts both arms on one line for hunger collapses
       (the reward arm within 15% of the hunger arm's line); lowest
       nutrient doesn't (the reward arm collapses more than its lowest
       nutrient implies, 0.31-0.33 against 2.1-2.95).
     - Body shortfall is ~0 in the hunger arm and rises in the reward arm
       (still under 5% of ticks at / 2, body 0.65 against the 0.3 floor).
     - The selection differential rises with nutrient shortfall in both
       arms, but noisily (within +-0.015 of one trend).
   - **Shortfall results (2026-11-19;** `runs/o2-shortfall.json`,
     `runs/o2-shortfall-base.json`; fit: `scripts/o2_shortfall_fit.py`**).** Six 2D rung A nurseries x 20k ticks per
     level (the numbers repeat the ladder and equivalence runs exactly):

     | level | starving | thin | lowest nutrient | body | hunger collapses / 1k | all collapses / 1k | differential |
     |---|---|---|---|---|---|---|---|
     | food x0.02, hunger x1 | 4.8% | 0.3% | 0.42 | 1.03 | 0.89 | 1.10 | -0.002 |
     | food x0.01, hunger x1 | 6.7% | 0.8% | 0.36 | 0.89 | 1.39 | 1.68 | +0.015 |
     | hunger x1.25 | 10.9% | 0.5% | 0.31 | 0.91 | 2.54 | 2.88 | +0.022 |
     | hunger x1.5 | 16.0% | 0.4% | 0.28 | 0.93 | 3.50 | 3.75 | +0.043 |
     | hunger x2 | 23.9% | 0.2% | 0.25 | 0.95 | 5.08 | 5.30 | +0.037 |
     | hunger x3 | 34.5% | 0.1% | 0.21 | 0.96 | 9.44 | 9.74 | +0.077 |
     | rewards /1.25 | 7.7% | 1.1% | 0.34 | 0.80 | 1.77 | 2.10 | +0.013 |
     | rewards /1.5 | 8.4% | 1.7% | 0.32 | 0.73 | 1.96 | 2.43 | +0.017 |
     | rewards /2 | 9.3% | 3.6% | 0.31 | 0.65 | 2.00 | 2.95 | -0.005 |

     (starving / thin: share of a life's ticks with its lowest nutrient
     under 0.1 / body under 0.3; hunger collapses: collapses x the
     nutrient-starvation share of causes.)
     - **Nutrient shortfall puts both arms on one line:** fitted through
       the hunger arm and the base (R^2 0.97), hunger collapses ~ 27 x
       starving share - 0.6 per 1,000 ticks; the reward arm lands +18%,
       +17%, +4% off it. Lowest nutrient doesn't: the reward arm is 35-43%
       below its line. So the starving share, not the average state, is
       what the rules turn into collapses.
     - **Body shortfall is the second channel:** thin ticks are ~0 under
       hunger and rise to 3.6% as rewards fall, and they carry the reward
       arm's extra collapses (all collapses +20-35% off the starving line,
       hunger collapses only +4-18%).
     - **Selection follows the starving share too:** the differential is
       on the same line within 0.002 at rewards / 1.25 and / 1.5, but
       -0.021 off at / 2, where body shortfall is highest (thin collapses
       don't come from skipping work the way starving does; a reading).
     - Selection on attendance switched on between 4.8% and 6.7% starving
       (differential -0.002 -> +0.015) and reached +0.02 at ~11%.
     - **Prediction check:** one line for hunger collapses within 15%
       **mostly held** (+4%; +17-18% at the two mild steps, just outside);
       lowest nutrient off the line **held** (-35 to -43%); body
       shortfall ~0 under hunger and rising but under 5% with rewards
       **held** (3.6% at / 2); differential within +-0.015 of one trend held
       at / 1.25 and / 1.5, **missed** at / 2 (-0.021).
     - **Calibration rule this suggests (for 5zorro):** fix hunger; set each
       season's rewards so a reference population's **starving share**
       hits a target (selection on work switched on near 6-7% here and was
       usable at ~11%), and keep its **thin share** near 0 (body shortfall
       adds collapses without adding selection). Open: which reference
       population (these were the trained rung A brains; a fixed reference
       such as the naive M2 pool or a hand-built forager wouldn't drift as
       brains improve), and whether the same target works in 4D.
   - **Calibration on the naive M2 pools (5zorro, 2026-11-19: "start the
     naive m2 pool").** The reference population is each dimension's M2
     pools as they are (never trained at work). `scripts/o2_calibrate.py`
     plays them in rung A's world (o2_check's naive arm: play rules, the
     pool's brains, 2 workplaces, forced half, wage 2.5 as 5 meals,
     outhouses) at each dimension's current hunger, 3 seeds x 10k ticks,
     late half, with wild food x 0.02, 0.015, 0.01, 0.007 and 0.005, plus
     food x 0.01 at hunger x 1.25 (the 2D training pick) as an anchor. It
     records each finished life's starving and thin shares (as the floor
     probe), collapses, births share and fed to mate. Result: a curve per
     dimension from wild food to the reference starving share, so a target
     can be set in reference units and read back as a food level.
     **Prediction (AI-LLM, before the run):**
     - 2D naive starving share is higher than the trained brains' at the
       same level (less attendance, less wage): ~6-9% at x 0.02, ~10-15%
       at x 0.01, ~18-25% at x 0.005; thin share stays under 2% down to
       x 0.01 and rises below it.
     - 4D (hunger already ~0.36x 2D's) starves far less: under 3% at every
       level down to x 0.005, so 4D's food would have to fall much further
       (or its hunger rise) to reach 2D's target.
   - **Calibration results (2026-11-19;** `o2_calibrate.py --report-only`,
     `runs/o2-calibrate.json`**).** Naive M2 pools, 3 seeds x 10k ticks,
     late half; starving and thin are shares of NPC-ticks:

     | 2D food, hunger | starving | thin | collapses / 1k | births | fed to mate |
     |---|---|---|---|---|---|
     | x0.02, x1 | 4.4% | 0.1% | 1.09 | 10% | 20% |
     | x0.015, x1 | 5.5% | 0.3% | 1.39 | 8% | 17% |
     | x0.01, x1 | 6.7% | 0.4% | 1.70 | 1% | 11% |
     | x0.007, x1 | 8.1% | 1.0% | 2.09 | 1% | 7% |
     | x0.005, x1 | 8.8% | 2.9% | 2.78 | 1% | 5% |
     | x0.01, x1.25 | 11.5% | 0.4% | 3.25 | 1% | 13% |

     4D (both pools' rows, every level including x 0.01 / hunger x 1.25):
     starving 0-0.004%, thin under 0.03%, collapses under 0.02 per 1,000,
     fed to mate 85-96%.
     - **2D: starving rises ~2.2 points per halving of wild food**
       (4.4% -> 6.7% -> 8.8% for x 0.02 -> x 0.01 -> x 0.005), so food alone
       tops out near 9%, while body shortfall takes over below x 0.007
       (thin 1% -> 2.9%). The wage's forced half is a floor that wild food
       can't take away. Reaching the ~11% the trained brains selected well
       at takes hunger x 1.25 (11.5%), or a smaller wage.
     - **The naive reference starves a little more than the trained
       brains, per life:** 5.3 vs 4.8%, 7.3 vs 6.7%, 12.1 vs 10.9% at the
       three shared levels (~10% more). Corrected in review: the first
       version compared calibrate's per-NPC-tick share (4.4, 6.7, 11.5%)
       with the floor probe's per-life mean; and the worlds differ a little
       (calibrate plays under play rules, the floor probe continues
       nurseries under nursery rules). Attendance changes a 2D life's
       shortfall little either way, so the naive pools are a stable
       reference here.
     - **4D never starves in a work season at its hunger:** the wage alone
       (2.5 a shift, the same in 2D and 4D) covers a body burning 0.36x
       2D's nutrients. So under one fixed hunger the wage has to be
       calibrated too, in units of need, not only wild food.
     - **Prediction check:** naive starves more than trained held in
       direction but far smaller than predicted (~10% more per life); 2D
       ranges (6-9%, 10-15%, 18-25%) **missed** (4.4,
       6.7, 8.8%: much flatter); thin under 2% to x 0.01 then rising
       **held**; 4D under 3% **held** (0).
     - **Decided (5zorro, 2026-11-19): hunger is arbitrary, so it stays
       fixed.** "it is arbitrary, but the relationships off of it (distance
       to food, shortfall, need, etc) scale with it ... so we pick the
       arbitrary hunger and we keep going." Hunger ladders stay, as a smell
       test for each new stimulus (hunters, barterers): 5zorro, "that hunger
       ladder is mostly a smell test and a proof of concept to know where
       selection actually starts pressuring and where rewards actually start
       having traction." Each dimension keeps its M2
       hunger (2D `nutrient_decay` 0.003, 4D 0.00108) in every season; a
       rich-forage world and an everyone-employed world are made equally
       hard by calibrating their rewards to the same starving share of the
       naive reference, never by changing hunger.
     - **Next: the wage ladder** at that fixed hunger and wild food x 0.01,
       until the naive reference reaches the starving target (~11%, where
       the trained 2D brains were selected at +0.02 a generation) with thin
       near 0, in 2D and 4D. Then train rung A there.
     - **Wage ladder** (`o2_calibrate.py --foods 0.01 --wages 2.5 1.5 1 0.7
       0.5 0.35 0.25 0.1 0 --csv runs/o2-calibrate-wage.json`; naive M2
       pools, rung A's world, 3 seeds x 10k). **Prediction (AI-LLM, before
       the run):**
       - 2D: starving rises as the wage falls, 6.7% at 2.5 -> ~9% at 1.5 ->
         the ~11% target near wage 1.0 -> ~15-17% at 0; thin rises too
         (the wage builds body), 2-4% at 0.5 and below.
       - 4D: under 1% starving at every wage, even 0: at its hunger wild
         food x 0.01 alone covers need (the no-work arm of the check was
         96% fed at x 0.02). So a 4D work season needs far scarcer wild
         food before the wage can be calibrated (a 4D food ladder at a low
         wage next).
     - **Wage ladder results (2026-11-19;** `o2_calibrate.py --report-only
       --csv runs/o2-calibrate-wage.json`**).** Wild food x 0.01, hunger
       fixed; starving per NPC-tick (per life in brackets):

       | wage | 2D starving | 2D thin | 2D collapses / 1k | 2D births | 4D starving | 4D collapses / 1k | 4D fed to mate |
       |---|---|---|---|---|---|---|---|
       | 2.5 | 6.7% (7.3) | 0.4% | 1.70 | 1.1% | 0 | 0 | 95% |
       | 1.5 | 7.5% (8.1) | 0.6% | 1.94 | 0.1% | 0.001% | 0 | 82% |
       | 1.0 | 8.1% (8.8) | 1.0% | 2.31 | 0 | 0.02% | 0.001 | 72% |
       | 0.7 | 8.7% (9.3) | 0.9% | 2.40 | 0 | 0.04% | 0.003 | 62% |
       | 0.5 | 9.1% (9.7) | 1.2% | 2.55 | 0 | 0.13% | 0.008 | 57% |
       | 0.35 | 9.1% (9.8) | 1.8% | 2.71 | 0 | 0.28% | 0.022 | 53% |
       | 0.25 | 8.9% (9.5) | 1.6% | 2.69 | 0 | 0.53% | 0.042 | 52% |
       | 0.1 | 9.3% (9.9) | 2.0% | 2.88 | 0 | 0.90% | 0.076 | 50% |
       | 0 | 9.3% (9.9) | 2.5% | 3.03 | 0 | 1.2% | 0.118 | 49% |

       - **Rewards hit a ceiling on starving; hunger doesn't:** in 2D the
         starving share levels off at ~9% (per life ~10%) from wage 0.5
         down to 0, the same ceiling wild food alone hit (8.8% at x 0.005);
         below it the shortage shows up as thin bodies (to 2.5%) and lost
         births (none below wage 1.5) instead. Hunger x 1.25 reached 11.5%
         with thin 0.4%. Reading: starving lives collapse and are replaced
         by top-ups, and fewer bites are eaten more efficiently, so cutting
         food can't hold a population much past ~9% starving at this hunger.
       - **4D at wild food x 0.01 barely starves even with no wage** (1.2%
         at wage 0); the wage shows up in fed to mate instead (95% -> 49%).
         So in 4D rewards act on the breeding channel (body) first, the
         channel rung A's 4D n100 gain came through.
       - **Prediction check:** 2D ~9% at 1.5 / 11% near 1.0 / 15-17% at 0
         **missed** (7.5, 8.1, 9.3%: a ceiling); thin 2-4% at 0.5 and below
         partly held (1.2-2.5%); 4D under 1% at every wage held down to 0.1
         (0.9%), missed at 0 (1.2%).
       - **What this means for calibration (open, for 5zorro):** the ~11%
         per-life target came from hunger x 1.25; at fixed hunger, rewards
         can't reach it in 2D. Options: (a) set the 2D work-season target
         under the ceiling (wage 0.5-1.0 gives 8-9%, between where
         selection switched on, ~6.7%, and the ~11% where it was +0.02);
         (b) calibrate on two measures, starving (survival channel) and fed
         to mate (breeding channel), since 4D responds through the second;
         (c) cut wild food and wage together and see whether the ceiling
         moves. Births vanish in 2D below wage 1.5 in every option so far.
     - **Decided (5zorro, 2026-11-19, after the second compaction):**
       - **Relationships are the product, not a world:** "learning
         relationships is most important as it would allow a quick flag
         change and a 20 min run to get a bunch of high quality brains."
         5zorro isn't "married to any individual world setup", so the
         calibration runs look for patterns, not only a setting (DESIGN
         "Relationships first").
       - **Seasons match on two measures:** the same starving share and the
         same fed to mate in the naive reference (options b and c together:
         two knobs, wild food and wage, for two targets).
       - **No skipped steps:** recalibrate in the training world first, then
         calibrate on the two measures, then train rung A with good brains.
       - **Kept for later, as a baseline for a new map:** the quick route
         (train at the first wage past where selection switches on; 2D wild
         food x 0.01, wage 1.0, 8.1% starving) may make a good relationship
         baseline when training on a new map: how much selection one cheap
         setting buys before a full calibration.
     - **Recalibration in the training world (step 1).** `o2_calibrate.py
       --nursery --grid`: nursery rules (`collapse_age_penalty` 600, as
       training), a grid of wild food x {0.02, 0.01, 0.005, 0.002} by wage
       {2.5, 1.5, 1, 0.5, 0}, 2D (2 pools) and 4D (4 pools), 3 seeds x 10k
       ticks. Starving share is read **per life** from here on (what
       selection sees); per NPC-tick stays as a column. New columns test the
       ceiling's cause: per-life starving by origin (born, hall copy,
       living copy, starting brain) and turnover (lives ended per 1,000
       NPC-ticks). The same grid under play rules gives the rule's effect
       (the earlier play-rules points are on it).
     - **Prediction (AI-LLM, before the run):**
       - Nursery rules starve 0.5-2 points less per life than play rules at
         the same food and wage (a collapse ages an NPC twice as much, so
         starving lives end sooner); the 2D ceiling stays, lower (~8-9% per
         life).
       - If turnover sets the ceiling, turnover keeps rising with lower
         wage after starving levels off.
       - Top-up copies starve more per life than born lives (~1.5x): births
         come from parents fed enough to mate.
       - 2D: wild food and wage trade along one line (a fixed amount of
         wage replaces a fixed amount of wild food) for both measures; the
         ceiling holds at every food level.
       - 4D: starving above 1% only at wild food x 0.002 with wage 0.5 or
         less; fed to mate falls with wage at every food level (the 4D
         channel).
     - **Grid results (2026-11-19;** `o2_calibrate.py --report-only --csv
       runs/o2-calibrate-grid.json`**).** Starving per life / fed to mate,
       mean of pools and seeds:

       | 2D wild food | wage 2.5 | 1.5 | 1 | 0.5 | 0 |
       |---|---|---|---|---|---|
       | x 0.02 | 4.7% / 22% | 6.3 / 9.6 | 6.7 / 8.8 | 6.7 / 6.8 | 7.8 / 6.3 |
       | x 0.01 | 7.2 / 10.5 | 7.5 / 5.0 | 8.6 / 3.6 | 8.5 / 3.6 | 9.2 / 2.7 |
       | x 0.005 | 8.5 / 4.8 | 9.0 / 1.2 | 9.2 / 0.5 | 9.4 / 0.6 | 10.0 / 0.5 |
       | x 0.002 | 6.3 / 1.2 | 6.1 / 0.1 | 5.8 / 0.03 | 5.9 / 0.04 | 5.6 / 0.04 |

       | 4D wild food | wage 2.5 | 1.5 | 1 | 0.5 | 0 |
       |---|---|---|---|---|---|
       | x 0.02 | 0 / 94% | 0 / 94 | 0 / 89 | 0.08 / 83 | 1.2 / 75 |
       | x 0.01 | 0 / 95 | 0 / 82 | 0.03 / 72 | 0.23 / 57 | 2.1 / 49 |
       | x 0.005 | 0 / 85 | 0.02 / 57 | 0.24 / 38 | 1.5 / 25 | 4.1 / 18 |
       | x 0.002 | 0 / 63 | 0.45 / 20 | 2.2 / 8.9 | 4.2 / 4.4 | 4.5 / 2.8 |

       - **Starving share peaks, then falls; fed to mate only falls.** 2D
         starving per life tops out at ~10% (x 0.005, wage 0), then drops to
         ~6% at x 0.002, where thin bodies reach 16-25% and hunger causes
         only 18-30% of collapses (the shortage moves into body). So one
         starving share can mean a lean world or a famine; fed to mate is
         monotone in both knobs in both dimensions.
       - **Reading: the collapse rule sets the ceiling** (arithmetic, not yet
         tested). A collapse tops nutrients up to `collapse_nutrient_floor`
         0.4 and leaves health 0.5. An NPC that never eats then spends
         (0.4 - 0.1) / `nutrient_decay` ticks above `starving_threshold`
         (2D 100, 4D 278) and 0.5 / `starvation_damage` = 25 ticks starving
         before the next collapse: at most 20% starving in 2D, 8.3% in 4D.
         The observed peaks are about half of each (10.0%, 4.5%; ratio 2.2
         vs 2.4 predicted). If it holds, starving share should be read as a
         fraction of its dimension's ceiling, a normalized unit, and it
         explains why hunger x k reached past the rewards' ceiling (more
         hunger shortens the refill and raises the ceiling; rewards can't).
       - **Nursery rules barely matter:** per life at x 0.01 they starve
         0.1-1.2 points less than play rules (7.2 vs 7.3, 7.5 vs 8.1, 8.6 vs
         8.8, 8.5 vs 9.7, 9.2 vs 9.9). Doubling the collapse age penalty
         hardly moves the reference, which is good for portability.
       - **Turnover keeps rising after starving tops out** (2D 0.86 -> 2.9
         lives ended per 1,000 NPC-ticks across the grid).
       - **Born, hall-copy and living-copy lives starve alike** (e.g. x 0.01
         wage 2.5: 7.5 / 7.2 / 7.2%); no starting brain lives into the late
         half under nursery rules.
       - **The pools agree:** within ~0.4 points (2D) and ~0.6 points (4D)
         at the same cell, so the reference is stable.
       - **Wild food and wage trade at different rates for the two
         measures:** a halving of wild food is worth (linear fit, log2 food
         and wage) 2D 1.65 wage units for starving and 1.26 for fed to mate
         (R^2 0.94, 0.82); 4D 0.55 and 1.05 (R^2 0.67, 0.93). Two knobs can
         aim at two targets, but in 2D the two directions are close (badly
         conditioned: small noise moves the solution a lot); in 4D they
         differ about 2x.
       - **Prediction check:** nursery 0.5-2 points less partly held
         (0.1-1.2); the ceiling stays held, at ~10% per life (a little above
         8-9%), but past it starving falls (not predicted); turnover rising
         held; top-ups 1.5x born **missed** (alike); one trade line per
         measure held roughly, with different rates per measure; 4D over 1%
         only at x 0.002 and wage <= 0.5 **missed** (also at x 0.005 with
         wage <= 0.5, x 0.002 with wage 1, and wage 0 at every food); 4D fed
         to mate falling with wage at every food held.
       - **Next (proposed, for 5zorro):** test the collapse-floor reading
         with a flag before calibrating on it: `collapse_nutrient_floor`
         0.25 / 0.4 / 0.55 at the peak cells (2D x 0.005 wage 0, 4D x 0.002
         wage 0). The reading predicts never-eater ceilings 2D 33 / 20 / 14%
         and 4D 15 / 8.3 / 5.7%, and observed peaks near half of those (4D
         figures corrected when the ceiling was coded).
     - **Collapse-floor test (5zorro, 2026-11-19: "Yes, test it").**
       `o2_calibrate.py --nursery --set collapse_nutrient_floor=F` at the
       peak cells (2D wild food x 0.005 wage 0, 4D x 0.002 wage 0), F in
       {0.25, 0.4, 0.55}, 6 seeds x 10k ticks per pool. Rows now carry the
       never-eater ceiling, `ceiling` = (h / d) / (h / d + (F - t) / n) with
       h `collapse_health`, d `starvation_damage`, t `starving_threshold`, n
       `nutrient_decay`, and `starving_norm` = starving per life / ceiling.
       A caveat found while setting it up: idle NPCs get hungry 2.5x faster
       (`idle_hunger_multiplier`), so an idle never-eater's ceiling is
       higher (2D 38% at F 0.4); the column uses the walking one.
     - **Prediction (AI-LLM, before the run):** if the floor sets the
       ceiling, starving per life follows it: 2D ~17 / 10 / 7%, 4D ~7.5 / 4.5
       / 3% at F 0.25 / 0.4 / 0.55, and `starving_norm` stays near 0.5 in
       every cell (within 0.1). If starving barely moves with F, the
       reading is wrong and something else (top-up turnover, bite
       efficiency) sets the ceiling. Lower F should also raise collapses and
       turnover (shorter fed spell) and leave fed to mate almost unchanged
       (collapsed NPCs aren't the ones near mating mass).
     - **Collapse-floor results (2026-11-19;** `runs/o2-floor-{2d,4d}-F.json`**).**
       Starving per life (sd over pools x seeds), never-eater ceiling,
       normalized:

       | | F 0.25 | F 0.4 | F 0.55 |
       |---|---|---|---|
       | 2D starving per life | 12.8% (0.6) | 9.9% (0.3) | 9.4% (0.4) |
       | 2D ceiling / normalized | 33% / 0.38 | 20% / 0.49 | 25% / 0.38 |
       | 4D starving per life | 5.7% (0.4) | 4.5% (0.3) | 4.2% (0.3) |
       | 4D ceiling / normalized | 15% / 0.38 | 8.3% / 0.54 | 10.7% / 0.39 |
       | 2D / 4D collapses per 1k | 4.33 / 1.07 | 3.75 / 0.96 | 3.41 / 0.92 |
       | 2D / 4D turnover | 2.10 / 0.92 | 1.83 / 0.84 | 1.67 / 0.80 |

       - **The floor is part of the cause, not all of it.** Lowering it
         raises starving clearly (2D +2.9 points, 4D +1.3, 5-10 sd);
         raising it barely lowers it (-0.5, -0.2). Collapses and turnover
         fall as the floor rises; fed to mate doesn't move (2D 0.4%, 4D
         2.8%).
       - **Healing, found while reading the results:** the engines heal
         only while the lowest nutrient is above 0.4 (hard-coded in both).
         Above a floor of 0.4 a woken NPC heals before it gets hungry again,
         so its next starving spell is longer (2D F 0.55: health 1.0, 50
         ticks, not 25). The ceiling column now counts this; the F 0.55
         ceilings above use it (the first version said 14% / 5.7%). This
         is a correction after seeing the data, so it's a reading, not a
         confirmed prediction.
       - **The normalized share matches across dimensions at every floor**
         (0.38 / 0.38, 0.49 / 0.54, 0.38 / 0.39), and the earlier grid
         peaks agree (0.50 / 0.54 at F 0.4). It isn't constant across
         floors (F 0.4 sits higher in both), so "half the ceiling" is too
         simple, but dividing by the ceiling does put 2D and 4D on one
         scale: the normalization 5zorro asked for, at least for the peak.
       - **Prediction check:** starving follows the floor held in
         direction and missed in size (2D 12.8 / 9.9 / 9.4 vs 17 / 10 / 7;
         4D 5.7 / 4.5 / 4.2 vs 7.5 / 4.5 / 3); normalized within 0.1 of 0.5
         **missed** with the walking ceiling (0.38-0.74), roughly held with
         the healing-aware one (0.38-0.54); collapses and turnover up at the
         lower floor held; fed to mate unchanged held.
       - **What it means for calibration:** starving share has a
         dimension-free scale (share of the never-eater ceiling), but it
         saturates near ~0.4-0.5 of it at these rules, so it can only
         separate settings below the peak. Fed to mate keeps separating
         them. Calibrating on both stays the plan, inside the monotone
         region (2D wild food x 0.005 and up).
       - **Gap:** the heal threshold 0.4 is a magic number in both engines
         (`sim/simulation.py` `_metabolize`, `sim/reference.py`); a Config
         field would make it a flag, but that's a rule change (both
         engines, fingerprints) for 5zorro to approve.
     - **Step 2: calibration on two measures (5zorro, 2026-11-19: "Yes,
       start step 2").** `scripts/o2_target.py` reads the grid, interpolates
       normalized starving (starving per life / never-eater ceiling) and fed
       to mate (bilinear in log2 wild food and wage, inside the range where
       starving rises: 2D x 0.005 and up, 4D x 0.002 and up) and finds the
       setting nearest a target, with the spread of settings within
       tolerance (0.03 normalized, 2 points fed).
       - **Which targets both dimensions reach:** in 2D the two measures
         move almost together (wild food and wage act nearly as one knob),
         so 2D reaches only a curve: (0.23, 22%) at the rich end, (0.31,
         10%), (0.35, 8%), (0.40, 5%), up to the peak ~0.5 with fed near 0.
         4D reaches a whole area, so any point on 2D's curve is a common
         target; choosing one is choosing how hard. At (0.35, 8%) 2D's
         settings within tolerance span wage 0.2-2.5 (the near-single knob);
         4D's span wage 0.72-0.89.
       - **Two targets to confirm** (the AI-LLM's pick, a flag to move):
         **gentle** (0.25, 22%), where 2D still has births (~12% of new
         NPCs); **harder** (0.35, 8%), 2D ~7% starving per life, past where
         selection switched on (4.8-6.7%) and below the peak. Solved
         settings: gentle 2D wild food x 0.0192 wage 2.5 (grid edge), 4D x
         0.00458 wage 0.43; harder 2D x 0.0123 wage 1.72, 4D x 0.00205 wage
         0.82. Confirmation: `o2_calibrate.py --nursery` at each, 6 seeds x
         10k ticks.
       - **Prediction (AI-LLM, before the run):** 4D lands within 1.5x
         tolerance of both targets (|normalized error| <= 0.045, fed <= 3
         points); 2D lands within tolerance on normalized starving and fed
         together (they move as one); births: gentle 2D ~10% of new NPCs,
         4D ~1%; harder ~0 in both. The confirmation is the "flag change
         and a 20-minute run" workflow itself: if it holds, a new world
         needs one grid and one confirmation.
     - **Confirmation results (2026-11-19;** `runs/o2-target-{gentle,harder}-{2d,4d}.json`**).**
       Mean over pools x 6 seeds (per-run sd in brackets):

       | | normalized starving | fed to mate | starving per life | births | collapses / 1k | turnover |
       |---|---|---|---|---|---|---|
       | gentle target | 0.25 | 22% | | | | |
       | 2D | 0.283 (0.045) | 21.3% (4.8) | 5.7% | 8.4% | 1.08 | 0.90 |
       | 4D | 0.268 (0.056) | 19.3% (3.4) | 2.2% | 0.2% | 0.11 | 0.57 |
       | harder target | 0.35 | 8% | | | | |
       | 2D | 0.370 (0.049) | 9.0% (4.0) | 7.4% | 1.4% | 1.63 | 1.04 |
       | 4D | 0.375 (0.054) | 6.8% (1.9) | 3.1% | 0 | 0.26 | 0.61 |

       - **The workflow works:** one grid plus the solver put both
         dimensions within 0.035 normalized and 3 points fed of both
         targets on the first try; the pools agree (4D pools 0.22-0.30 and
         0.35-0.40 normalized).
       - **A small bias:** normalized starving came out 0.02-0.03 above the
         target in all four cells (about 2 standard errors each, same sign
         every time). Likely the bilinear interpolation on a curved surface,
         or seeds 3-5 being a little harder than the grid's 0-2; a second
         solve on a finer local grid would remove it if it matters.
       - **One run is noisy:** a single seed's normalized starving varies by
         ~0.05 (sd), so a target is read from at least pools x 6 seeds.
       - **Matched on both measures, collapses still differ ~6-10x**
         (2D 1.08 vs 4D 0.11 at gentle; 1.63 vs 0.26 at harder), more than
         the ~2.4x of the never-eater cycle lengths. The top-up tournament
         scores collapse rate, so the top-up channel of selection is much
         weaker in 4D at the same hardness. Open: whether a third measure
         (or the collapse rate itself) belongs in the calibration.
       - **Prediction check:** 4D within 1.5x tolerance held (gentle +0.018
         / -2.7 points, harder +0.025 / -1.2); 2D within tolerance held at
         harder (+0.020 / +1.0), missed by a hair at gentle (normalized
         +0.033 vs 0.03; fed -0.7 points held); births gentle 2D ~10%
         held (8.4%), 4D ~1% roughly (0.2%), harder ~0 held (1.4%, 0).
     - **Step 3: rung A at both targets (5zorro, 2026-11-19: "Yes, both").**
       `o2_rung_a.py` per dimension and target (each its own `--out` and
       `--csv`): gentle 2D `--food 0.0192 --wage 2.5`, 4D `--food 0.00458
       --wage 0.43`; harder 2D `--food 0.0123 --wage 1.72`, 4D `--food
       0.00205 --wage 0.82`. Rung A and control nurseries (3 nursery seeds
       per pool, 60k ticks, nursery rules), scored with naive in the play
       world at the same setting (5 seeds x 10k). Out:
       `snapshots/o2a-{gentle,harder}-{2d,4d}`,
       `runs/o2-rung-a-{gentle,harder}-{2d,4d}.json`. Note: gentle 2D is
       almost the first rung A run's 2D setting (x 0.02, wage 2.5).
     - **Prediction (AI-LLM, before the run):** the gain in optional
       attendance (rung A minus control, by nursery) grows with hardness
       in both dimensions, and stays small because 4D loses its breeding
       channel at both targets:
       - 2D gentle: like the first run, no gain (|mean| < 0.03).
       - 2D harder: a small gain, +0.02 to +0.08, up in at least 4 of 6
         nurseries (the floor probe's differential was ~+0.015 at this
         starving level).
       - 4D gentle: no clear gain (mean < +0.05); pool n100 does not repeat
         its first-run jump (0.52-0.60), since births are ~0 here.
       - 4D harder: at most a small gain (< +0.05); collapses are too rare
         (0.26 per 1k) for the top-up tournament to see attendance.
       - If 4D does gain without births, top-ups carry selection there too
         and the collapse-rate gap matters less than it looks.
     - **Step 3 results (2026-11-19;** `o2_rung_a.py --report-only --csv
       runs/o2-rung-a-{gentle,harder}-{2d,4d}.json`**).** Optional
       attendance; change = mean over nurseries, then nurseries down / up:

       | | naive | control | rung A | A - control | A - naive |
       |---|---|---|---|---|---|
       | 2D gentle | 0.224 | 0.232 | 0.184 | -0.048 (5/1) | -0.039 |
       | 2D harder | 0.175 | 0.238 | 0.239 | +0.001 (4/2) | +0.064 |
       | 4D gentle | 0.079 | 0.083 | 0.082 | -0.001 (8/4) | +0.003 |
       | 4D harder | 0.077 | 0.083 | 0.084 | +0.001 (6/6) | +0.007 |

       - **No selection for attendance at either target, in either
         dimension.** Matching hardness didn't create it. 4D is flat to the
         third decimal; 4D births are 0 in every arm, as calibrated.
       - **Where 2D trained brains attend more than naive (harder +0.06),
         the control nurseries do too** (no work in training): scarce-food
         training moves attendance as a side effect, not selection at work.
       - **2D nurseries vary a lot** (control 0.11-0.37 at gentle), and one
         harder rung A nursery (pool n101, seed 200) jumped to 0.535 while
         its siblings stayed at 0.15-0.19: like 4D pool n100's jump in the
         first run, a rare event, not a trend.
       - **Prediction check:** 2D gentle no gain **missed** slightly (-0.048,
         5 of 6 down); 2D harder +0.02-0.08 **missed** (+0.001); 4D gentle
         no gain held, n100 no repeat held; 4D harder < +0.05 held.
       - **Reading (to measure, not assumed):** selection needs a payoff
         gradient, a life that attends more must collapse less or breed
         more than one that doesn't, by more than the noise between lives.
         Hardness raises the stakes of every tick but not necessarily the
         payoff of the optional ticks (the forced half already delivers the
         wage share ~0.4 to everyone). Two causes are open: (1) the payoff
         gradient is too small at these settings; (2) attendance is a rare
         discovery (search), as the two jumps suggest. The floor probe
         measures (1) directly on these nurseries (`o2_floor.py
         --snapshots snapshots/o2a-harder-2d`, as trained): attendance vs
         collapse rate and offspring within each nursery.
     - **Payoff probe (5zorro, 2026-11-20: "Yes, measure it").** `o2_floor.py`
       on each target's rung A nurseries as trained (2D 6, 4D 12 with the new
       `--all-4d`), 20k ticks each: per finished life, optional attendance
       vs collapses per 1,000 ticks (what top-ups score), offspring and
       shortfall. Payoff = the collapse-rate gap between the low and high
       attendance quarters, as a share of the between-life spread (sd).
     - **Prediction (AI-LLM, before the run):** attending barely pays.
       2D: within-nursery Spearman of attendance with collapse rate within
       +-0.1, the quarter gap under 0.3 sd, selection differential under
       +0.01 at both targets; high attenders starve about as much as low
       ones (within 1 point): the wage paid for optional ticks is worth
       about what those ticks would forage. 4D: most lives never collapse
       (0.1-0.26 per 1k), so rho and the differential are ~0 whatever
       attendance pays. If 2D shows a clear gap (> 0.5 sd) instead, the
       payoff is there and the null comes from search.
     - **Payoff results (2026-11-20;** `runs/o2-payoff-{gentle,harder}-{2d,4d}.json`**),
       read within each nursery** (quarter gaps over the nursery's sd,
       Spearman and differential per nursery, then averaged):

       | | collapse rate gap | body gap | lifetime gap | rho (rate) | differential (nurseries up) |
       |---|---|---|---|---|---|
       | 2D gentle | 0.06 sd | 0.43 sd | 0.01 sd | -0.03 | +0.013 (4/6) |
       | 2D harder | 0.33 | 0.54 | 0.35 | -0.14 | +0.018 (6/6) |
       | 4D gentle | 0.37 | 0.54 | 0.42 | -0.14 | +0.002 (8/12) |
       | 4D harder | 0.42 | 0.50 | 0.53 | -0.21 | +0.014 (12/12) |

       (Gaps: high-attendance quarter better than low by that many sd: fewer
       collapses, more body, longer life.)
       - **Attending pays, moderately, and selection sees it:** at the harder
         target high attenders collapse less, carry more body and live
         longer (0.3-0.5 sd), and the selection differential is positive in
         every nursery (2D 6/6, 4D 12/12). Gentle 2D is the exception (no
         collapse gap, though body still is).
       - **So the null is in the response, not the selection.** Over 60k
         ticks (~60 turnovers of a population of 30), a differential of
         ~+0.015 per turnover would add ~+0.9 x heritability to attendance;
         rung A moved it ~0. Attendance looks barely heritable as
         measured: copies are mutated (lineage-adaptive, 30 per child), the
         untraceable living copies are 40-60% of new NPCs, and an NPC's
         attendance may mostly reflect where it happens to be (attendance
         sd is small in 4D: 0.08 +- 0.05).
       - **Correction to earlier floor-probe numbers:** the differentials
         were pooled across nurseries, which mixes in differences between
         nurseries. Within nursery: the first floor probe's 2D was +0.010
         (4/6 up), not -0.002; 4D n100 +0.059 (unchanged); the 2D ladder
         +0.019 / +0.027 / +0.037 / +0.040 / +0.041 at hunger x 1 / 1.25 /
         1.5 / 2 / 3 (pooled said +0.015 / +0.022 / +0.043 / +0.037 /
         +0.077), so the ladder levels off after x 1.5. The plain
         `o2_floor` report still pools; read within nursery.
       - **Prediction check:** 2D gentle "barely pays" held on collapses
         (0.06 sd, rho -0.03), not on body (0.43 sd); 2D harder **missed**
         (0.33 sd, rho -0.14, differential +0.018 > 0.01); 4D "~0 whatever
         attendance pays" **missed** (the clearest payoff: 0.42 sd, rho
         -0.21, 12/12 up). The fallback case held instead: payoff is there,
         the null comes from search or transmission.
       - **Next (proposed):** measure heritability: pair each traceable new
         NPC (hall copies carry `source`) with its source's attendance and
         regress within nursery; and repeatability: play the same brain
         twice in different spots. If both are near 0, attendance is
         situational, and the occupation layer (5zorro's managed nets) or a
         sense that makes the post legible is the lever, not selection
         pressure.
     - **Soil around the outhouses (5zorro asked, 2026-11-20; one trained
       harder nursery per dimension at 60k ticks).** Outhouse poop stays put
       (`poop_diffusion` 0), turns into soil there at 1% a tick, and soil
       diffusion (0.1) spreads it outward, so it is redistributed, slowly
       and locally: 2D soil per cell 2.85 at the outhouses, 2.26 within 2
       cells, 1.25 beyond 10 (4D 1.26 vs 1.07). Food is the reverse: 2D
       0.003-0.05 per cell within 5 cells of an outhouse vs 0.28 beyond 10
       (grazed by the workers, or the patches lie elsewhere; not checked).
       So workplaces sit in a fertile but eaten-out zone.
     - **Luck in O2's hall of fame (5zorro asked, 2026-11-20).** O2 training
       uses the plain track-record hall of fame: trials off, no arena race.
       M2's arena (`scripts/arena.py`, slice R14) raced entries on shared
       scenarios (common random numbers) and found one untested life only
       15-45% quality after ~60k ticks; the 4D M2 pools came from its
       persist arm. In rung A, attendance explains only ~2-4% of the
       spread in collapse rate (rho -0.14 to -0.21), so the hall's merit is
       mostly luck and other traits with respect to attendance. A race in
       rung A's world on shared scenarios is a candidate lever, next to
       heritability.
     - **Races (5zorro, 2026-11-20).** "having the race would allow us to
       really see if the 'one off nursery' that gets good survivability is a
       good consistent long term hall of fame. If we can prove that on only
       a few nurseries then we have a huge amount of progress." And: "if we
       are not using foraging as any kind of measure, we could simply
       measure and/train based on only races." Races need "both wages and
       mating"; 5zorro prefers **head to head as a contest** ("4 brains at
       the start and the first to breed wins") with "extra points for the
       similarity factor choices" (so that "we dont accidentally break the
       neural nets by breeding with a dissimilar net").
       - **Step 1, built: `scripts/o2_race.py` (measurement, no rule
         change).** Every hall-of-fame entry of each nursery in a group (one
         setting) plays the same 6 scenarios (common random numbers) as a
         clonal world of 30 founders, 1,200 ticks, rung A's world with wages
         and mating on, collapse aging off. Per brain: optional attendance,
         collapses, fed to mate; the brains x scenarios variance split says
         how much is the brain. `--naive` races the source M2 pools' halls
         (work senses added at zero weight).
       - **Smoke run, seen before the prediction** (2D harder, pool n101,
         2 scenarios): the jumper nursery's hall (seed 200) attends 0.60,
         all 20 entries above the median, fed to mate 0.29; its sibling
         (seed 201) 0.19 and the naive pool 0.15. Attendance is ~99% the
         brain in clonal worlds.
       - **Prediction (AI-LLM, before the full runs; the 4D group is
         unseen):** the 4D first-run n100 nurseries (attendance 0.52-0.60 in
         scoring) race at 0.4-0.6 with >= 80% of entries above the group
         median, the other pools' rung A halls near naive (~0.1-0.15);
         attendance r (brain share) > 0.9 in both dimensions; brain-level
         attendance vs fed to mate clearly positive (> +0.4), vs collapses
         weakly negative (-0.1 to -0.4); the hall's own merit doesn't rank
         attendance (|Spearman| < 0.3 within nursery).
       - **Head to head with similarity (design question for 5zorro, not
         built):** clones score a brain by when its clones first breed, on
         each shared scenario, against every other brain's time there (rank
         per scenario, averaged); luck is equal and identical clones can't
         break each other by crossover, so they test feeding and finding a
         mate but not mate choice. Head to head (4 different brains, first
         birth wins the heat) tests mate choice but whom a brain meets
         changes its odds, so it needs more heats. Two cautions: (1) "extra
         points" for similar-mate choices rewards a behavior in fitness
         (rule 6; openitems' own similarity note: "make the cost a world law
         at birth, not a behavior penalty"); the alternative is to let the
         child carry the cost: the heat's winner is the first birth whose
         child does well (e.g. the child's own race), so a mismatched cross
         loses by itself. (2) Neuroevolution's "competing conventions"
         problem (crossing dissimilar nets breaks them; NEAT's speciation
         answer, Stanley & Miikkulainen 2002, from memory) argues for
         similar mates, while inbreeding argues against identical ones; the
         openitems note planned kin avoidance, the opposite pull.
     - **Race results (2026-11-20;** `o2_race.py --report-only --csv
       runs/o2-race-{4d-first,2d-harder}.json`**).** Each nursery's 20
       hall-of-fame entries (naive pools: 10) x 6 shared scenarios:

       | nursery | race attendance | best entry | entries above median | fed to mate | collapses / 1k |
       |---|---|---|---|---|---|
       | 4D first run (x 0.02, wage 2.5): n100 seed 200 | 0.353 | 0.766 | 95% | 0.63 | 0.016 |
       | n100 seed 201 | 0.486 | 0.830 | 100% | 0.64 | 0.003 |
       | n100 seed 202 | 0.222 | 0.578 | 70% | 0.75 | 0.009 |
       | other 9 rung A nurseries | 0.130-0.145 | <= 0.17 | 5-75% | 0.96-1.00 | 0 |
       | naive pools | 0.129-0.157 | <= 0.19 | | 0.97-1.00 | 0 |
       | 2D harder: n101 seed 200 | 0.627 | 0.781 | 100% | 0.33 | 1.47 |
       | n100 seed 200 | 0.318 | 0.523 | 95% | 0.27 | 1.82 |
       | other 4 rung A nurseries | 0.133-0.210 | <= 0.26 | 0-90% | 0.10-0.24 | 1.15-1.75 |
       | naive pools | 0.175-0.188 | <= 0.26 | | 0.11-0.15 | 1.81-1.94 |

       - **The one-off nurseries are consistent halls of fame, not lucky
         ones.** Their entries attend far above everyone else's on every
         shared scenario, and 70-100% of them are above the group median.
         5 of 18 rung A nurseries raced hold such a hall (4D: all three of
         pool n100's in the first run; 2D harder: two, one of them, n100 seed
         200, not flagged by the noisier play scoring).
       - **Attendance is almost all brain:** its brain share of one scenario
         is 0.96 (4D) and 0.98 (2D), so one scenario ranks brains; collapses
         are mostly luck (2D r 0.51 with shared luck cancelled, 0.37 alone:
         ~4 shared scenarios for a reliable rank); fed to mate is 0.90-0.96.
       - **With luck removed, attendance pays in 2D but not in the rich 4D
         world:** brain means, attendance vs fed to mate 2D +0.59, 4D -0.26;
         vs collapses 2D +0.40 (high attenders collapse more, cause not
         read), 4D ~0 (nothing collapses at x 0.02, wage 2.5). In 4D the
         jumpers' clones are fed to mate 0.63-0.75 against ~1.0 for the rest:
         at that setting attending cost breeding mass in a clonal world
         (in the first run's mixed nurseries they bred 2.7x naive; open).
       - **The hall's merit doesn't rank attendance consistently** (within
         nursery Spearman of merit with race attendance -0.44 to +0.53; in
         4D, merit vs collapses is meaningless: collapses are all 0).
       - **So the bottleneck is discovery, and selection keeps what it
         finds:** a jump, once made, fills the whole hall; jumps are rare
         (5 of 18). That supports 5zorro's plan: many cheap nurseries, a
         race to find the halls that jumped, keep those (and later, train by
         races).
       - **Prediction check:** 4D n100 at 0.4-0.6 with >= 80% above median
         partly held (0.22-0.49; 70-100%); others near naive held; brain
         share of attendance > 0.9 held (0.96, 0.98); attendance vs fed >
         +0.4 held in 2D (+0.59), **missed** in 4D (-0.26); vs collapses -0.1
         to -0.4 held in 4D only trivially (-0.10, no collapses), **missed**
         in 2D (+0.40); merit not ranking attendance held in sign, not in
         size (several nurseries |rho| 0.4-0.5).
       - **Not yet tested: "long term".** These halls are 60k-tick snapshots;
         whether a jumper hall keeps the trait if its nursery runs on (and
         whether siblings ever jump later) needs the nurseries continued and
         raced again.
     - **Race surprises (5zorro, 2026-11-20: "those two surprises seem
       interesting").** 5zorro's readings: 2D, "if [breeding] occurs at the
       beginning of a 'weekend' then the child and the parents will
       collapse before the next shift"; 4D, "soil diffusion making foraging
       remaining really viable around the occupation posts".
       `scripts/o2_surprise.py` races chosen halls (10 entries x 6 shared
       scenarios, clonal, 1,200 ticks) under rule variants and records each
       founder birth's place in the day (on shift, or the first / second
       half of the off-shift stretch) and whether that parent collapses
       before its next shift, against off-shift stretches with no birth;
       children's collapses in their first 300 ticks; collapse causes; wage
       food's share of food eaten; wild food standing within 3 steps of a
       post vs elsewhere; fed to mate at the usual bar (1.2) in every
       variant. Variants: 2D `reproduce_min_mass=99` (no births); 4D
       `soil_diffusion=0` and no births. Halls: 2D harder jumpers (n101 and
       n100 seed 200) vs siblings (seed 202); 4D first-run jumpers (n100
       seeds 201, 200) vs n101 and n102 seed 200.
     - **Smoke run, seen before the prediction** (2D, 2 entries x 2
       scenarios): the jumper collapses more with births off too (1.69 vs
       1.13); stretches with no birth collapse more often for the jumper
       (0.43 vs 0.25); collapses are ~85% nutrient starvation; wild food
       near the posts is ~40% of far food.
     - **Prediction (AI-LLM, before the full runs; 4D unseen):**
       - 2D: most (>= 80%) of the attenders' extra collapses remain with
         births off, so breeding isn't the main cause; a birth early in the
         off-shift stretch doesn't raise the parent's collapse chance above
         a no-birth stretch (well-fed NPCs breed). Attenders' collapses are
         nutrient starvation: the wage meal goes wholly into body (so they
         are fed to mate) but fixes only part of the nutrient deficit, and
         standing at the post forgoes foraging where food is richer.
       - 4D: the jumpers' lower fed to mate comes from breeding (they breed
         more; with births off their fed to mate rises to within 0.05 of the
         siblings'); `soil_diffusion=0` moves the fed-to-mate gap by < 0.05,
         because in a 1,200-tick race the soil halo has little time to form
         (poop turns to soil at 1% a tick); wild food near 4D posts is no
         richer than elsewhere (ratio <= 1).
     - **Surprise results (2026-11-20;** `o2_surprise.py --report-only --csv
       runs/o2-surprise-{2d,4d}.json`**).** 10 entries x 6 scenarios per
       hall; food eaten counts every NPC in the world (children too):

       | hall | variant | attendance | fed to mate | collapses / 1k | births / 1k | food eaten (wild + wage) | near / far wild food | P(collapse after early birth) / no birth |
       |---|---|---|---|---|---|---|---|---|
       | 2D jumper n101 | base | 0.64 | 0.34 | 1.55 | 0.09 | 542 (424 + 118) | 0.33 / 0.55 | 0.21 / 0.35 |
       | | no births | 0.65 | 0.35 | 1.48 | 0 | 510 (397 + 113) | 0.34 / 0.56 | - / 0.33 |
       | 2D jumper n100 | base | 0.32 | 0.26 | 1.74 | 0.04 | 503 (420 + 83) | 0.39 / 0.55 | 0.10 / 0.41 |
       | 2D sibling n101 | base | 0.13 | 0.19 | 1.09 | 0.07 | 404 (338 + 66) | 0.50 / 0.63 | 0.02 / 0.24 |
       | 2D sibling n100 | base | 0.13 | 0.09 | 1.50 | 0.03 | 336 (274 + 62) | 0.59 / 0.65 | 0.07 / 0.31 |
       | 4D jumper n100 s201 | base | 0.47 | 0.63 | 0.002 | 2.21 | 509 (272 + 237) | 0.067 / 0.082 | 0 / 0 |
       | | no soil diffusion | 0.47 | 0.64 | 0.003 | 2.20 | 508 | 0.067 / 0.082 | |
       | | no births | 0.53 | 0.90 | 0.004 | 0 | 258 (102 + 156) | 0.079 / 0.087 | |
       | 4D jumper n100 s200 | base / no births | 0.42 / 0.48 | 0.59 / 0.89 | 0.02 | 2.27 / 0 | 471 / 243 | 0.069 / 0.083 | |
       | 4D siblings n101, n102 | base | 0.13-0.14 | 0.97-1.00 | 0 | 0.002-0.011 | 280-335 | 0.07-0.08 / 0.08 | |

       - **4D: attending is how they find mates.** The jumpers' clones breed
         ~200x as often as their siblings' (2.2 vs 0.002-0.011 births per
         1,000 founder-ticks), half the births on shift at the post; with
         births off, their fed to mate rises from 0.59-0.63 to 0.89-0.90.
         So the "less fed to mate" was body spent on children. Soil
         diffusion off changes nothing in a race (fed 0.634 -> 0.636), and
         wild food near 4D posts is a little scarcer, not richer (0.067 vs
         0.082). This is the 4D payoff of attendance: sparse 4D NPCs meet at
         the post (O2's ring, 5zorro: "will fed workers find mates?": yes).
       - **2D: attenders collapse more from nutrient starvation, not from
         breeding.** With births off, 95% of the jumpers' extra collapses
         remain; a birth early in the off-shift stretch is followed by a
         collapse less often than a stretch with no birth (0.02-0.21 vs
         0.24-0.41: well-fed NPCs breed), and births are rare in 2D races
         (0.03-0.09 per 1,000). 88-98% of their collapses are nutrient
         starvation, yet they eat 25-50% more food than the siblings (more
         wild food and more wage) and are fed to mate more. Reading
         (untested): staying near the post narrows the diet to the post's
         food zone (they eat the area near the posts down to 0.33-0.39 vs
         the siblings' 0.50-0.59), so one nutrient runs low while body
         mass is plentiful. A diet measure (zone types per life, lowest
         nutrient's identity) would test it.
       - **Prediction check:** 2D >= 80% of the gap without births held
         (~95%); no extra collapse after early births held; nutrient
         starvation held (88-98%); "standing at the post forgoes foraging"
         **missed** (attenders eat more wild food, not less). 4D breeding
         explains the fed gap held in direction, missed the size by a little
         (within 0.07-0.11 of the siblings, not 0.05); soil diffusion < 0.05
         held (0.002); near/far <= 1 held (0.82-0.85). 5zorro's two readings:
         the weekend effect isn't seen in these races; soil diffusion doesn't
         matter in a 1,200-tick race (the 60k-tick nurseries' soil halo is
         untested this way).
     - **Why nutrients fall off but calories don't (5zorro asked,
       2026-11-20).** Eating adds the whole bite to body mass, but its
       nutrients are scaled by (1 - satiation) for that food type;
       satiation rises 0.35 per full bite and fades 0.01 a tick, so a third
       bite of the same food in a row gives almost no nutrients (DESIGN
       "Same-food penalty", built for M2: a balanced diet pulls NPCs, and
       later goods, across regions). The wage meal follows the same rule
       (its bites pick the food that best fixes deficits, then pay
       satiation). That fits the 2D surprise: attenders eat plenty
       (calories, body, fed to mate) from the few food types near the post
       and starve on a nutrient. Each food type is already rich in one
       nutrient, so variety would matter without satiation too; satiation
       adds a push to switch patches. Changing it is a rule change (both
       engines, fingerprints, M2 baselines) for 5zorro to decide; not
       changed.
     - **5zorro (2026-11-20): "occupations generally should not be
       rewarding 'requiring long distance travel' so for the foragers, yeah
       that made sense as a design, but for occupationers, it didn't really
       make sense."** Proposed (not built, waiting for 5zorro): a **balanced
       wage meal**, a setting (`meal_satiation`, default on = today): off,
       the wage's bites give full nutrients and add no satiation, like a
       mixed plate, so a worker's diet doesn't depend on travel; foraging
       keeps the same-food penalty. Only worlds with `wage_rule` "meal" are
       touched, so the fingerprint worlds shouldn't move (to check). Caveat:
       the wage is only ~17-22% of a 2D attender's food in the races; the
       rest is wild food near the post, still under satiation, so the wage
       may need to be a larger share too.
     - **5zorro's alternative (2026-11-20): "what if wages are paid by
       filling up their backpack with two different nutrient concentrated
       foods, and they can eat from their inventory at any time?"** What
       exists: an inventory (`carry_capacity` 1.0, total over food types);
       O1's `wage_rule` "clean" already paid food rich in the lowest
       nutrient into it; eating already falls back to the inventory, but
       only when the NPC's cell has no food at all (crumbs count), so a
       worker standing on crumbs at the post eats the crumbs first.
       Proposed shape (not built): `wage_rule` "pack": at each meal break
       the earned wage goes into the inventory, split between the food
       types rich in the worker's two lowest nutrients, up to carry room;
       satiation stays one rule for every food, and alternating two foods
       halves its bite. Open: `carry_capacity` 1.0 caps a wage of 1.7-2.5
       per shift (raise it for O2 worlds, or pay more often); and whether
       eating should pick the better of ground and pack (a change to eating
       for everyone, so a fingerprint re-baseline) or stay ground-first
       (measure how much of the pack gets eaten first). Upside: the wage
       becomes goods the brain decides when to eat, and can later give or
       trade (the economy pillar); a collapse drops it back into the world.
       - **Facts for the design (asked 2026-11-20):** worlds have 3
         nutrients and 3 food types; food type t is 0.9 nutrient t and 0.1
         each other one. Satiation is per food type: a bite of type t adds
         0.35 to its satiation (fading 0.01 a tick) and that bite's
         nutrients are scaled by (1 - satiation). Six bites of one food in a
         row give 1 + 0.65 + 0.30 + 0 + 0 + 0 = 1.95 bites' worth of
         nutrients; alternating two foods gives 1 + 1 + 0.65 + 0.65 + 0.30 +
         0.30 = 3.9, about double (each type gets half the bites).
       - **5zorro: an output to eat from the inventory** ("perhaps we should
         have one of the outputs be 'eat inventory slot x'"). Today's two
         eat outputs (`two_eat_actions`): `eat_most` (the biggest pile here,
         the most mass) and `eat_need` (the food that best fixes deficits
         after satiation); both eat the ground first and the inventory only
         on a bare cell. Options: one output `eat_pack` (from the pack, the
         food that best fixes deficits; +1 output) or one per slot
         (`eat_pack0`-`2`, +3 outputs; the brain picks the food, and it
         already senses its inventory, satiation and nutrients). Outputs
         today: 2D 14, 4D 18. Either is a flag (default off, so fingerprints
         stay). The M2 pools have no such output: they need a new output
         row added at warm start (proposed: zero weights and a very negative
         bias, so the old behavior is unchanged until mutation finds it),
         new code beside `Brain.widen`, which only adds inputs; the M2
         notes say adding `eat_most` needed retrained pools.
       - **Decided (5zorro, 2026-11-20): one output.** Build plan (after the
         long-term run, whose workers have the rules loaded):
         1. `Config.eat_pack_action` (default off): adds `eat_pack` as the
            last action, so every existing output keeps its index; it eats
            one bite from the inventory, the food that best fixes deficits
            after satiation (as `eat_need`, pack only), and is idle on an
            empty pack. Both engines; `tests/test_engines.py` covers it.
         2. Warm start: a brain with one output too few gains a last output
            row with zero weights and bias `new_output_bias` (proposed -2:
            at action temperature 0.5 it starts at ~2% of a zero-logit
            action's weight, so old behavior barely changes and mutation can
            find it).
         3. `wage_rule` "pack": at each meal break the earned wage goes into
            the inventory, split evenly between the food types rich in the
            worker's two lowest nutrients (5zorro: "two different nutrient
            concentrated foods"), up to carry room; what doesn't fit stays
            in the soil (mass conserved). `carry_capacity` (today 1.0) is
            set per world to hold a shift's wage.
         4. Fingerprints must stay (both new settings default off); then
            o2_check's worker vs naive arms and a race, before training.
       - **Built (2026-11-20).** `Config.eat_pack_action`, `new_output_bias`
         (-2), `wage_rule` "pack" (`work.pack`), `Brain.add_output`, the
         warm start in `seed_brains`. Two corrections to the plan while
         building: the new row goes at the action's index, before any
         memory outputs (brain outputs are the actions, then
         `memory_units`), not at the very end; and the pack wage pays at
         meal breaks and the shift's end like "meal". Tests:
         `tests/test_eat_pack.py` (11) and two engine cases ("eat pack, pack
         wage", 2D and 4D with memory slots); 488 pass; fingerprints
         unchanged (2D/3D/4D f64 b78a2617357eea99 / 569944fb5d71ae59 /
         90d126743283c0b7, f32 e35c2916e621d048 / 69fa688efb5f01c4 /
         31b99dfb70416d09). Scripts that set `npc.brain` directly
         (`o2_race`, `o2_surprise`) now add it too (`o2_race.fit`).
     - **Pack check (5zorro, 2026-11-20: "Yes, check it").** (1) `o2_check.py`
       at each dimension's harder target (2D wild food x 0.0123, wage 1.72;
       4D x 0.00205, wage 0.82; outhouses, 5 meal breaks), meal world vs
       pack world (`--set wage_rule=pack,eat_pack_action=true,carry_capacity=2`),
       arms no work / naive / worker; in a pack world the worker arm also
       eats from its pack off shift when its lowest nutrient is under 0.4.
       3 seeds x 10k per M2 pool. (2) `o2_race.py --set ...` races the 2D
       harder halls and the 4D first-run halls in a pack world, against
       their meal-world races (same scenarios).
     - **Smoke run, seen before the prediction** (2D, 1 seed x 600 ticks):
       naive brains take 0.2% of their bites from the pack (the new
       output's bias -2), the worker 21.5%.
     - **Prediction (AI-LLM, before the full runs):**
       - Worker arm, pack vs meal world: fewer collapses (>= 15% fewer in
         2D), a lower share of them from hunger; fed to mate about the same.
       - Naive arm, pack vs meal: worse (more collapses, fewer births): its
         brains rarely eat the pack, so most of the wage sits in packs that
         fill to carry room.
       - So the worker - naive gap is wider in the pack world: there is
         more to select for (attend, then eat the pack).
       - Races of old halls in a pack world: attendance within 0.05 of the
         meal world; the jumper halls' fed-to-mate edge shrinks and their
         collapses rise, since they can't use the wage they earn.
     - **Pack check results (2026-11-20).** Late half, mean over pools x 3
       seeds; meal world -> pack world.

       | arm | collapses | from hunger | fed to mate | births | top-ups |
       |---|---|---|---|---|---|
       | 2D naive | 1.84 -> 2.09 | 0.89 -> 0.85 | 0.066 -> 0.066 | 0.8 -> 0 | 131 -> 139 |
       | 2D worker | 1.20 -> **2.35** | 0.95 -> 0.79 | 0.143 -> 0.233 | 17.3 -> 16.7 | 93 -> 135 |
       | 4D naive | 0.12 -> 0.36 | 0.99 -> 0.83 | 0.072 -> 0.093 | 0 -> 0 | 89 -> 102 |
       | 4D worker | 0.001 -> 0.016 | - -> 0.84 | 0.302 -> 0.344 | 0.7 -> 1.8 | 62 -> 69 |

       `eat_pack` picks: naive 0.1-0.2% of bites, worker 15.4% (2D) and 5.5%
       (4D). **Correction (2026-11-20, later):** that is the new output's
       share, not all pack eating: any eat action eats from the pack on a
       cell without food (`_eat`: ground first, else inventory). Counted
       properly (`o2_rung_a.py` "pack share", 2D smoke run, 2 seeds x 2k),
       naive brains take ~4% of their bites from the pack, ~10x what they
       take with `eat_pack`. Still small: most of a packed wage goes unused.
       Races of the old halls (pack vs meal, same scenarios): 2D attendance
       drops 0.02-0.13 (jumper n101 s200 0.63 -> 0.49, n100 s200 0.32 ->
       0.28), collapses rise in every hall (1.1-1.9 -> 2.0-2.9); 4D jumper
       halls drop 0.07-0.23 (0.35/0.49/0.22 -> 0.24/0.25/0.16), their
       collapses go from ~0.01 to 0.37-0.68 and fed to mate from 0.63-0.75 to
       0.38-0.45; non-jumpers drop ~0.03. Luck removed, attendance vs
       collapses: 2D +0.40 -> +0.69, 4D -0.10 -> +0.29 (higher attenders
       collapse more in the pack world).
     - **Against the prediction:** naive worse in the pack world (right);
       worker collapses fewer (**wrong**: 2x more in 2D, from near 0 to
       0.016 in 4D), though fed to mate rose and a smaller share of
       collapses came from hunger; the worker - naive gap is wider on fed to
       mate and 4D collapses, reversed on 2D collapses; race attendance
       within 0.05 (wrong for the jumpers: they lose 0.07-0.23); jumpers'
       fed edge shrinks and collapses rise (right in 4D and for 2D n100 s200;
       2D n101 s200 keeps its fed edge). Old brains can't use a packed wage
       (they almost never pick the new output), so the jumpers lose what
       attending bought them.
     - **Why does the hand-built worker collapse more?** Its pack rule is
       mine and crude: it eats the pack only off shift, and only below
       lowest nutrient 0.4. A 100-tick shift costs ~0.3 of a nutrient, so a
       worker that starts a shift near 0.4 ends it under the starving line
       (0.1), while in the meal world 5 meals feed it during the shift.
       Probe: 2D pack world, worker arm only, `--pack-on-shift` and
       `--pack-hunger` (eating doesn't move it off the post):
       (a) on shift too, 0.4; (b) on shift too, 0.6; (c) off shift only, 0.6.
     - **Prediction (AI-LLM, before the probe):** (a) and (b) bring worker
       collapses under the meal world's 1.20, (b) lowest; (c) helps less
       than (a), since the shift is where it goes hungry. If none gets under
       2.35 by much, the cause is elsewhere (pack overflow at carry room 2,
       or satiation from eating only two foods).
     - **Probe results** (2D pack world, worker arm, 2 pools x 3 seeds x 10k;
       `runs/o2-pack-probe-{a,b,c}.json`):

       | worker's pack rule | collapses | from hunger | fed to mate | births | pack bites |
       |---|---|---|---|---|---|
       | meal world (reference) | 1.20 | 0.95 | 0.143 | 17.3 | - |
       | off shift, < 0.4 (pack check) | 2.35 | 0.79 | 0.233 | 16.7 | 15.4% |
       | (a) on shift too, < 0.4 | 1.34 | 0.96 | 0.153 | 12.2 | 25.2% |
       | (b) on shift too, < 0.6 | 1.33 | 0.96 | 0.184 | 15.3 | 25.8% |
       | (c) off shift, < 0.6 | 2.47 | 0.75 | 0.229 | 9.5 | 14.1% |

       Against the prediction: eating on shift removes ~90% of the extra
       collapses (2.35 -> 1.33) but doesn't get under the meal world's 1.20
       (wrong on "under", likely within seed noise); (b) lowest (right,
       barely); (c) doesn't help at all (right that it helps less). So the
       timing of the wage is the cause: a packed wage works only if it is
       eaten during the shift, as the meals were. The threshold barely
       matters. Unexplained: the off-shift rules have higher fed to mate
       (0.23 vs 0.15-0.18) with more collapses; a smaller share of their
       collapses is from hunger (0.75-0.79), so something else (stink near
       the post? accidents 475-578 vs 395-400) adds collapses. Not probed.
       (The hand-built worker's "stay" on shift never eats, so its on-shift
       pack eating came only from `eat_pack`.)
     - **What it means for training in a pack world:** a trained brain has to
       learn to pick `eat_pack` on shift, at the post; old brains pick it on
       0.1-0.2% of bites. That is a new skill the nursery must discover, on
       top of attending; until it does, a pack world pays attending less
       than a meal world (the races: jumpers lose 0.07-0.23 attendance and
       their 4D fed edge).
     - **Rung A in the backpack world (5zorro, 2026-11-20: "Backpack
       world").** `o2_rung_a.py --set
       "wage_rule=pack,eat_pack_action=true,carry_capacity=2"` at the
       harder targets (2D `--food 0.0123 --wage 1.72`, 4D `--food 0.00205
       --wage 0.82`), as step 3 otherwise (rung A and control, 3 nursery
       seeds per pool, 60k ticks, nursery rules; scored with naive in the
       pack play world, 5 seeds x 10k), so it compares with step 3's meal
       world directly. The pack rules go to both arms (control has packs
       too, filled only by picking food up). Old brains gain `eat_pack` at
       warm start (bias -2). New measures: pack share (all bites from the
       pack), `eat_pack` share, pack bites on shift per 100 on-shift
       worker-ticks. Out: `snapshots/o2a-pack-{2d,4d}`,
       `runs/o2-rung-a-pack-{2d,4d}.json`. Then race each rung A hall in its
       own world (`o2_race.py --naive --nurseries "snapshots/o2a-pack-2d/*-a-*"`,
       `runs/o2-race-pack-{2d,4d}.json`): selection measured by races
       (5zorro: "measure and/train based on only races").
     - **Smoke run, seen before the prediction** (2D, 2k-tick nurseries, 2
       seeds x 2k): naive pack share 4.2%, `eat_pack` 0.5%, 1.1 pack bites
       per 100 on-shift worker-ticks.
     - **Prediction (AI-LLM, before the run):**
       - Optional attendance, rung A minus control: about 0 again (|mean| <
         0.03 in both dimensions), as in the meal world at this target; at
         most 1 of 18 rung A nurseries jumps (> +0.1 over its control).
       - Eating the pack on shift is selected in rung A: 2D rung A pack share
         and shift bites at least 1.5x naive's, up in >= 4 of 6 nurseries,
         and above control (whose packs hold only picked-up food); in 4D a
         smaller rise (fewer collapses, weaker selection), up in >= 7 of 12.
       - Mostly through ordinary eat on bare cells: `eat_pack` share stays
         under 2% of bites in every nursery.
       - Rung A collapses below naive's in the pack world in 2D (the pack is
         food the nursery learns to reach); fed to mate about the same.
     - **Results (2026-11-21;** `o2_rung_a.py --report-only --csv
       runs/o2-rung-a-pack-{2d,4d}.json`, `o2_race.py --report-only --csv
       runs/o2-race-pack-{2d,4d}.json`). Late half, mean over nurseries
       (naive: over pools); "A - c" = rung A minus control by nursery
       (down/up).

       | | optional | collapses | fed to mate | pack share | `eat_pack` | shift bites |
       |---|---|---|---|---|---|---|
       | 2D naive | 0.157 | 2.13 | 0.078 | 3.1% | 0.27% | 1.10 |
       | 2D control | 0.178 | 2.36 | 0.119 | 0.9% | 0.17% | 0.50 |
       | 2D rung A | 0.154 | 2.05 | 0.097 | 1.9% | 0.40% | 1.06 |
       | 2D A - c | -0.023 (3/3) | -0.31 (5/1) | -0.022 (4/2) | +1.0 pt (1/5) | | +0.56 (1/5) |
       | 4D naive | 0.073 | 0.36 | 0.092 | 0.34% | 0.06% | 0.32 |
       | 4D control | 0.080 | 0.42 | 0.109 | 0.37% | 0.07% | 0.36 |
       | 4D rung A | 0.087 | 0.41 | 0.103 | 0.46% | 0.06% | 0.56 |
       | 4D A - c | +0.007 (4/8) | -0.01 (7/5) | -0.006 (7/5) | +0.09 pt (3/9) | | +0.20 (3/9) |

       2D rung A by nursery (optional / shift bites): n100 s200 0.199 /
       1.10, s201 0.179 / 0.48, s202 0.105 / 0.39; n101 s200 0.110 / 1.51,
       s201 **0.237 / 2.29**, s202 0.095 / 0.58 (Spearman 0.6 over 6).
       Races of the rung A halls in their own world: 2D 0.08-0.28 (n101
       s201 0.278 with all 20 entries above the group median 0.142; n100
       s200 0.215 and s201 0.184, 95%); 4D 0.10-0.17, fed to mate 0.69-0.86.
       Race reliability in a pack world: 2D attendance r 0.91 (one scenario),
       collapses 0.25 (12 scenarios for 0.8); 4D attendance 0.72, fed 0.37.
       Same comparison in the meal world (step 3, harder): A - c 2D +0.001,
       4D +0.001.
     - **Against the prediction:** attendance A - c about 0 in both (right);
       at most one jump (right: 2D n101 s201 is +0.102 over its control, on
       the line); eating the pack on shift selected in 2D, 1.5x naive (wrong:
       rung A's pack share fell to 1.9% from naive's 3.1%, in all 6
       nurseries, and shift bites stayed at naive's 1.06 vs 1.10; above
       control, right); in 4D a smaller rise, up in >= 7 of 12 (right in
       direction and count: shift bites 0.32 -> 0.56, 9 of 12 above
       naive, 9 of 12 above control, though from a small base); `eat_pack`
       under 2% everywhere (right: at most 0.97%); 2D rung A collapses below
       naive (right, barely: 2.05 vs 2.13, 5 of 6 below control), fed to mate
       rose (0.078 -> 0.097) rather than staying the same.
     - **Reading:** the backpack world, like the meal world at this
       hardness, gives no selection for attendance on average. In 2D,
       eating the pack on shift goes with attending (at a bare post, any eat
       takes from the pack), so it isn't a second skill there; the one
       borderline jumper (n101 s201) also eats the most from its pack on
       shift (2.3 per 100, 2x naive). Both trained 2D arms eat less of the
       pack than naive brains (control 0.9%, rung A 1.9%); why (more ground
       food eaten, fewer pickups?) isn't probed. In 4D, pack eating on
       shift rose 1.8x from a small base. Discovery stays the bottleneck,
       which is what a race-based selection loop would target.
     - **Long-term test (5zorro, 2026-11-20: "lets do the long term test").**
       `scripts/o2_longterm.py`: each nursery runs on under its own rules
       for 60k more ticks (checkpoints every 30k, `snapshots/o2-long`), and
       every checkpoint's hall of fame (the start included) is raced on the
       same 4 shared scenarios. Nurseries: 2D harder, all 6 rung A (jumpers
       n101 and n100 seed 200); 4D first run, pool n100's 3 (all jumpers)
       and pool n101's 3 (none).
     - **Prediction (AI-LLM, before the run):** all 5 jumper halls keep the
       trait: mean race attendance within 0.1 of the start at +30k and
       +60k, with >= 70% of entries above the starting group median; the 4D
       n100 jumpers may climb (attending is how they breed there). Among
       the 7 non-jumpers, 0-2 jump by +60k (5 of 18 jumped in the first
       60k), most likely in 2D; pool n101's 4D nurseries don't (they barely
       breed in any arm).
     - **Long-term results (2026-11-20;** `o2_longterm.py --report-only --csv
       runs/o2-long-{2d,4d}.json`**).** Race attendance of each hall (share
       of entries above the starting median) at +0 / +30k / +60k:

       | nursery | +0 | +30k | +60k | hall entries kept 0->30k / 30k->60k |
       |---|---|---|---|---|
       | 4D n100 seed 200 (jumper) | 0.354 (95%) | 0.365 (95%) | 0.365 (95%) | 19 / 20 of 20 |
       | 4D n100 seed 201 (jumper) | 0.496 (100%) | 0.463 (100%) | 0.505 (100%) | |
       | 4D n100 seed 202 (jumper) | 0.216 (70%) | 0.289 (85%) | 0.289 (85%) | |
       | 4D n101 x 3 | 0.141-0.142 | 0.140-0.141 | 0.140-0.141 | 18 / 20 (seed 200) |
       | 2D n101 seed 200 (jumper) | 0.614 (100%) | 0.512 (100%) | 0.485 (100%) | 0 / 0 |
       | 2D n100 seed 200 (jumper) | 0.305 (95%) | 0.219 (50%) | 0.211 (55%) | |
       | 2D other 4 | 0.126-0.201 | 0.109-0.183 | 0.112-0.194 | |

       - **4D: the jumper halls hold, but because nothing moves.** Their
         halls barely change (19-20 of 20 entries kept); pool n100's
         nurseries sit at `max_population` 250, where mating is refused,
         and at x 0.02 / wage 2.5 nothing collapses, so the hall's merit
         ties and no newcomer displaces an entry. The trait is kept by a
         stalled hall, not by ongoing selection.
       - **2D: the halls turn over completely every 30k ticks and the
         jumpers' attendance slowly erodes** (0.61 -> 0.49; 0.31 -> 0.21),
         still well above their siblings. That fits the race surprise:
         in 2D attenders collapse more (the post narrows their diet under
         the same-food penalty) and the hall scores collapses, so selection
         leans slightly against attending once a nursery has it.
       - **No sibling jumped in 60k more ticks** (0 of 7).
       - **Prediction check:** jumpers within 0.1 of the start held in 4D
         (all three, one rising) and in 2D by mean (-0.09 at most at +30k)
         but **missed** at +60k for n101 (-0.13) and on ">= 70% above the
         median" for 2D n100 (55%); 0-2 new jumps held (0); 4D n101 no jump
         held. The 4D "holding" is a stall, which the prediction didn't
         foresee.
       - **For the pack wage:** a world where attending doesn't starve a
         nutrient (pack wage, `eat_pack`) should stop 2D's erosion; 4D needs
         a setting where the population isn't capped and collapses happen,
         or the hall can't select.

**Prediction (AI-LLM, before building):**
- Naive brains attend 5-15% of the optional part (O1: walked-in brains
  wander off within a few ticks of the queue emptying), so they earn about
  55% of the wage (the forced half plus a few ticks).
- Rung A: "stay while on shift and within reach" is one conditional on two
  senses the brain already has, and every tick of it is food, so selection
  finds it: optional attendance 2D 50-80%, 4D 30-60%, above naive in most
  nurseries; births up against naive wherever scarcity bites.
- Rung B passes almost as easily as A (the brain is still delivered).
- Rung C is the hard one: heading out before the shift needs the
  time-to-shift sense, a slower signal. On time 2D 10-30%, 4D 5-15% after
  one rung; it likely needs the in-between rungs.
- The risk is step 0, not selection: if scarce worlds crash before work can
  feed them, or the wage needed is so large that foraging stops mattering,
  the ladder needs a different food setting first.

## O2 rung B: the whole shift optional (2026-11-21)
5zorro (2026-11-21): "okay, i think we are ready to move to the next rung?
Perhaps the next run will provide more selection pressure and the learned
relationships will make them shine." Rung B (ladder above): the script
still walks each worker in at the shift start (`walk_to_shift`), then lets
go; no forced part (`forced_share` 0), so the wage is only what a brain
earns by staying. Backpack world as before (`wage_rule` pack, `eat_pack`,
carry room 2).

**5zorro's choices (2026-11-21):**
- **Start pool:** the race loop's best: the brains arm's final 20 per
  dimension (`o2_race_loop.py --report-only --export brains
  snapshots/o2-rungB-start-{2d,4d}`; a hall-of-fame-only folder
  `load_brain_pool` reads, with `meta.json` naming the run and picks).
- **Calibrate first:** the start pool is rung B's naive reference. One grid
  in rung B's training world (`o2_calibrate.py --nursery --grid --sources
  2=snapshots/o2-rungB-start-2d 4=snapshots/o2-rungB-start-4d --set
  wage_rule=pack,eat_pack_action=true,carry_capacity=2,forced_share=0`),
  wild food x {0.02, 0.01, 0.005, 0.002} by wage {5, 3.5, 2.5, 1.5, 0.5}
  (higher wages than rung A's grid, since naive brains earn only what they
  stay for), 3 seeds x 10k, `runs/o2-calibrate-rungB.json`; then
  `o2_target.py --grid runs/o2-calibrate-rungB.json --targets 0.35,0.08`
  (rung A's harder target).
- **Score: fed and collapses** (`o2_race_loop.py --score fed+collapses`):
  each brain's mean rank of fed to mate and of fewest collapses within its
  arm's round, against the race loop's 2D cost (fed-selected brains
  collapsed 45% more). Attendance still never scored.
- Then the race loop at the solved setting, as before otherwise (6
  nurseries x 20k, 8 scenarios, pool 20, 8 + 8 crossover pairs, 4
  rounds, arms brains / halls / control), from the start pool
  (`--start`), `snapshots/o2-loopB-{2d,4d}`, `runs/o2-loopB-{2d,4d}.json`.

**Prediction (AI-LLM, before the runs):**
- **Calibration:** to match rung A's harder target, rung B needs a higher
  wage at about the same wild food (its naive brains earn only what they
  stay for): 2D wage ~3-4 near food x 0.012, 4D wage ~1.5-2.5 near x
  0.002. The start pool attends ~0.2-0.25 of the shift in 2D, ~0.12 in 4D.
- **Training, round 3, brains arm minus control:** attendance (the whole
  shift) +0.05 to +0.15 in 2D, more than rung A's +0.06 (no floor, so
  staying matters more); under +0.03 in 4D (attending still barely goes
  with fed there). Fed to mate up in both (2D +0.05 or more), and with
  collapses in the score, 2D collapses within 10% of control's (not
  +45%).
- **Halls arm:** again no more attendance than the brains arm.
- **Crossover:** the 4D threshold repeats (children of parents beyond
  distance 1.0 lose fed to mate, those under 0.8 don't).

**Calibration grid results (2026-11-21, ~5 min;** `o2_calibrate.py
--report-only --csv runs/o2-calibrate-rungB.json`, `o2_target.py --grid
runs/o2-calibrate-rungB.json --targets 0.35,0.08`). The start pool earns
only **0.14-0.20 of the wage in 2D and 0.09-0.12 in 4D** (it attends that
share of the shift), so the wage barely moves either measure: 2D at wild
food x 0.01, wage 0.5 -> 5 moves normalized starving 0.48 -> 0.44 and fed
to mate 0.07 -> 0.13; wild food sets nearly everything. The target is out
of reach in both: nothing within tolerance; the solver's nearest is 2D x
0.0101, wage 2.51 (normalized 0.446, fed 0.104) and 4D x 0.0022, wage
3.50 (0.462, 0.118). Matching starving alone (0.35) needs 2D x ~0.02 (fed
0.32) or 4D x ~0.005 (fed ~0.3); matching fed alone (8%) needs 2D x ~0.009
or 4D x ~0.002 (normalized ~0.45-0.5).
- **Against the prediction:** "a higher wage at about the same wild food"
  (wrong: the wage is too weak a knob to reach it at all at wages up to
  5); attendance of the start pool 0.2-0.25 in 2D (wrong: 0.14-0.20,
  less than in rung A's races, 0.22) and ~0.12 in 4D (right: 0.09-0.12).
- **Extension (seen the grid, before the run):** the same grid with wages
  {20, 10} added (`runs/o2-calibrate-rungB2.json`). Prediction: at ~15%
  wage share, wage 20 is ~3 food per shift actually earned, enough to move
  both measures; they move together (lower starving, higher fed), so 2D
  stays out of reach (its knobs acted as one in rung A too) and 4D may
  reach the target near x 0.003 and wage 10-20 (4D reached an area in rung
  A).
- **Extension results** (`runs/o2-calibrate-rungB2.json`, ~10 min).
  Normalized starving / fed to mate at the new wages:

  | wild food | 2D wage 10 | 2D wage 20 | 4D wage 10 | 4D wage 20 |
  |---|---|---|---|---|
  | x 0.02 | 0.28 / 0.39 | 0.25 / 0.41 | 0.04 / 0.94 | 0.02 / 0.93 |
  | x 0.01 | 0.39 / 0.20 | 0.36 / 0.26 | 0.05 / 0.77 | 0.07 / 0.78 |
  | x 0.005 | 0.50 / 0.07 | 0.47 / 0.12 | 0.27 / 0.42 | 0.21 / 0.46 |
  | x 0.002 | 0.38 / 0.02 | 0.46 / 0.09 | 0.41 / 0.19 | 0.38 / 0.20 |

  Still out of reach in both; the solver's nearest is unchanged (2D x
  0.0101, wage 2.52: 0.446 / 0.104; 4D x 0.0022, wage 3.49: 0.463 /
  0.118). The wage share doesn't rise with the wage (2D 0.15-0.20, 4D
  0.10-0.12: brains don't respond to pay within a life). The wage and wild
  food move both measures together, so rung B's start pool has one
  hardness curve per dimension (2D: normalized 0.25 / 0.36 / 0.45 / 0.50
  goes with fed 0.41 / 0.26 / 0.10 / 0.07), and the target (0.35, 0.08)
  lies off it on the "less fed for its starving" side.
- **Against the prediction:** 2D out of reach (right); 4D reaching it near
  x 0.003, wage 10-20 (wrong: at x 0.002 and wage 20 it is 0.38 / 0.20,
  too fed).
- **Decided (5zorro, 2026-11-21): the solver's nearest point.** 2D wild
  food x 0.0101, wage 2.52 (normalized 0.446, fed 0.104); 4D x 0.0022, wage
  3.49 (0.463, 0.118): fed to mate close to rung A's 8%, starving harder.
  The rung B race loop runs there (`--score fed+collapses --start
  snapshots/o2-rungB-start-{2d,4d}`, `--set
  wage_rule=pack,eat_pack_action=true,carry_capacity=2,forced_share=0`).
  The prediction above stands, written before the setting was known.

**Rung B results (2026-11-21;** `o2_race_loop.py --report-only --csv
runs/o2-loopB-{2d,4d}.json`; ~2.3 h per dimension). Raced halls, mean over
brains (attendance = the whole shift):

| round | arm | 2D attendance | 2D fed | 2D collapses | 4D attendance | 4D fed | 4D collapses |
|---|---|---|---|---|---|---|---|
| 0 | shared | 0.200 | 0.402 | 3.21 | 0.118 | 0.937 | 0.008 |
| 1 | brains / halls / control | 0.163 / 0.151 / 0.188 | 0.347 / 0.324 / 0.367 | 2.78 / 2.33 / 3.06 | 0.109 / 0.113 / 0.119 | 0.931 / 0.911 / 0.899 | 0.011 / 0.015 / 0.019 |
| 2 | brains / halls / control | 0.159 / 0.151 / 0.168 | 0.405 / 0.358 / 0.398 | 2.52 / 2.24 / 2.73 | 0.104 / 0.123 / 0.114 | 0.931 / 0.880 / 0.895 | 0.015 / 0.043 / 0.032 |
| 3 | brains / halls / control | 0.208 / 0.170 / 0.205 | 0.372 / 0.326 / 0.395 | 2.97 / 2.53 / 3.41 | 0.100 / 0.114 / 0.110 | 0.926 / 0.888 / 0.885 | 0.016 / 0.034 / 0.033 |

`eat_pack` share of bites in 2D rose from 1.0% (round 0) to 3.1% (brains),
5.2% (halls) and 4.3% (control) by round 3; 4D stays ~0.05%.

**Does attending pay? (new in the report:** Spearman over each round's
raced brains, luck removed, of attendance with fed to mate / with
collapses):

| run | round 0 | rounds 1-3 (all arms) |
|---|---|---|
| rung A loop 2D | +0.09 / +0.45 | fed -0.18 to +0.53; collapses -0.16 to +0.70 (mostly +0.3 to +0.6) |
| rung A loop 4D | +0.18 / +0.19 | fed -0.27 to +0.32; collapses -0.40 to +0.19 |
| **rung B 2D** | +0.07 / +0.40 | fed -0.39 to +0.56; collapses **+0.23 to +0.66** |
| **rung B 4D** | **-0.42 / +0.41** | fed **-0.26 to -0.77**; collapses **+0.07 to +0.73** |

Crossover: the start pool is one narrowed lineage, so pairs stay close (2D
at most 0.8-1.0, 4D at most 0.8): under 0.8 children race like their
parents in both; 2D 0.8-1.0 loses a little (fed -0.06, a third lose >
0.1). The 4D threshold beyond 1.0 wasn't tested (no pair that far).

- **Against the prediction:**
  - 2D attendance, brains minus control at round 3, +0.05 to +0.15
    (wrong: +0.003); 4D under +0.03 (right: -0.010).
  - Fed to mate up in both (2D wrong: -0.023; 4D right: +0.041). 2D
    collapses within 10% of control (right, better: -13%; the fed-only
    cost is gone).
  - Halls arm no more attendance than brains (2D right; 4D wrong by 0.014).
  - The 4D crossover threshold repeats (not tested: no pair beyond 0.8).
- **Reading:** rung B at this setting doesn't reward attending, it charges
  for it: luck removed, high attenders collapse more in 2D and, in 4D, are
  less fed and collapse more. With the race scoring fed and collapses,
  there's nothing for selection to climb, so attendance stays at the start
  pool's level (~0.2 in 2D, ~0.11 in 4D). 5zorro's "more selection
  pressure" is there, but it points away from attending. What changed
  from rung A is the forced half: there, everyone got half a wage for free;
  here a brain pays for every tick at the post with forage it doesn't
  gather, and gets the wage into a pack it rarely eats (`eat_pack` 1-5% of
  bites in 2D, ~0 in 4D, though 2D's use rose 3-5x under selection).
- **Measurement note:** race fed to mate in 4D is near its ceiling (0.88-
  0.94) while the calibration read 12% at the same setting: races are
  1,200 ticks from full starting bodies, calibration reads the late half
  of 10k ticks. In 4D the race's fed mostly reflects starting reserves, so
  it can't rank brains well there (a known limit of short races, now seen).
- **Next (proposed, for 5zorro; no goalposts moved):** step 2's check for
  rung B, "if it doesn't, the world is wrong, not the brains": the
  hand-built worker (stays the whole shift, eats its pack on shift) vs
  naive at this setting (`o2_check.py --set ...,forced_share=0
  --pack-on-shift`). If the perfect attender doesn't beat naive, rung B's
  world doesn't pay for attending, and the lever is the wage or the pack,
  not the brains.

## O2: race-based selection loop (design, 2026-11-21)
5zorro (2026-11-21: "Yes, design it"; earlier: "we could simply measure
and/train based on only races"). Why: rung A training never raised average
attendance (meal world and pack world, two hardness targets), but a few
nurseries jump, and a jumper's hall holds the trait when raced. A nursery
can't keep a jump it can't see (its merit doesn't rank attendance, and luck
is about half of a life's outcome); a race can, because it removes luck by
playing every brain on the same scenarios. The loop lets nurseries do the
discovery and races do the keeping.

**One round (per dimension, in the backpack world at the harder target):**
1. **Nurseries:** K nurseries, each seeded from the current pool (nursery
   seeds differ), run T ticks under the nursery rules and rung A's work rules
   (as `o2_rung_a.py --set ...`).
2. **Race:** every nursery's hall of fame (20 entries) races on the same S
   shared scenarios (clonal worlds, 30 founders, 1,200 ticks, no collapse age
   penalty; `o2_race.play`). Scenarios are new each round (seeds keyed on
   the round), the same for every brain within a round.
3. **Select:** the best P brains by race score, across all nurseries (a
   jumper nursery can fill most of them), become the next round's pool,
   best first (`seed_brains` takes the list as is). Saved each round: the
   nursery snapshots, the race rows, and which (nursery, entry) were kept.
4. Repeat for R rounds. Round 0's pool: the M2 pools (naive), so the loop
   has to find the trait itself.

**Control loop:** the same rounds, nurseries and ticks, but the next pool is
each nursery's own hall of fame (its track-record merit), with no race:
today's pipeline cut into rounds. Race minus control, round by round, is the
race's effect. Both loops are raced every round (the control is only
measured, never selected on).

**What the race scores (rule 6).** The score must be a life's outcome, never
attendance: AGENT_CONVENTIONS rule 6 ("Don't add fitness rewards for
trading, sharing, etc. The point is to see whether they emerge"), and the O2
decision that work pays only in food. Attendance, pack eating and the wage
share are measured every round, never scored. Options:
- **(A) Collapses per 1,000 founder-ticks** (lower is better): the nursery's
  own merit with luck removed. Noisy per scenario (2D pack world r 0.25:
  ~12 scenarios for 0.8). Luck removed, attendance goes with *more*
  collapses in 2D (+0.31) and fewer in 4D (-0.21), so A likely selects
  against attending in 2D.
- **(B) Fed to mate** (share of founder-ticks with body >= 1.2): 5zorro's
  "first to breed wins" measured by what breeding needs, since births are
  too rare in 1,200-tick races at this hardness. More reliable (2D r 0.77,
  4D 0.37: ~7 scenarios). Attendance goes with it in both (2D +0.40, 4D
  +0.11).
- **(C) Both:** rank sum of A and B (survive and be ready to breed). In 2D
  the two pull attendance in opposite directions.
- Recommended (AI-LLM): **B**, with births counted on top when they happen
  (a birth = the founder was fed to mate), and collapses reported. It is
  closest to 5zorro's race ("the first to breed wins") without a scripted
  behavior, and it is the measure the race reads most reliably.

**Proposed budget:** K = 6 nurseries, T = 20k ticks, S = 8 scenarios, P = 20
brains, R = 4 rounds, both dimensions in parallel. Timing from the pack
runs (60k-tick nurseries ~25-35 min for 24 4D nurseries on 11 workers; a
race of 160 2D brains x 6 scenarios ~15 min on 4): one round ~25-35 min
per arm, so ~4-5 hours for both arms and dimensions. A smoke run (K = 2, T
= 2k, S = 2, R = 2) first.

**Pieces:** nurseries from `o2_rung_a.train` (with a pool list instead of a
pool path), races from `o2_race.play`/`hall`, a new `scripts/o2_race_loop.py`
driving rounds, reusing a round's outputs if its rules match (unlike
`o2_longterm`, see Known gaps). Tests: selection picks the top P across
nurseries; a round's scenarios are the same for every brain; the score never
reads attendance.

**Open for 5zorro:** the score (A / B / C); round 0 from the naive pools
(recommended) or from the jumper halls already found; selecting brains
(recommended) or whole halls (a jumper hall is consistent, so whole-hall
selection keeps a lineage together); the budget.

**5zorro's answers (2026-11-21):**
- **Score: fed to mate.**
- **Budget: 4 rounds** (~4-5 h for two arms; more with a third arm, below).
- **Brains or halls:** "top 20 brains will likely be dissimilar neural nets
  that would break on breeding with the other nets. whole best halls likely
  would be better ... or we can test the two using the races to see what is
  better." Fact check: a birth's brain is a uniform per-weight crossover of
  both parents (`Brain.crossover`: each weight from one parent at random),
  so two nets that solve the task with different hidden units can give a
  broken child; top-ups are mutated copies of one hall entry
  (`topup_crossover` off), and at the harder target births are rare (~1 per
  5k ticks vs ~130 top-ups), so training mostly dodges it, but a breeding
  population won't. Design change: **two selection arms plus the control**
  (top 20 brains; the best whole halls, 20 brains from the 1-2 best-racing
  nurseries), and a **crossover check each round:** race children of kept
  pairs, within one hall vs across halls, against their parents (fed to
  mate and collapses), with the pair's weight distance. That measures
  5zorro's "similarity factor" directly and feeds the head-to-head race.
- **Round 0, 5zorro:** "do we need to retrain the m2 so that we are building
  off of the right assumption? ... Do we have a relationship documented that
  already says that this is low to no risk?" What is documented: a
  reaction delay up to 5 ticks is free (relationships table); new inputs
  enter at zero weight (outputs unchanged by construction); MR2: brains
  ignore their memory slots; R8: the senses carry enough for M2. Not
  documented: an M2 verdict for these pools under today's physics (soil
  diffusion 0.1 since M3; S3e, the planned re-score, never ran; the 2D pools
  were never raced) or with `eat_pack` and carry 2. **So: an M2 recheck
  before the loop** (below).

**M2 recheck (2026-11-21).** `m3_ladder.py --dims 2 4 --ticks 10000 --seeds
5` (each source's M2 play world at its M2 hunger, plus scratch worlds;
today's physics), twice: as M2 left them (`runs/m2-recheck-plain.csv`), and
as O2 uses them as foragers (`--set
reaction_queue=3,eat_pack_action=true,carry_capacity=2`,
`runs/m2-recheck-o2.csv`). Read against M2's goals (`ladder.py`):
collapses below scratch, lowest nutrient >= 0.4, diet >= 0.9 (4D 0.8),
food types per life >= 2.5, approach excess > 0 in every world and above
scratch.
- **Prediction (AI-LLM, before the run):** 2D passes every goal in both
  runs; 4D passes at diet 0.8 (soil diffusion, if anything, raises diet:
  S3e's hypothesis), types >= 2.5; the O2 shape changes nothing beyond seed
  noise (|diet change| < 0.02, collapses within 10%). If a goal fails in
  the plain run, the foundation moved with the physics and the pools need
  retraining before the loop; if it fails only in the O2 run, the new
  output or carry room is the cause.
- **Results (2026-11-21;** `python scripts/m2_verdict.py
  runs/m2-recheck-plain.csv runs/m2-recheck-o2.csv`; reader added with a
  test). Every pool passes every M2 goal in both runs:

  | pool | collapses (vs scratch) | lowest | diet | types | excess (vs scratch) |
  |---|---|---|---|---|---|
  | 2D n100 plain / O2 | 0.36 / 0.35 (1.26 / 1.48) | 0.58 / 0.54 | 0.964 / 0.955 | 2.98 / 2.96 | +0.067 / +0.065 (+0.013 / +0.026) |
  | 2D n101 plain / O2 | 0.46 / 0.43 | 0.55 / 0.58 | 0.956 / 0.959 | 2.98 / 2.99 | +0.078 / +0.074 (+0.024 / +0.035) |
  | 4D n100 plain / O2 | 0.002 / 0.000 (0.157 / 0.026) | 0.87 / 0.89 | **0.803** / 0.823 | 2.57 / 2.66 | +0.018 / +0.019 |
  | 4D n101 plain / O2 | 0.001 / 0.000 | 0.91 / 0.92 | 0.841 / 0.849 | 2.92 / 2.85 | +0.032 / +0.036 |
  | 4D n102 plain / O2 | 0.000 / 0.000 | 0.90 / 0.90 | 0.861 / 0.857 | 2.68 / 2.56 | +0.028 / +0.029 |
  | 4D n103 plain / O2 | 0.002 / 0.000 | 0.90 / 0.91 | 0.829 / 0.834 | 2.78 / 2.77 | +0.024 / +0.028 |

  Against the prediction: both pass in both runs (right); the O2 shape
  changes diet by at most 0.02 (right, 4D n100 +0.020 on the line) and
  collapses within 10% (right). 4D n100's diet sits on the 0.8 goal (0.803)
  as M2 left it. Soil diffusion doesn't bring 4D diet back to the original
  0.9 (0.80-0.86, as in M2): a data point for S3e, which stays open.
  Caveat: the reader on the older 30k-tick M3 baseline (old physics) shows
  4D types 2.2-2.4 and 2D n100 failing "seeks diet": over longer runs the
  measures drift (soil mining then), so M2 holds over M2's own 10k-tick
  window, not necessarily far past it.
- **So the loop can start from the M2 pools** (5zorro's round 0 question):
  no retraining needed for the foundation.

**Not this loop:** 5zorro's head-to-head breeding race with the similarity
factor (4 brains, the first to breed wins) stays a separate design; clonal
races avoid the mismatched-mate question, since every founder is the same
brain.

## O2: rung B again and rung C from the zero-food best (2026-11-26/27)
5zorro's open question (2026-11-22, below): what next for the attending brains. Both run as
`o2_race_loop.py` with rung B's settings (2D food 0.0101 wage 2.52; 4D food 0.0022 wage
3.49; pack wage, `eat_pack`, carry 2, `forced_share=0`; score fed + collapses; 4 rounds,
arms brains / halls / control), round 0 from `snapshots/o2-loopZ-best-{2d,4d}`. Rung C adds
`walk_to_shift=false`: no walk-in, they must find the post themselves. Queue
`runs/queue-o2/`; attendance is the halls' "opt" column.
- **Prediction (the AI-LLM, before results):** rung B again, the brains arm's attendance
  ends at least 0.05 below control's at round 3 (attending doesn't pay in rung B once luck
  is removed); rung C, round-0 attendance at least 0.1 below rung B again's.
- **Rung B again: missed.** At round 3 the brains arm is above control, not below: 2D
  0.670 vs 0.465, 4D 0.622 vs 0.580. Every arm drifts down (2D brains 0.738 -> 0.670),
  control fastest. Attending paid in every round (Spearman with fed +0.14 to +0.92), so
  the cost seen in rung B's own loop came from those brains, not from the world.
- **Rung C: as predicted.** Without the walk-in, round 0 attends 2D 0.473 vs 0.649
  (-0.18), 4D 0.316 vs 0.635 (-0.32). Selection then lifts 4D's brains arm 0.316 -> 0.515
  while control falls to 0.214; 2D's brains arm holds near 0.48 (control 0.39). Coming
  back on their own for the shift is partly learnable in 4D within 4 rounds.
- **Rung C, rounds 4-7 (2026-11-28, resumed with `--rounds 8`, same settings and csv; judged
  by nursery: mean of the 6 nurseries' mean attendance, paired by nursery index;
  `scripts/o2_by_nursery.py`):** against
  O2's definition of done (attendance above control in every round from round 4 on, in 2D
  and 4D, and plateaued), **the attendance parts fail in 2D**, so O2 isn't done.
  - 4D passes the first part: brains 0.642 / 0.661 / 0.693 / 0.625 vs control 0.199 /
    0.209 / 0.169 / 0.168, ahead in 6 of 6 nurseries every round. Not plateaued yet: gains
    +0.127, +0.019, +0.032, -0.068 (one round under 0.02, not two in a row).
  - 2D fails: brains 0.463 / 0.535 / 0.514 / 0.514 vs control 0.469 / 0.478 / 0.483 / 0.565
    (at or below control in rounds 4 and 7; ahead in 2, 4, 4, 1 of 6 nurseries). 2D's
    brains arm has plateaued near 0.5 (gains -0.022, 0.000).
  - Why (measured, `runs/relay-C/report-2d.txt`): in 2D selection on fed + collapses buys
    foraging, not attendance. The brains arm is better fed (0.41-0.46 vs control's
    0.32-0.39) and collapses less (1.9-2.2 vs 3.1-3.5 a life) at the same attendance, and
    attendance's link to fed weakens over the rounds (Spearman, brains arm: +0.77, +0.39,
    +0.74, +0.24). Control's attendance drifts up while its fed falls. In 4D the two go
    together (fed 0.96-0.98 vs 0.90-0.93).
  - Foraging cost (the third part) not measured: races don't record food types per life,
    and there's no no-post control trained the same way. Next steps are 5zorro's call
    (`relay/goal.md` Shelf, private).
- Crossover children lose more fed the further apart their parents' weights are (2D rung
  C: 57% lose > 0.1 above distance 0.8). 4D rung C pairs barely lose (6% at 0.4-0.6, none
  of 5 pairs at 0.6-0.8) because few are that far apart: no test of 4D's threshold beyond
  1.0 (research-tuning, "A crossover child breaks").

## O2: next and open (updated 2026-11-26, fifth compaction; run status 2026-11-28)
- **Where O2 stands:** 5zorro's zero-food world (section "5zorro's zero-food
  world", built and read 2026-11-21/22) is the first world where attending
  pays (luck removed, Spearman with fed +0.84 to +1.00). Its race loop
  raised attendance (4D 0.10 -> 0.57, 2D 0.22 -> 0.37), and its best brains,
  raced in rung B's world (food and occupations), attend 3-7x as much as
  rung B's own best at the same fed (2D collapses 3.2 vs 1.9).
- **Rules added (both engines, off by default, fingerprints unchanged):**
  `post_pain` (own post off shift hurts; cause "pain"), `carry_body_ratio`
  (carry room = ratio x body), `unemployment_dole` + `dole_margin`
  (newcomers fed a bite when within the margin of starving, until their
  first shift tick; NPC field `employed`); counters `work_unpaid`,
  `work_pain_ticks`, `work_dole` (mass).
- **Scripts:** `o2_zero_food.py` (hand-built worker check over carry ratio x
  wage; `--no-dole`, `--no-mating` reproduce the first grids),
  `o2_head_to_head.py` (fixed pools raced in chosen worlds), `o2_check.py`'s
  `StayAtWork(leave=, mate=)`.
- **Dole fixed (2026-11-26):** the nutrient trigger waits for an empty
  stomach (`dole_satiation`); the check rerun moved nothing (4D identical,
  2D births within +-15%), so the zero-food results stand ("The dole fix"
  and "Rerun results" in the zero-food section).
- **Run (2026-11-26/27):** rung C and rung B again from the attending brains;
  results in "O2: rung B again and rung C" above. Still open: 2D's reserve.
- **Long term (5zorro):** a week of body reserve in play worlds (below);
  carry room as slots (food types, ranged, melee, maybe a potion) with a
  gear reserve once gear exists.
- **Snapshots (~1.2 GB of O2 folders, 5zorro's call):** new
  `o2-loopZ-{2d,4d}` 112 + 142 MB (nurseries, rebuildable); small pools
  worth keeping: `o2-loopZ-best-{2d,4d}`, `o2-loopZ-control-{2d,4d}`,
  `o2-loopB-best-{2d,4d}` (~0.8 MB each), `o2-rungB-start-{2d,4d}`; older
  folders as listed in the fourth-compaction section below.
- **Still open from before:** the hand-built worker check in rung B's world
  (superseded in spirit by the zero-food result, not run); carry room 6
  (superseded by weight-based carry); head-to-head breeding race with the
  similarity factor; heal threshold 0.4 hard-coded; idle hunger; the
  outhouse trigger; why 4D n101-n103 never breed.

## Known gaps (fifth pre-compaction review, 2026-11-26)
Since the fourth compaction: 7 commits plus this review's fixes; rules in
both engines (`post_pain`, `carry_body_ratio`, `unemployment_dole`), 519
tests, fingerprints unchanged. A fresh reviewer read the diff (no reasons
given); findings sorted here.
- **The dole overfeeds (real; fixed 2026-11-26):** see "The dole fix" in
  the zero-food section; the nutrient trigger is now tested, and the old
  "just enough" test (which passed vacuously) checks all its NPCs live.
  The array prefilter closes the performance gap below.
- **Fixed in this review:** `post_pain`, `dole_margin` checked without
  posts too, and `unemployment_dole` without posts refused (it was silently
  ignored); `pay` (the clean wage) counts `work_unpaid` too;
  `WORK_COUNTERS` says which counters are mass; the check rows carry `dole`
  mass (`o2_zero_food.py` reports it); `o2_head_to_head.py` drops NaN
  brains from its Spearman and standard error and refuses a name given
  twice.
- **Performance (real, logged):** the array engine calls `work.dole` per
  unemployed NPC per tick in Python (children included); the reviewer
  measured 1.53 s -> 2.72 s per 5k ticks with 20 unemployed NPCs. Fix with
  an array prefilter on the trigger (keep `work.dole` the authority, with a
  slack so float32 can't drop an NPC the reference feeds); do it with the
  dole fix.
- **Untested (logged):** the dole when soil can't cover a bite, for an
  adult left without a post by `workers_per_post`, for children; old
  snapshots without `employed` (workers get the dole until their next
  shift tick); the pain exemption for `to_outhouse` / relieved (only the
  engine-parity world covers it); `give` with weight-based room; `pack` when
  a shrunk body's room is below what it carries.
- **Deliberate, now written down:** the inventory sense stays
  inventory / `carry_capacity` under weight-based room (so a brain's input
  means mass in both worlds; noted in config); `carry_capacity` must then
  stay > 0 (not checked, as before). The hand-built worker signals mate at
  the post (`StayAtWork(mate=True)`, documented in the plan): the "world
  can hold on births" verdict rests on that policy, which naive brains
  don't have. `StayAtWork.able` restates `reference._can_mate` and would
  drift if mating rules change; `away()` swaps "+" / "-" in move names.
- **Measurement gaps:** races don't count pain, so whether the loop taught
  leaving the post is unmeasured; 4D race fed in rung B's world sits near
  its ceiling (~0.93), so "as fed" there is weak evidence.
- **Disk:** O2 snapshots now ~1.2 GB (5zorro's call; small pools listed in
  "O2: next and open").

## O2: next and open (updated 2026-11-21, fourth compaction; superseded above)
- **Where O2 stands (2026-11-21):**
  - Rung A trained in the meal and backpack worlds selected no average
    attendance; races find rare jumpers; the race loop (selection by races
    on fed to mate) raised fed in 2D and 4D and 2D attendance (+0.06 over
    control), with 2D collapses +45% (section "O2: race-based selection
    loop", results).
  - Rung B (whole shift optional; section "O2 rung B") couldn't be
    calibrated to rung A's target (the wage is a weak knob when brains earn
    10-20% of it; 5zorro picked the solver's nearest point) and gave no
    attendance gain: luck removed, attending costs there (2D more
    collapses; 4D less fed, more collapses).
  - Crossover children break past parents' weight distance ~1.0 (a
    threshold in 4D): 5zorro's similarity factor, measured.
  - The M2 pools still pass M2 under today's physics and O2's forager shape
    (`scripts/m2_verdict.py`).
- **New idea from 5zorro (2026-11-21), not built, recorded below ("5zorro's
  zero-food world"):** no wild food at all, and the workplaces hurt when
  not on shift; see whether brains feed and breed from their packs.
- **Proposed before that idea (for 5zorro):** the hand-built worker check
  in rung B's world (does a perfect attender beat naive?). The zero-food
  world would need the same check first.
- **Open for 5zorro:**
  - The zero-food world's design questions (below).
  - Carry room 2 x the nutrients (6): written up, not built (below).
  - Head-to-head breeding race with a similarity factor: now has a
    measured rule (mates within distance ~0.8 are safe in 4D).
  - Snapshots, ~880 MB of O2 folders, none M2-checked: `o2a` 93 MB,
    `o2a-{gentle,harder,pack}-{2d,4d}` ~212 MB, `o2-long` 106 MB,
    `o2-loop-{2d,4d}` 225 MB, `o2-loopB-{2d,4d}` 244 MB,
    `o2-rungB-start-{2d,4d}` 1.4 MB (rung B's start pools; small, keep).
  - **Long term (5zorro, 2026-11-21): bodies as a week's reserve in play
    worlds.** 5zorro: "nursery rules for starvation and body weight are
    harsh. perhaps in the play worlds, we will make it so that a body has at
    least 1 week of body weight when 'fully fed' or similar such that the
    'carry weight' matches more closely ... does not match how we are
    currently training these brains." The relationships that set it today:
    a body holds 1 / `metabolism_rate` = 100 ticks of intake (a third of a
    day), and nutrients hold 1 / `nutrient_decay` = 333 ticks (about a day).
    A week (7 x 300 = 2,100 ticks) of body would be a metabolism ~20x slower
    (~0.0005), with the breeding mass and starvation rules rescaled to
    match; then a pack of 0.5-1 x body would hold days of food. Brains are
    trained under today's rates, so this needs nurseries trained (or
    checked) under the play world's rates, not a switch at play time.
  - Older: heal threshold 0.4 hard-coded in both engines; idle hunger
    multiplier in O2 worlds; the outhouse trigger; why 4D pools n101-n103
    never breed.

### 5zorro's zero-food world (2026-11-21/22, built and read)
5zorro: "how about there is zero foraging food to be had, but the
occupation spaces become 'pain' spaces when not on shift. then see if the
brains are able to feed and breed from the inventories."

Facts checked (2026-11-21):
- `food_growth_rate` 0 stops wild food from growing (food grows only from
  soil); the wage still comes out of the soil (`World.take_from_soil`), so
  mass keeps cycling: wage -> pack -> eaten -> poop -> outhouse/soil ->
  wage. Food on the map at the start would be eaten and not come back.
- With no food on the ground, every cell is bare, so **any eat action
  eats from the pack** (`_eat`: ground first, else inventory). The
  `eat_pack` output becomes redundant there; eating itself is enough.
- Breeding needs body >= `reproduce_min_mass` (1.2), which in this world
  can only come from wages. Top-ups (`min_population` 30) still refill the
  population from soil and the hall of fame, so the population can't die
  out; the track record (collapses) still selects.
- "Pain" would be a new damage cause, as stink (0.02 per tick) and smite
  (0.3) are: a rule change in both engines, a Config field off by default
  (rule 5), fingerprints unchanged, its own collapse cause in the stats.

Design questions for 5zorro (before building):
- Which posts hurt: any post when that post isn't in its shift, or a
  worker's own post when it isn't on shift? (With 2 posts on different
  shifts these differ: a worker could stand at the other post during that
  post's shift.)
- How much pain: a fixed damage per tick within reach (like stink), and
  how big against the wage (enough to move them off, not to kill them on
  the walk in)?
- What it is for: keeping brains from camping at the post between shifts
  (in a zero-food world camping costs nothing else), so they must leave
  and come back, which is rung C's skill?
- Mating: 4D attenders found mates at the post; with pain off shift, they
  can only meet there on shift (is mating on shift allowed? today, yes).
- Which brains: the rung B start pools or the race loop's best, raced by
  the loop, with the hand-built worker check first ("if it doesn't, the
  world is wrong, not the brains").

**Decided (5zorro, 2026-11-21: "okay, lets do a zero food world then see
how its best brains fare in a world with food and occupations?"):**
- **Pain where:** a worker's own post (its cell and the cells one step
  away, "within reach") hurts it while its shift is off. Other posts don't
  hurt it. A worker on its way to or using the outhouse isn't hurt (the
  outhouse is within reach of the post); the fallback walk only runs on
  shift.
- **Pain size:** 0.01 per tick (the heal rate; starvation is 0.02). Any
  damage also stops healing that tick, so camping a whole off-shift (200
  ticks) collapses a healthy NPC by about tick 100.
- **Carry room is weight-based** (5zorro: "a human can hold comfortably
  about .5 to 1x their body weight ... the most accurate one would be
  weight based storage and that we need to have a reserve carved out for
  when they are holding a sword and shield. Hopefully that allows enough
  for at least 1 day of need"). Room = ratio x body mass; the gear reserve
  stays empty until gear exists (later: slots for food types, ranged,
  melee, maybe a potion). The sense still reads the pack in mass units
  (inventory / `carry_capacity`), so a brain's input means the same in
  both worlds.
- **A measured relationship that matters here (AI-LLM, 2026-11-21):** a
  body passes 1% of its mass to the bowel every tick, so a body is about
  100 ticks of intake (equilibrium body = intake per tick / 0.01) and a
  day's food (300 ticks) is about 3 x body weight; breeding (body >= 1.2)
  needs ~3.6 mass a day. Unfed for a 200-tick off-shift, a body shrinks to
  e^-2 = 14% of itself. A human-like pack (0.5-1 x body) holds 1/6-1/3 of
  a day. So the ratio is measured, not assumed: the hand-built worker check
  runs at 0.5, 1 and 3 x body, and 5zorro picks.
- **Wage:** found the same way: the lowest wage where the hand-built
  worker holds its population on births. A counter for wage that doesn't
  fit the pack (`work_unpaid`, mass) comes with it.
- **Brains and the food test:** the rung B start pools
  (`snapshots/o2-rungB-start-{2d,4d}`) into the race loop (4 rounds) in the
  zero-food world; then its best race against that start pool and rung B's
  best in rung B's world (food and occupations), on shared scenarios.

**Built (2026-11-21):** `post_pain` (damage per tick, 0 = off) with its
own damage cause "pain", and `carry_body_ratio` (0 = off: `carry_capacity`
as before), both in both engines; zero food is `food_growth_rate` 0 and
`initial_food_fraction` 0. The hand-built worker leaves its post off shift
(`o2_check.py --leave-off-shift`).

**Prediction (AI-LLM, before the check):** rung B's world otherwise (2
posts, pack wage, 5 meal breaks, whole shift optional), arms naive and
worker (stays the whole shift, eats its pack on shift and off shift when
hungry, steps off its post off shift), 3 seeds x 10k, carry 0.5 / 1 / 3 x
body by wage 2.5 / 4 / 6:
- **Naive brains** earn what they stay for (2D ~20%, 4D ~11% of the wage)
  and live on top-ups: births near 0 at every setting, pain a visible
  collapse cause (they camp at the post, as rung A showed).
- **The worker** breeds only at 3 x body and wage >= 4; at 0.5-1 x body
  even the perfect worker can't carry the off-shift's food and starves by
  body mass between shifts (a shrinking body also shrinks its pack: a
  spiral). At 3 x body and wage 6 it out-breeds naive by far (both dims).
- If the worker can't hold its population on births anywhere in the grid,
  the zero-food world is wrong, not the brains.

**Check results (2026-11-21;** `o2_zero_food.py`, `runs/o2-zero-food-check*.json`,
3 seeds x 10k, late half; births and top-ups are counts over 5k ticks, pop
~30 held by top-ups).
- **First grid (worker without mating):** nobody holds the population on
  births anywhere: births 0-7, top-ups 120-490. Collapses are 85-97% body
  starvation; pain ~0% (naive brains rarely camp here: pain ticks ~90-300
  per 5k ticks in the whole world). The fault was partly the check's: the
  hand-built worker answered every shift tick with stay / eat, so it never
  signalled `mate` at the post, where 4D workers meet. The worker now
  signals mate at the post whenever it is able (`StayAtWork(mate=True)`,
  check controller only).
- **Mating worker, carry ratio x wage (`runs/o2-zero-food-check-mate.json`):**

  | ratio | wage | 2D fed | 2D births / top-ups | 4D fed | 4D births / top-ups |
  |---|---|---|---|---|---|
  | 0.5 | 2.5 / 4 / 6 | 0.00-0.01 | 0 / ~470 | 0.56-0.59 | ~100 / 73-83 |
  | 1 | 2.5 / 4 / 6 | 0.02-0.09 | 0-1 / 420-460 | 0.67-0.72 | 98-116 / 56-94 |
  | 3 | 2.5 / 4 / 6 | 0.04-0.18 | 0-3 / 380-440 | 0.65-0.73 | 107-123 / 58-91 |

  Naive brains (first grid) breed nowhere: fed 0.000-0.03, births 0.
- **4D passes at every setting**; births beat top-ups from ratio 1 up, and
  the wage barely matters (2.5 is as good as 6). **2D fails at every
  setting**: the worker attends only 25-42% of its shifts and collapses
  ~12-15 times per life, mostly body starvation.
- **Why the dimensions differ (measured, AI-LLM):** the play worlds already
  use hunger per dimension (5zorro's fixed unit, 2026-11-19): 4D's
  `metabolism_rate` is 0.0036 and `nutrient_decay` 0.00108, so a 4D body
  holds 1 / 0.0036 = 278 ticks of intake and nutrients 926 ticks; 2D's are
  0.01 and 0.003 (100 and 333 ticks). With no food but the wage, a body has
  to bridge the 200-tick off shift and, for a newcomer, the 300 ticks until
  it is adult and gets a post. 4D's reserve does; 2D's doesn't, so every 2D
  newcomer starves, collapses (waking far away on a 32-wide map) and
  churns. Probes at ratio 3, wage 6, 6k ticks: 2D with `metabolism_rate`
  0.002 (500 ticks): births 0 -> 18, top-ups 235 -> 116, collapses turn to
  nutrient starvation (its 333 ticks now bind); 4D with 0.002: births 65 ->
  102, top-ups 51 -> 10 (the population holds on births). Posts for
  children (`adult_age` 0) halve top-ups but don't bring births.
- **Against the prediction:** the worker breeds only at 3 x body and wage
  >= 4 (wrong: in 4D at every setting, in 2D at none); 0.5-1 x body can't
  carry the off-shift's food (wrong in 4D: body and nutrients are the
  store there, the pack isn't); naive lives on top-ups with pain a visible
  cause (top-ups right; pain ~0, wrong).
- **This is 5zorro's week-of-reserve idea measured from the other side:**
  the zero-food world works where a body's reserve (1 / metabolism) covers
  the gaps between wages, and the carry ratio stops mattering once it does.

**Unemployment wage (5zorro, 2026-11-21):** "wait, so we have been starving
all the newcomers/babies because they don't have an occupation until they
come of age? boo. lets make them be fed 'just enough to survive' via
'unemployment wages' up until their first occupation tick." (Only the
zero-food world starved them: elsewhere newcomers forage wild food until
they get a post.)
- **Rule (`unemployment_dole`, off by default; both engines):** an NPC is
  employed from the first tick of its first shift (`employed`, set by
  `work.tend`; newborns and top-ups start unemployed, a collapse doesn't
  undo it). At the start of each tick, after the workers are tended, every
  unemployed NPC (id order) whose lowest nutrient is below
  `starving_threshold` + `dole_margin` (0.05) or whose body is below
  `min_body_mass` + `dole_margin` is fed one bite (`bite_size`) from the
  soil, eaten as a meal (the food that best fixes its deficits, into the
  body). Just enough to survive: it hovers a bite above the starvation
  lines. Counter `work_dole` (mass).
- **Prediction (AI-LLM, before the rerun; mating worker, the same grid):**
  newcomers no longer starve before their first shift, so 2D's churn falls:
  2D worker births rise from 0-3 to 20-60 per 5k ticks at ratio 3, with
  top-ups still above births (an employed 2D body still has a 100-tick
  reserve against a 200-tick off shift), and in 2D the carry ratio now
  matters (ratio 3 beats 0.5 clearly). 4D births rise ~20%, top-ups fall
  by half. Naive brains: fewer collapses (newcomers fed), births still ~0
  (adults still can't feed themselves).
- **Results with the dole (`runs/o2-zero-food-check-dole.json`; 3 seeds x
  10k, late half, births and top-ups over 5k ticks):**

  | ratio | 2D worker births / top-ups | 2D naive births / top-ups | 4D worker births / top-ups (pop) | 4D naive births / top-ups |
  |---|---|---|---|---|
  | 0.5 | 24-31 / 188-206 | 0 / 239-251 | 226-256 / 0 (56-65) | 0 / 171-189 |
  | 1 | 23-36 / 166-202 | 0-1 / 230-250 | 315-405 / 0 (67-86) | 0 / 144-182 |
  | 3 | 31-35 / 172-190 | 0-2 / 227-248 | 333-391 / 0 (77-82) | 0 / 135-187 |

  (ranges over wages 2.5 / 4 / 6). Worker fed to mate 2D 0.10-0.36, 4D
  0.47-0.68; naive 2D 0.05-0.14, 4D 0.00-0.02. Collapses per life fell
  (2D worker 12-15 -> 4.2-5.1, naive 13-15 -> 5.2-5.9); the worker's
  collapses are now mostly stink (2D 48%, 4D 95%: up to 80 NPCs crowd 2
  posts without outhouses), pain still ~0.
- **Against the prediction:** 2D worker births 20-60 with top-ups above
  them (right: 23-37); the carry ratio clearly matters in 2D (wrong: ratio
  3 is only a little ahead of 0.5); 4D births +20% and top-ups halved
  (wrong, far bigger: births ~3-6x, top-ups 0, and the population grows
  past the top-up floor to 56-86); naive fewer collapses, births ~0
  (right).
- **Reading:** the unemployment wage was the missing piece in 4D: a worker
  world now carries itself on births at every carry ratio and wage. 2D's
  workers breed, but its bodies (100 ticks of reserve) still can't bridge
  the off shift well enough to replace the dead. Naive brains still feed
  ~0 in both, so a race loop here starts from brains with nearly nothing
  to tell apart; whatever they learn is new (attending, eating the pack).

**Zero-food race loop (5zorro, 2026-11-21: "Yes, both dims"):** carry room
1 x body, wage 4, pain 0.01, the unemployment wage; otherwise as rung B
(`o2_race_loop.py --food 0 --wage 4 --score fed+collapses --start
snapshots/o2-rungB-start-{2d,4d} --set
wage_rule=pack,eat_pack_action=true,forced_share=0,initial_food_fraction=0,carry_body_ratio=1,post_pain=0.01,unemployment_dole=true`,
6 nurseries x 20k, 8 scenarios x 1,200 ticks, pool 20, 4 rounds,
`snapshots/o2-loopZ-{2d,4d}`, `runs/o2-loopZ-{2d,4d}.json`). The loop's
worlds have outhouses (the check's didn't). Then its best race against the
start pool and rung B's best in rung B's world.

**Prediction (AI-LLM, before the run):**
- **Selection works here, where rung B's didn't:** in zero food every
  bite is wage, so fed goes with attending and eating the pack. Brains
  arm at round 3: fed to mate up from the start pool's ~0.01-0.1 (race
  fed) by +0.05 or more in 4D and +0.02 in 2D; attendance up +0.1 or more
  in 4D, +0.05 in 2D, over control; luck removed, attendance correlates
  with fed positively (Spearman > +0.3) in both, unlike rung B.
- **`eat_pack`:** stays a small share of bites (any eat eats the pack on
  bare ground), so no learning signal there; what rises is eating at all.
- **Pain:** stays a rare cause (brains don't camp), and leaving the post
  isn't selected for.
- **Back in rung B's world:** the zero-food brains attend more than the
  rung B loop's best and the start pool (+0.05 or more in both dims), but
  forage worse; fed to mate within 0.03 of rung B's best, collapses
  higher in 2D.

**Zero-food loop results (2026-11-22;** `o2_race_loop.py --report-only
--csv runs/o2-loopZ-{2d,4d}.json`; 2D 67 min, 4D 102 min). Raced halls,
mean over brains:

| round | arm | 2D attendance | 2D fed | 2D collapses | 4D attendance | 4D fed | 4D collapses |
|---|---|---|---|---|---|---|---|
| 0 | shared | 0.221 | 0.120 | 17.9 | 0.102 | 0.016 | 8.01 |
| 1 | brains / halls / control | 0.279 / 0.252 / 0.281 | 0.145 / 0.149 / 0.160 | 16.4 / 16.9 / 16.2 | 0.257 / 0.217 / 0.168 | 0.243 / 0.169 / 0.093 | 2.99 / 3.92 / 4.94 |
| 2 | brains / halls / control | 0.290 / 0.272 / 0.352 | 0.158 / 0.136 / 0.186 | 16.3 / 16.8 / 14.7 | 0.414 / 0.294 / 0.232 | 0.484 / 0.279 / 0.196 | 1.29 / 3.44 / 3.27 |
| 3 | brains / halls / control | 0.370 / 0.352 / 0.338 | 0.178 / 0.178 / 0.155 | 14.5 / 16.0 / 15.3 | 0.565 / 0.562 / 0.347 | 0.651 / 0.643 / 0.387 | 0.59 / 0.73 / 1.55 |

- **Does attending pay (luck removed):** Spearman of attendance with fed /
  collapses, every round and arm: 2D +0.84 to +0.94 / -0.78 to -0.98; 4D
  +0.89 to +1.00 / -0.44 to -0.96. The first world where it pays.
- **Control rises too** (4D attendance 0.10 -> 0.35, fed 0.02 -> 0.39):
  when attending pays, nursery selection alone finds it; races add +0.22
  attendance and +0.26 fed on top in 4D.
- **Crossover:** the distance threshold repeats: 4D parents 0.8-1.0 apart
  lose > 0.1 fed in a third of children (collapses +1.0); 2D beyond 1.0, 40%
  (collapses +2.1); under 0.8 children race like their parents.
- `eat_pack` stays ~0 (4D) and 1-3% (2D): any eat eats the pack on bare
  ground.

**Head to head (2026-11-22;** `o2_head_to_head.py --dims {2,4}`,
`runs/o2-h2h-{2d,4d}.json`): 20 brains per pool, 8 new scenarios x 1,200
ticks, in each world (mean over brains; se 0.001-0.03):

| world | pool | 2D attendance | 2D fed | 2D collapses | 4D attendance | 4D fed | 4D collapses |
|---|---|---|---|---|---|---|---|
| rung B | start pool | 0.233 | 0.461 | 3.08 | 0.125 | 0.905 | 0.010 |
| rung B | rung B best | 0.171 | 0.459 | 1.88 | 0.095 | 0.934 | 0.008 |
| rung B | **zero-food best** | **0.733** | 0.450 | 3.18 | **0.683** | 0.937 | 0.012 |
| rung B | zero-food control | 0.614 | 0.354 | 3.79 | 0.436 | 0.768 | 0.091 |
| zero food | start pool | 0.123 | 0.040 | 19.8 | 0.079 | 0.003 | 10.1 |
| zero food | rung B best | 0.110 | 0.048 | 20.0 | 0.066 | 0.001 | 12.2 |
| zero food | zero-food best | 0.540 | 0.286 | 11.2 | 0.633 | 0.737 | 0.39 |
| zero food | zero-food control | 0.393 | 0.196 | 14.4 | 0.366 | 0.403 | 1.59 |

Luck removed, attending pays in the zero-food world (Spearman with fed
+0.95 / +0.98) and not in rung B's (-0.21 / -0.10; with collapses +0.55 /
+0.29).
- **Reading:** the zero-food brains bring their attending into the world
  with food: 3-7x the attendance of rung B's best (2D 0.73 vs 0.17, 4D 0.68
  vs 0.10) and as fed (2D 0.450 vs 0.459; 4D's race fed saturates at
  ~0.93). What they give up is rung B's lower 2D collapses (3.2 vs 1.9,
  back at the start pool's level): rung B's own selection bought those.
  The control arm (nursery selection only) attends more but forages worse
  in both worlds, so the races kept foraging while the zero-food world
  added attending. 5zorro's "the learned relationships will make them
  shine": learned where attending pays, attending persists where it
  doesn't (yet), without costing food.
- **Against the prediction:**
  - Loop: 4D fed +0.05 or more over control (right: +0.26) and attendance
    +0.1 or more (right: +0.22); 2D fed +0.02 (right: +0.023), attendance
    +0.05 (wrong: +0.032); Spearman with fed above +0.3 in both (right:
    +0.84 to +1.00); `eat_pack` small (right).
  - Pain (a rare cause, leaving the post not selected): not measured by
    the races (no pain counts in race rows).
  - Rung B's world: more attendance than rung B's best and the start pool,
    +0.05 or more (right, far more: +0.50 to +0.59); forage worse (wrong:
    as fed); fed within 0.03 of rung B's best (right: within 0.01);
    collapses higher in 2D (right: 3.2 vs 1.9).
- **The dole overfeeds (found in the fifth review, 2026-11-26; measured):**
  when the nutrient trigger fires with all three nutrients low together (as
  in a top-up, whose nutrients decay in step), each dole bite fills
  satiation (+0.35 a bite, -0.01 a tick) faster than it lifts nutrients, so
  the trigger stays on and the dole feeds a bite most ticks: body mass climbs
  while the NPC still starves (reviewer, reference engine, 1 NPC from
  nutrients 0.1: body 1.0 -> 7.7 in 100 ticks). In the check world (worker,
  ratio 1, wage 4, 1 seed x 4k ticks): 2D dole 485 mass against 1,147 wage
  payments (each <= 0.8; so the dole is a large share of 2D's food),
  unemployed bodies mean 0.71, max 2.06; 4D dole 153 mass against 4,117
  payments (a small share), unemployed bodies mean 0.48, max 1.3. So the 4D
  results with the dole mostly stand; 2D's dole-era births (check 23-37,
  the loop's 2D) are partly dole-fed. Fix proposed (5zorro's call): count a
  dole bite only where it helps (skip the nutrient trigger when the best
  food's satiation is high, or one bite per N ticks), then rerun the check
  (~6 min) and, if 2D moves, the 2D loop (~1 h) and head to head.
- **The dole fix (5zorro: "can you fix the unemployment wage and rerun?",
  2026-11-26; built):** the nutrient trigger feeds only when the food the
  bite would pick has satiation <= `dole_satiation` (default 0, an empty
  stomach for it); the body trigger isn't gated. `dole_satiation` 1.0 is
  the old rule exactly. The satiation itself is the timer: no new NPC
  state. The array engine prefilters the trigger in arrays (the logged
  performance gap). Probe (reference engine, 3 newcomers standing still,
  1,500 ticks, measured): 2D old rule body mean 4.0 / max 8.4, dole 66
  mass, all dead; gated body mean 1.1 / max 1.6, dole 20, all dead; 4D
  identical under both (all live).
- **Why an idle 2D newcomer dies whatever the dole does (model-generated,
  consistent with the probe):** satiation caps how fast any eater can
  refill a nutrient: one bite per food type per satiation_gain /
  satiation_decay = 35 ticks at empty, so per nutrient at most
  nutrition_per_bite x (0.9 + 0.1 + 0.1) / 35 = 0.0047 a tick. 2D's
  nutrient decay is 0.003, but 0.0075 standing still (idle x2.5): over
  the cap. 4D's is 0.00108 / 0.0027: under it. With idle hunger off, the
  gated dole holds 2D nutrients >= 0.15 (deaths there were stink from
  standing in their own poop). And nutrients come with mass: holding them
  costs ~0.011 mass a tick, a body near 1.1 at metabolism 0.01 (2D) and
  the same in 4D (both scale by 0.36), so "just enough" is a body near
  1.1, not 0.35. The old test of it passed vacuously (dead NPCs left
  `sim.npcs`); it now runs with idle hunger off and checks all three live.
- **Prediction for the rerun (written before it, 2026-11-26):** same grid
  as the dole grid (3 seeds x 10k ticks, ratios 0.5/1/3 x wages 2.5/4/6).
  Predict 2D worker births fall by at least a third at wage >= 4 (old
  30.7-36), and the dole column is smaller than the probe's 485, because
  the old rule's extra bites built the body that breeding draws on. 4D
  worker births within +-10% of the old (226-405), because the 4D probe
  was identical under both rules. Belief from: measured (probe),
  model-generated (the cap). Wrong if: 2D births within +-15% of the old,
  or 4D moves more than 10%.
- **Rerun results (measured, `runs/o2-zero-food-check-dole2.json`; old
  rule rerun `runs/o2-zero-food-check-dole-old2d.json`, 2D worker,
  `--set dole_satiation=1.0`):** 4D: every cell identical to the old grid
  (HIT: the gate never fired there). 2D worker births at wage >= 4: 27.7 /
  36 / 29 / 34.3 / 35.3 / 30.7 against the old 30.7 / 36 / 28 / 29.7 /
  34.7 / 34.7: within +-15% (MISS). The old rule rerun matches the old grid
  exactly (HIT: 1.0 is the old rule) and its dole mass (late half, mean
  over seeds) is 404-493 against the gated 401-500, no higher (second
  MISS: I had predicted >= 10% higher). Two MISSes on one question, so no
  further quick test; the account instead:
  - Assumptions: (a) the reviewer's runaway (one idle NPC, all nutrients
    set to 0.1) happens in the check world; (b) the fifth review's high
    unemployed bodies (mean 0.71, max 2.06) came from that runaway.
  - Both MISSes contradict (a): the gate barely changes how much the dole
    feeds, so the ratchet is rare there. Against (b): holding three
    nutrients costs a body near 1.1 (above), so 0.71 mean is under the
    nutrient-balanced body, not overfed.
  - Scale: a local case (one NPC, nutrients bottomed out together,
    standing still) that vanishes at population scale, where newcomers
    mostly don't start from that state.
  - What the evidence proves: the gate stops the runaway where it happens
    (probe, tests) and changes nothing measurable in the check. What it
    doesn't: that the review's "2D partly dole-fed" was overfeeding. The
    dole is a large share of 2D's food (~400-500 mass per late half vs
    2D's wage) because it is what keeps 2D newcomers alive, as 5zorro
    asked; that is the design, not a leak.
  - So 2D didn't move: the 2D loop and head to head stand and weren't
    rerun. The gate stays as the default (it costs nothing measured and
    removes a real failure mode).
- **Open (for 5zorro):** what next with brains that attend:
  - rung B again from the zero-food best (does a world where attending
    costs wear it off under selection?);
  - rung C (no walk-in: do they come back on their own for the shift?);
  - 2D, where the zero-food world is still weak (bodies hold 100 ticks):
    5zorro's week-of-reserve idea;
  - races to measure pain and the post-leaving it should teach.

## O2: next and open (2026-11-20/21, third compaction; superseded above)
- **Pack check read (2026-11-20):** results, the probe and what they mean
  are above ("Pack check results", "Probe results"). Short version: old
  brains can't use a packed wage; a worker that eats its pack on shift does
  about as well as in the meal world, and one that eats only off shift
  collapses twice as often.
- **Decided (5zorro, 2026-11-20): "Backpack world".** Rung A trained in the
  pack world and its halls were raced (plan above, "Rung A in the backpack
  world", results 2026-11-21): no average selection for attendance; one
  borderline 2D jumper (n101 s201, race 0.28); pack eating on shift rose
  in 4D, and in 2D it follows attendance.
- **5zorro's idea (2026-11-21), not built: carry room = 2 x the nutrients.**
  "can each inventory be at least the size of 2x the nutrition need
  sources? ... if they need 3 nutrients, then they should have an inventory
  of 6." Facts: `carry_capacity` is one total over all food types (default
  1.0; the pack world uses 2.0); a bite is 0.2 food and gives up to 0.15 x
  0.9 of its rich nutrient, so a full nutrient from empty is ~7.4 bites
  (~1.5 food) of its rich food, before satiation; a shift's wage is 1.72
  (2D) / 0.82 (4D) at the harder targets, so 6 holds ~3.5 (2D) or ~7 (4D)
  shifts. What it would touch: the inventory sense is inventory / carry
  room, so old brains would sense packs 3x emptier than at 2 (the M2
  recheck at carry 2 would need repeating at 6); pickups could hoard more
  wild food; more mass sits in packs. Not known yet: whether carry room 2
  limits anything (the pack wage leaves what doesn't fit in the soil with
  no counter, a known gap), so the first step would be a counter for
  unpaid wage, then the pack check and the M2 recheck at carry 6. As a
  rule it would be a Config field (rule 5), e.g. carry room per nutrient.
- **Race loop: built and running (5zorro, 2026-11-21: "Finish the race
  loop").** `scripts/o2_race_loop.py` (tests in
  `tests/test_research_scripts.py`: selection by arm, the score never reads
  attendance, scenarios shared within a round and new across rounds,
  crossover pairs, weight distance). Arms brains / halls / control; round
  0 shared, from the M2 pools; nursery seeds 300 + 10 x round + k in every
  arm. Running in the backpack world at the harder targets (carry room 2,
  as decided before the carry-room idea): 6 nurseries x 20k ticks, 8
  scenarios x 1,200 ticks, pool 20, 8 + 8 crossover pairs, 4 nursery rounds
  (3 selections). Out: `snapshots/o2-loop-{2d,4d}`,
  `runs/o2-loop-{2d,4d}.json`; read with `--report-only --csv`.
- **Smoke run, seen before the prediction** (2D, 3 nurseries x 1.5k
  ticks, 2 scenarios): round 0 halls race 0.15 attendance, 0.08 fed to
  mate; within-hall parents' weight distance 0.24, across-hall 0.77.
- **Prediction (AI-LLM, before the run):**
  - Fed to mate rises under race selection: the brains arm's raced halls
    beat control's by round 3 in 2D (fed has brain variance there, r 0.77
    per scenario) and less clearly in 4D (r 0.37).
  - Attendance follows only as far as it goes with fed to mate (luck
    removed, 2D +0.40, 4D +0.11): brains arm minus control by round 3
    +0.03 to +0.08 in 2D, under +0.03 in 4D; control flat (within 0.02 of
    round 0). No arm reaches the meal-world jumpers' 0.5-0.6.
  - Halls arm: a gain no bigger than the brains arm's (one lineage, less to
    choose from).
  - Crossover (5zorro's similarity factor): across-hall parents are at
    least 1.5x as far apart as within-hall ones, and their children lose
    more fed to mate against their parents (across child - parents below
    within) in most arm-rounds.
- **Results (2026-11-21;** `o2_race_loop.py --report-only --csv
  runs/o2-loop-{2d,4d}.json`; ~2.1-2.3 h per dimension, rounds 14-40 min).
  Raced halls (all 6 nurseries' entries), mean over brains:

  | round | arm | 2D attendance | 2D fed | 2D collapses | 4D attendance | 4D fed | 4D collapses |
  |---|---|---|---|---|---|---|---|
  | 0 | shared | 0.173 | 0.173 | 2.76 | 0.115 | 0.786 | 0.047 |
  | 1 | brains / halls / control | 0.195 / 0.173 / 0.151 | 0.242 / 0.255 / 0.196 | 3.25 / 3.45 / 2.56 | 0.115 / 0.123 / 0.124 | 0.813 / 0.810 / 0.784 | 0.036 / 0.030 / 0.039 |
  | 2 | brains / halls / control | 0.210 / 0.150 / 0.184 | 0.334 / 0.363 / 0.223 | 3.28 / 3.09 / 2.64 | 0.117 / 0.124 / 0.133 | 0.861 / 0.836 / 0.810 | 0.033 / 0.051 / 0.053 |
  | 3 | brains / halls / control | **0.222** / 0.152 / 0.162 | **0.361** / 0.351 / 0.217 | 3.84 / 3.03 / 2.64 | 0.118 / 0.114 / 0.137 | **0.855** / 0.800 / 0.781 | 0.036 / 0.049 / 0.080 |

  Best hall's attendance at round 3: 2D brains 0.288, halls 0.177,
  control 0.206; 4D 0.127 / 0.121 / 0.149. `eat_pack` stays under 1.3%
  of bites everywhere.

  Crossover children minus their parents' mean, by the parents' weight
  distance (160 pairs per dimension, every arm and round):

  | distance | 2D pairs | 2D fed | 2D collapses | 4D pairs | 4D fed | 4D collapses |
  |---|---|---|---|---|---|---|
  | < 0.4 | 38 | +0.006 | +0.06 | 62 | -0.002 | -0.00 |
  | 0.4-0.6 | 26 | +0.002 | +0.18 | 48 | -0.010 | +0.01 |
  | 0.6-0.8 | 39 | +0.008 | +0.17 | 17 | -0.016 | -0.00 |
  | 0.8-1.0 | 17 | -0.034 | +0.20 | 0 | | |
  | > 1.0 | 40 | -0.029 | +0.53 | 33 | **-0.488** (all lose > 0.1) | **+1.27** |

  Spearman with distance: 2D fed -0.24, collapses +0.16; 4D fed -0.56,
  collapses +0.52. Within one hall: mean distance 0.49 (2D) / 0.47 (4D);
  across halls 0.97 / 0.73.
- **Against the prediction:**
  - Fed to mate rises under race selection (right): brains minus control
    at round 3, 2D +0.144, 4D +0.074 (clear in both, not "less clearly" in
    4D).
  - Attendance follows only as far as it goes with fed (right): 2D brains
    minus control +0.060 (in the +0.03 to +0.08 range), 4D -0.019 (under
    +0.03). Control flat: 2D within 0.022 of round 0 (about right), 4D
    rose 0.115 -> 0.137 (wrong, by a hair, with its collapses rising too).
    No arm near the meal-world jumpers' 0.5-0.6 (right: best hall 0.29).
  - Halls arm gains no more than brains (right): its attendance is at or
    below control's in both; its fed gain is close to the brains arm's in
    2D (0.351 vs 0.361), smaller in 4D (0.800 vs 0.855).
  - Crossover, across at least 1.5x as far apart as within: 2D 9 of 10
    arm-rounds, 4D 3 of 10 (wrong in 4D: race-selected pools converge, and
    the control arm's pools mix lineages inside a hall: its round 3
    within-hall pairs sat at 0.84). Children lose more across than within:
    2D 6 of 10, 4D 8 of 10 (right, "most").
- **Not predicted:**
  - **The parents' weight distance, not hall membership, predicts a broken
    child, and in 4D it is a threshold:** below a distance of 0.8 children
    race like their parents (fed -0.00 to -0.02); above 1.0 every child
    loses (fed -0.49 on average, collapses +1.27). No 4D pair fell between
    0.8 and 1.0: lineages were either close or far. 2D degrades gently
    (fed -0.03, collapses +0.5 above 1.0). This is 5zorro's similarity
    factor, measured.
  - **In 2D, selecting on fed to mate raises collapses:** the brains arm's
    halls collapse 3.84 per 1,000 ticks vs control's 2.64 (+45%), the
    halls arm's 3.03. Bodies fill (fed to mate) while a nutrient starves,
    the 2D pattern seen in races before (attenders eat more and still
    starve on a nutrient). Scoring fed alone has this cost; option C (fed
    and collapses) would weigh it.
  - Race selection also narrows the pool: the brains arm's across-hall
    distance falls 1.22 -> 0.79 -> 0.60 (2D) and 0.88 -> 0.60 -> 0.45 (4D)
    by round 3, so its later children are safe to breed.
- **Reading:** races make selection work where nurseries alone didn't:
  fed to mate climbs in both dimensions within 3 selections, and in 2D
  attendance climbs with it (+0.06 over control), the first rung A
  setting where attendance rose on average. It doesn't create a jump. For
  breeding (the head-to-head race), a mate within weight distance ~0.8 is
  safe in 4D and one beyond 1.0 isn't.
- **M2 recheck (2026-11-21):** the M2 pools still pass M2 under today's
  physics and as O2 uses them (section "O2: race-based selection loop").
- **Designed (2026-11-21; 5zorro chose fed to mate, 4 rounds, and testing
  brains vs halls):** the race-based
  selection loop (section above, "O2: race-based selection loop").
- **Proposed next (for 5zorro):** build the race-based selection loop
  (5zorro: "we could simply measure and/train based on only races"): run
  many short nurseries, race their halls on shared scenarios, seed the next
  round from the best-racing halls, repeat. Not built; needs a design pass
  (round length, how many nurseries, what the race scores: attendance alone
  or fed to mate and collapses too, rule 6).
- **Where O2 stands (2026-11-20):** calibration works (one grid + the
  solver hits a two-measure hardness target in both dimensions); rung A
  training at equal hardness selected no attendance; attending pays and is
  selected within nurseries; jumper nurseries hold consistent halls
  (races), jumps are rare (5 of 18), so discovery is the bottleneck; over
  60k more ticks 4D jumper halls stall (population cap, no collapses) and
  2D jumper halls erode (attenders starve on a nutrient under the
  same-food penalty). Built in response: the pack wage and `eat_pack`
  (off by default).
- **Next (proposed, for 5zorro after the pack check):** if the pack world
  widens the worker - naive gap, train rung A in it (with the new output
  warm-started) and select by races (5zorro: "we could simply measure
  and/train based on only races"): many cheap nurseries, race their halls,
  keep the jumpers. A race-based selection loop is not built.
- **Open for 5zorro:**
  - Head-to-head breeding race ("4 brains at the start and the first to
    breed wins") with the similarity factor: extra points for similar-mate
    choices vs letting the child carry the cost (rule 6); similar vs kin
    avoidance pulls (plan "Races").
  - Same-food penalty for workers: kept as one rule; the pack wage is the
    answer chosen so far ("occupations generally should not be rewarding
    'requiring long distance travel'").
  - Heal threshold 0.4 hard-coded in both engines (rule 5); a Config field
    would be a rule change.
  - Keeping or deleting snapshots: `snapshots/o2a` 93 MB,
    `o2a-{gentle,harder}-{2d,4d}` ~140 MB, `o2-long` 106 MB (none
    M2-checked).
  - Older: idle hunger multiplier in O2 worlds; the just-in-time outhouse
    trigger; why 4D pools n101-n103 never breed.

## O2: next and open (2026-11-19, second compaction; superseded above)
- **Done since the first compaction:** rung A trained and scored
  (`o2_rung_a.py`: attendance rose only in 4D pool n100); floor probe
  (`o2_floor.py`: selection follows what attending passes on); 2D food and
  hunger ladder; hunger-vs-rewards equivalence (rejected 1:1); shortfall
  defined (starving share, one line for both arms); calibration on the naive
  M2 pools (`o2_calibrate.py`); hunger fixed per dimension (5zorro).
- **Next (5zorro, 2026-11-19):** (1) recalibrate in the training world
  (nursery rules, food x wage grid, look for patterns; done, "Grid
  results"; the collapse-floor test is done, "Collapse-floor results":
  the floor is part of the cause, and the ceiling-normalized peak matches
  across dimensions); (2) done, "Confirmation results": gentle (0.25, 22%)
  and harder (0.35, 8%) settings confirmed in both dimensions; (3) done,
  "Step 3 results": no selection for attendance at either target; payoff
  probe done, "Payoff results": attending pays and is selected (within
  nursery), but training doesn't respond; races (`o2_race.py`, "Race
  results"): the nurseries that jumped hold consistent halls of fame, so
  the bottleneck is discovery; next (proposed): continue the jumper and
  sibling nurseries and race again (long term), then race-based selection;
  previously (2) calibrate the
  work season on two measures, starving share and fed to mate, with wild
  food and wage; (3) train rung A there in 2D and 4D
  (`o2_rung_a.py` takes `--food` and `--wage`; run each dimension on its
  own with `--dims` when their settings differ, and give each its own
  `--out`/`--csv`); prediction first. Hunger stays as trained (fixed).
- **Open questions for 5zorro:**
  - Idle hunger: 5zorro, "i don't want to penalize idling for foragers or
    occupationers"; "If idling becomes a problem then hopefully the lever
    would be how we train the manager net". Only standing at the post on
    shift is exempt (backward compatible). Offered, not decided: setting
    `idle_hunger_multiplier` 1 in O2's worlds (a setting, no rule change).
    New evidence (2026-11-26): satiation caps nutrient refill at ~0.0047 a
    tick per nutrient (research-tuning), so standing still in 2D (0.0075)
    starves an NPC however it is fed; and the survival-mechanics expert's
    sources (`experts/survival-mechanics/notes.md`) find games and physiology
    charge less hunger at rest, not more.
  - Outhouse trigger: built as "just in time" (ticks to overflow <= way +
    2), not the proposed fixed 80%; 5zorro hasn't confirmed.
  - 4D: 3 of 4 pools (n101-n103) never breed in any arm, even fed and
    gathered. Why, for n101: its brains almost never choose "mate" (measured
    2026-11-28; numbers in plan-m3's lever-ladder note). n102-n103 not probed.
- **Rungs after A:** B (all optional, still delivered), C (no walk), then
  outhouse visits optional (5zorro: "one of the last ones that becomes
  optional"); brains would need an outhouse sense (direction) first.

## Known gaps (fourth pre-compaction review, 2026-11-21)
Since the third compaction: no `sim/` change (15 commits, scripts and docs
only); 494 tests pass (37 research-script tests) and the fingerprints are
unchanged, both checked in
this review.
- **`o2_race_loop.py`:** only its pure parts are tested (selection, score,
  scenarios, crossover pairs, distance, ranks); `run_round`,
  `next_pools`, `export`, `build_pool` and the report ran only as smoke
  runs and real runs. Resuming a saved run needs its nursery snapshots on
  disk (`build_pool` reads them). Round 0's nurseries are reused by label
  = the start pool's path, so re-exporting a different pool into the same
  folder would be silently reused (export to a new folder instead).
  `--export` overwrites its folder without asking, and writes a
  hall-of-fame-only folder (`load_brain_pool` reads it; `load_snapshot`
  can't). `distance` uses the private `Brain._arrays`.
- **Race measures:** in 4D, race fed to mate (1,200 ticks from full bodies)
  sits near its ceiling (0.88-0.94) where calibration reads ~12%, so it
  ranks brains poorly there; collapses per scenario are noisy in 2D (r ~0.25).
  A longer race, or fed read over the race's second half, would fix the
  first (not done).
- **`o2_rung_a.py`'s pack-bite count** is a heuristic (the pack shrank by
  at most a bite while the NPC stayed put); untested.
- **`o2_check.py`'s `--arms` / `--pack-on-shift`:** smoke-run only.
- **Performance:** a race-loop round takes 33-43 min (18 nurseries x 20k
  ticks, then 360 brains x 8 scenarios); each race task is one hall (20
  brains in a row), so with 18 halls on 10 workers the last wave idles.
- **Calibration:** `o2_target` returns its nearest point even when nothing
  is within tolerance; the report says so, but a script reading only the
  numbers wouldn't notice.
- **Still open from the third review:** `new_output_bias` not validated;
  no counter for wage that doesn't fit the pack; `o2_surprise` patches
  `work.meal` at import; `o2_longterm` reuses checkpoints without checking
  rules; `o2_longterm`, `o2_surprise`, `o2_payoff` untested.
- **Disk:** ~880 MB of O2 snapshots, none M2-checked (5zorro's call).

## Known gaps (third pre-compaction review, 2026-11-20)
- **Sim (security/stability):** `new_output_bias` isn't validated in
  Config (a NaN or inf would only be caught by `Brain.check` at warm
  start); the pack wage silently leaves in the soil whatever doesn't fit
  the carry room (no counter for unpaid wage); `Brain.add_output` relies on
  outputs being actions then memory units (tested, but a new output kind
  would break the index).
- **`o2_surprise.py` patches `work.meal` at import** (to count wage food),
  so importing it changes `work.meal` for that process; it should patch
  inside `play` only. Its "stretches with no birth" count is approximate
  (assumes every founder alive with a post every day).
- **`o2_longterm.py` reuses a checkpoint if the folder exists**, without
  checking its rules (unlike `mr1_ladder.reusable`).
- **`o2_floor.py`'s report pools lives across nurseries;** read payoffs and
  differentials within nursery with `scripts/o2_payoff.py` (added in this
  review from the scratch analysis).
- **Untested:** `o2_longterm`, `o2_surprise`, `o2_check`'s pack-eating
  worker, `o2_payoff` (smoke runs and reproduced numbers only).
  `o2_race.grid`, `o2_target.bilinear/solve`, `o2_calibrate.ceiling`,
  turnover and origin split have tests.
- **One-off analyses still not in scripts:** the soil/food halo around
  outhouses and the hall turnover check (`hall kept`) were heredocs; their
  numbers are in the plan.
- **Performance:** races cost ~10 min for 16 4D halls x 6 scenarios
  (batches of 6 worlds per entry); `o2_surprise.Events` walks live NPCs in
  Python every tick (fine at 30 founders).
- **Disk:** ~340 MB of O2 snapshots unchecked against M2 (5zorro's call).

## Known gaps (second pre-compaction review, 2026-11-19)
- **Starving share has two definitions:** `o2_floor` averages per life
  (lives with 50+ optional-half ticks); `o2_calibrate` reports per NPC-tick
  and per life (lives seen 100+ ticks). Compare like with like (the
  naive-vs-trained claim was corrected for this). Pick one for the
  calibration rule (per NPC-tick is what the population feels; per life is
  what selection sees).
- **The calibration world isn't the training world:** `o2_calibrate` uses
  play rules; training uses nursery rules (`collapse_age_penalty` 600).
  Calibrate under nursery rules too before trusting a target for training.
- **Probe code is repeated:** `o2_rung_a.Attend`, `o2_floor.Lives`,
  `o2_calibrate.Shortfall`, `o2_stink.Probe` and `o2_step0.Intake` each walk
  the live slots every tick; a shared `scripts/o2_probes.py` would keep
  their definitions in one place.
- **Untested:** `o2_floor.Lives` (origin attribution, hall entry, death
  detection), the end-to-end `o2_rung_a` train/score and `o2_calibrate`
  runs (smoke-run only). `rank`/`spearman`, `compare`, `Attend` and
  `Shortfall` have unit tests.
- **`o2_floor.rank` is O(n x unique values)** (a loop of masks): fine at
  ~8k lives (seconds), quadratic beyond.
- **The selection differential sees only traceable channels** (births and
  hall-of-fame copies); copies of the living (53-81% of 2D new NPCs) are
  scored the same way but untraceable. A hook recording the top-up pick
  would make it exact.
- **`runs/` holds ~25 MB of O2 JSON** (per-life records; gitignored);
  `snapshots/o2a` 93 MB, not checked against M2 (deleting is 5zorro's call).
- **Gap fixes from the first review are done** (below): outhouse safe only
  on the poop tick, meal and record guards, `meta.json`, timing.

## Known gaps (pre-compaction review, 2026-11-19)
Fixed the same day, before rung A: the outhouse spares only the NPC that
pooped there that tick (it was camp-safe); `tend` caps a meal at the full
wage (a crafted `shift_ticks` can't claim more), `check_worker` refuses
`to_outhouse` without a post, and `check_work_settings` refuses a meal wage
over 10,000 bites (`work.MAX_MEAL_BITES`); run metadata is `meta.json` in
all three training scripts (`mr1_ladder.read_meta` still reads an old
`mr1.json`). Timed (one nursery Simulation, rung A settings, pop ~30, ~25
workers): 2D 1.34 -> 2.19 ms/tick, 4D 2.05 -> 3.09; the work phase is
27-32% of a tick, ~0.03 ms per worker. A 60k-tick nursery is ~2-3 min, so
no speed-up needed yet; at hundreds of workers per world, vectorize `tend`.
Still open:
- **The poop is instant on arrival** (no poop duration).
- **Outhouse cells receive stink from neighbors** (diffusion); only
  emission is off there. With `poop_diffusion` > 0 (default 0), outhouse
  poop would also spread to cells that do emit.
- **The walk override is written twice** (reference `work.walk_target`;
  the array engine inline, now with the outhouse priority); only the engine
  tests guard it. Same for the stink mask (World.step and
  `Batch._world_step_part`) and the no-damage mask.
- **No unit tests for the O2 research scripts** (`o2_check.StayAtWork`,
  `o2_stink.Probe`); only `o2_step0.Intake` is tested.
- **Measures:** "fed to mate" counts body mass only (not health or
  cooldown); `Intake` undercounts a little on stats-reset ticks.

## Known gaps (pre-compaction review, 2026-11-18)
- ~~**`set_rule` skips the work checks**~~ Fixed in O2: `set_rule`
  refuses `day_length` and `outhouses` with posts on and re-runs
  `check_work_settings`, reverting on error.
- **No checked way to assign a post from outside:** a controller (the LLM
  pawn, O4) setting `npc.post` out of range would crash at the next work
  phase (IndexError), and nothing re-checks it mid-run (only snapshots
  are checked). Add `assign_post(npc, k)` with checks in O4.
- **Senses written twice:** `work.sense` (reference) and
  `Batch._work_senses` (array) must match; only the engine tests guard it.
- **Per-worker Python loop:** the work phase and the walk build an NPCView
  per worker per tick (`work.tend`). Fine at 10 posts per world (O1 ran 21
  min vs MR2's 25); not measured per tick, and it won't scale to hundreds
  of workers without a vectorized version.
- ~~**`o1_occupations.py` saves its metadata as `mr1.json`**~~ Fixed
  2026-11-19 (all three write `meta.json`).
- **Counters are events:** `work_late` includes adults assigned
  mid-shift; `work_left` repeats every wander (gotchas.md).
- **Snapshots on disk:** snapshots/mr1 51 MB, mr2 101 MB, mr2b 104 MB, o1
  67 MB; none pass M2 as saved and all rebuild from their scripts.
  Deleting them is 5zorro's call (standing rule: keep only M2-passing).

## Measures
- Punctuality: share of shifts started on time; fallback walks per shift;
  ticks frazzled per life; leaving the post mid-shift.
- Foraging as in M2 (diet, food types per life, lowest nutrient,
  collapses by cause, births), to see what work costs the forager.
- Switch cost: the action mix in the first Q + 10 ticks after each switch
  against later.
- Compute per tick, one net vs two.
- Compared by nursery, not by scoring seed (MR2's lesson), against a
  no-occupation control trained the same way.

## O0 decisions (5zorro, 2026-11-18: "Use the defaults")
- **Wages: yes, small.** `wage` 0.4 (two bites) of the food rich in the
  worker's lowest nutrient, paid into its hands (up to carry room) at the
  first tick after a clean shift (on time, never walked back), taken from
  the soil like a top-up's body (mass conserved).
- **Direction, not smell:** the post's direction is sensed exactly, at any
  distance.
- **Day 300, shift 100, frazzled 100 ticks;** frazzled = nutrient decay x 1.5
  and action temperature x 2.
- **Who works:** posts are the limit. `n_posts` per world (10 in the O1
  experiment); adults take free posts lowest id first; everyone else is a
  free forager.
- **Built details (O1):** shift starts are spread evenly over the day (post
  i starts at i x day / n_posts); posts are placed by keyed draws (keyed.POST),
  so a world's posts follow from its seed and needn't be saved. The fallback
  walk overrides everything, controllers included (the script takes over), and
  holds the reaction queue at "stay", so nothing stale fires on arrival. A
  worker that collapses mid-shift wakes elsewhere and is walked back.

## Slices
- **O0. Decisions (5zorro):** wages yes or no; direct direction or smell;
  day length, shift length and frazzled effects as proposed or changed;
  which NPCs work (every adult, or a share of them, leaving free foragers).
- **O1. Posts, shifts and the fallback, one brain.** Build the clock, posts,
  assignment, senses, fallback walk, frazzled, wages if chosen; both
  engines, snapshots, tests (mass with wages; 4D; old snapshots load with
  posts off; engines match). Train nurseries from the M2 pools (Q = 3, no
  memory) with posts on. Prediction to be written before the run.
  - **Built (2026-11-18):** `sim/work.py` (shared rules), both engines,
    `Config.n_posts` and friends, work senses last (after queue and slots),
    warm starts widen old brains, 30 tests plus engine cases (2D, 4D with
    queue, mixed batches); fingerprints unchanged. Untrained brains in a
    smoke run leave their post 5-9 times per shift (they wander off as soon
    as they're walked in).
  - **Experiment** (`scripts/o1_occupations.py`): control (no posts) vs posts
    (10 per world), Q = 3, no memory, 3 nursery seeds per M2 pool, 60k
    ticks; scored 5 x 10k: control, **naive** (control brains with posts on,
    work senses at zero weight) and posts. By nursery.
  - **Prediction (AI-LLM, before results):**
    - Naive: on time ~0-5%, leaves several times per shift, paid ~0.
    - Leaving falls most: "stay while on shift and within reach" is one
      conditional, and every leave costs 100 frazzled ticks. Posts arm
      left per shift at most half of naive's in most nurseries.
    - On time rises less (it needs heading out *before* the shift, from the
      time-to-shift sense): 2D 10-30%, 4D 5-15%; paid follows on time.
    - Selection is weak (frazzled costs ~50 ticks of hunger; a wage is two
      bites; 10 of ~40-60 NPCs work), so foraging barely moves: posts vs
      control diet and food types within noise, collapses a little higher
      in most nurseries; births follow bistability as usual.
  - **Results (2026-11-18, 21 min;** `--report-only`**).** Mean over
    nurseries (2D 6, 4D 12); change vs control with nurseries down/up:

    | | 2D naive | 2D posts | 4D naive | 4D posts |
    |---|---|---|---|---|
    | on time (per shift start) | 0.4% | 0.5% | 0.1% | 0.06% |
    | left per shift | 7.1 | 8.0 | 12.7 | 12.5 |
    | walk ticks per shift | 22.7 | 23.8 | 21.6 | 21.4 |
    | paid | 0 | 0 | 0 | 0 |
    | collapses | +0.23 (0/6) | +0.18 (2/4) | +0.002 (1/11) | +0.001 (1/11) |
    | food types per life | -0.001 | -0.009 | -0.11 (12/0) | -0.09 (11/1) |
    | births | -35 (6/0) | -186 (5/1) | -2.5 | -6.7 |

    - **Nothing was learned.** After 60k ticks with posts, workers are as
      unpunctual as brains that never had a job: almost never on time,
      walked in, then off again within a few ticks (the queue holds "stay"
      for Q = 3 ticks after arrival, then the brain wanders), 7-13 times a
      shift; no wage was ever earned. Posts minus naive on time: 0.00 in
      every nursery.
    - **The job costs foraging** (both arms, so from working, not
      training): 4D food types per life -0.1 in 11-12 of 12 nurseries;
      2D collapses up in most nurseries.
    - **2D posts-arm births fell to the top-up floor** (203 -> 17, 5 of 6
      nurseries; population 30); naive only -35. Training with posts left
      most 2D nurseries not breeding. Cause open (workers walked and
      frazzled all shift may rarely mate, so lineages that breed lose out?).
    - **Prediction check:** naive right (on time ~0, leaves several times a
      shift, unpaid). "Leaving falls by half" and "on time 5-30%" **missed**:
      no change at all. "Foraging barely moves" missed in 4D (-0.1 food
      types) and in 2D births.
    - **Reading (not yet tested):** lateness is nearly free to selection.
      The hall of fame ranks lives by collapses (relative to the
      population) and births; frazzled hunger x 1.5 barely moves
      collapses in these lenient worlds (4D +0.001), and a wage of two
      bites never comes. So nothing rewards a punctual brain over a
      wandering one, while working costs foraging for everyone. Next
      probe: measure what a shift costs a worker (collapses, births, lowest
      nutrient, workers vs free foragers in the same worlds), and check a
      hand-built "stay while on shift" controller earns wages and stays
      unfrazzled, before changing any rule (5zorro decides).
- **O2. Work feeds them, then the support comes off** (above): steps 0-3,
  ladders A, B, C. One brain, no task score.
- **O3. Two nets.** Add the worker net and the shift switch; same training
  and scoring as O1, paired by nursery. Prediction first.
  Relay item O3 (5zorro, 2026-11-28): "freeze the forager, train only the worker net,
  switch by the shift". Transition points (marked by relay leg-20261128-2003):
  - **O3a** the worker net and the switch built in both engines, off by default
    (`worker_net`, `worker_lead_ticks`, `freeze_forager`), tests at dims 2 and 4,
    fingerprints unchanged, committed;
  - **O3b** the experiment (two nets with a frozen forager against the one-brain arm,
    paired seeds), predicted first, run and recorded here.
  Implementation choices (the AI-LLM's, not 5zorro's; change freely): the worker net
  starts as an exact copy of the forager when a pool without one seeds a world (so a
  warm start behaves exactly as before, and the worker specializes from there); it
  keeps the forager's shape, so its memory outputs exist but are unused (the forager
  keeps the recurrent memory running, as designed); `freeze_forager` stops mutation in
  the forager and its memory net, and at a crossover (a birth, a crossover top-up) the
  child takes its first parent's forager and memory net whole, since crossing them would
  make new foragers; only the worker nets cross (every draw is still made, so the
  worker's draws, which come last, don't shift). Selection still chooses among the pool's
  foragers; it just can't change them. A spawn into an empty hall of fame still gets a
  new random brain (seeded worlds start with a full hall). `worker_lead_ticks` defaults
  to 10. Births cross the worker nets with their own coins, so a child's worker differs
  from its forager even without mutation.
  - **O3a built (2026-11-28):** `sim/brain.py` (`worker`, `split_worker`, `worker_rate`,
    frozen `mutate`/`crossover`), both engines' decide (`work.worker_in_charge`, counter
    `worker_ticks`), population arrays `ww1..wb2`, `seed_brains` splits; tests
    `tests/test_worker_net.py` and two `test_engines` cases (2D; 4D with memory slots and
    a frozen forager); fingerprints unchanged; 604 tests pass. Not built: the design's
    switch event for barks (it belongs to O4, "switch events"). `worker_ticks` counts
    NPC-ticks in the worker net's hours, not actions it picked (a controller, the
    fallback walk or a queued action may still decide the tick). Review fixes (same
    day): both engines count it before any controller; the worker mutates at the
    forager's rate (same shape, so the same budget; no separate rate).
  - **O3b, the experiment (relay leg-20261129-000342; design the AI-LLM's, change freely):**
    rung C's race loop again (same settings, start pool `o2-loopZ-best-{2d,4d}`, nursery
    and scenario seeds; "O2: rung B again and rung C" above) with
    `worker_net=true,freeze_forager=true`, rounds 0-3, against rung C's own rounds 0-3
    (`runs/o2-loopC-{2d,4d}.json`), judged by nursery like O2 (`scripts/o2_by_nursery.py`).
    Rung C because it's where the one brain failed in 2D (the race bought foraging, not
    attending). Queue `runs/relay-O3/queue.json`, csv `runs/relay-O3/o3b-{2d,4d}.json`,
    nurseries `snapshots/o3b-{2d,4d}`. Script changes for it: `o2_race.fit` gives a one-net
    brain a worker (an exact copy of its forager) in a worker-net world; race rows count
    `worker_ticks`; the loop's crossover check crosses as the world does (frozen: workers
    only).
    - **Prediction (the AI-LLM, before results; private predictions log, "item O3b"):**
      round 0 attendance within +-0.05 of rung C's (2D 0.473, 4D 0.316), fed at most 0.02
      below; round 3 brains arm attendance 2D >= 0.53 (rung C 0.480), 4D >= 0.515 (rung
      C's), fed within 0.05 of rung C's (2D 0.366, 4D 0.913). Reason: with the forager
      frozen, selection can act only on the shift hours, where attending pays.
    - **Results (2026-11-29; 2D 64 min, 4D 106 min; `o2_race_loop.py --report-only --csv
      runs/relay-O3/o3b-{2d,4d}.json`, `o2_by_nursery.py`).** Attendance, mean over
      nurseries (raced halls); rung C, one brain, the same rounds in brackets:

      | round | 2D brains | 2D control | 2D halls | 4D brains | 4D control | 4D halls |
      |---|---|---|---|---|---|---|
      | 0 (shared) | 0.545 (0.473) | | | 0.530 (0.316) | | |
      | 1 | 0.496 (0.530) | 0.483 (0.464) | 0.648 (0.519) | 0.604 (0.457) | 0.564 (0.379) | 0.676 (0.429) |
      | 2 | 0.547 (0.592) | 0.579 (0.387) | 0.671 (0.519) | 0.726 (0.466) | 0.647 (0.307) | 0.739 (0.291) |
      | 3 | 0.612 (0.480) | 0.573 (0.388) | 0.645 (0.448) | 0.663 (0.515) | 0.647 (0.214) | 0.718 (0.412) |

      - **Two nets attend more than one brain, and keep it.** Every O3b arm ends round 3
        above rung C's same arm in both dims (2D brains +0.13, control +0.19; 4D brains
        +0.15, control +0.43), and fed is no lower: round-3 brains arm fed 2D 0.399
        (0.366), 4D 0.932 (0.913); collapses 2D 2.73 (2.42), 4D 0.029 (0.031). In rung C the
        one brain's control arm lost attendance every round (4D 0.38 -> 0.21); with the
        forager frozen it doesn't (4D 0.56 -> 0.65).
      - **Most of the lead is protection, not new learning.** The start pool raced
        untouched on round 0's scenarios (`scripts/o3b_start_race.py`; `runs/relay-O3/start-{2d,4d}.json`)
        attends 2D 0.576, 4D 0.460. One-brain nurseries lowered that in round 0 (2D -0.10,
        mostly one nursery, n1 at 0.21; 4D -0.14, every nursery); frozen-forager nurseries
        kept it in 2D (-0.03) and raised it in 4D (+0.07, 6/6 nurseries). Gains from
        round 0 to 3: 2D +0.07 (rung C +0.01), 4D +0.13 (rung C +0.20).
      - **The race adds little over nursery selection here:** brains minus control at
        round 3 is 2D +0.039 (ahead in 2 of 6 nurseries), 4D +0.016 (5 of 6); the halls
        arm (whole halls kept) attends most in both dims. Attending pays with luck
        removed: Spearman of attendance with fed +0.70 to +0.96 (2D), +0.88 to +0.94 (4D).
      - The worker net is in charge of 8.3-9.0 NPCs per race-world tick (30 founders), the
        lead plus shift hours.
      - **Prediction check:** round 0 missed (2D +0.07, 4D +0.21 above rung C, not within
        0.05); round-3 attendance (2D 0.612 >= 0.53, 4D 0.663 >= 0.515) and fed held. The
        follow-up (start pool = O3b's round 0) held in 2D, missed in 4D. Slow thinking and
        the reframed question are in the private predictions log, "item O3b follow-up".
      - Not measured: food types per life (O2's foraging-cost part), and whether drift or
        selection erodes the one brain's attending in round 0 (the splitting test: rung
        C's round-0 nurseries with mutation off).
  - **O3c, an NPC assembled from two halls (5zorro, relay Shelf O3, 2026-11-29; measured 2026-11-29;
    `scripts/o3c_two_halls.py --report-only`, rows `runs/relay-O3/o3c-2d.json`).** The forager from a
    foraging hall, the worker net from Z3's 2D zero-food hall (`snapshots/z3-best-2d`), the forager frozen,
    the shift clock switching; raced in O3b's 2D world (rung C's, wild food). Forager hall (the AI-LLM's
    pick, as 5zorro asked): the M2 pools the plans warm-start 2D from (`hdist ... n100`, `n101`), every
    brain raced alone on one scenario set; the best forager is the highest race fed (n101 entry 14, fed
    0.176). The pools were then raced on a second scenario set, so the pick isn't scored on the scenarios
    that chose it. Mean over 20 brains (SE):

    | pool | attendance | fed | collapses per 1,000 |
    |---|---|---|---|
    | assembled: the best forager + each of Z3's 20 worker nets | 0.546 (0.010) | 0.366 (0.009) | 1.83 |
    | assembled-20: n101's 20 best foragers paired by rank with them | 0.528 (0.011) | 0.296 (0.011) | 1.94 |
    | Z3's 20 alone (one net forages and works) | 0.464 (0.016) | 0.237 (0.005) | 4.21 |
    | n101's 20 best foragers alone | 0.085 (0.004) | 0.129 (0.008) | 2.36 |
    | O3b's round-3 kept pool (trained in this world) | 0.748 (0.003) | 0.489 (0.002) | 2.39 |

    - **The assembled NPC keeps both, and beats each half alone:** it attends more than Z3's
      brains alone (+0.08) and is fed nearly 3x the foragers alone, with the fewest collapses of all.
      The prediction (attendance at least Z3-alone's minus 0.05, fed at least forager-alone's minus 0.03)
      held.
    - It stays well below O3b's pool, whose forager and worker were selected in this world: halls from
      other worlds give a working start, not the best NPC. The M2 foragers feed poorly here (0.13; they
      never met wages, packs or posts), so the forager half is the weaker one.
    - One forager for all 20 beats 20 different ones (fed 0.366 vs 0.296), so the single best forager
      carries the feeding.
    - **4D (measured 2026-11-29; `o3c_two_halls.py --dims 4 --report-only`, rows `runs/relay-O3/o3c-4d*.json`).**
      Worker hall: Z5's `snapshots/z5-best-4d`; forager hall (the AI-LLM's pick): the M3 pools the plans warm-start
      4D from (`arena-fixed/persist-n100..n103-r35`, 40 each), best racer n103 entry 32 (fed 0.950 on set 9). O3b's
      4D world (wild food 0.0022, wage 3.49, size 10). Mean over 20 (SE), set 10:

      | pool | attendance | fed | collapses per 1,000 |
      |---|---|---|---|
      | assembled: the best forager + each of Z5's 20 | 0.353 (0.017) | 0.926 (0.006) | 0.001 |
      | assembled-20 (paired by rank) | 0.306 (0.023) | 0.863 (0.012) | 0.007 |
      | Z5's 20 alone | 0.450 (0.022) | 0.476 (0.032) | 2.79 |
      | the hall's 20 best foragers alone | 0.069 (0.003) | 0.904 (0.007) | 0.012 |
      | O3b's round-3 pool | 0.759 (0.006) | 0.976 (0.001) | 0.009 |
      | assembled, worker memory clamped (below) | 0.571 (0.014) | 0.983 (0.002) | 0.000 |
      | Z5 alone, memory clamped | 0.491 (0.018) | 0.496 (0.031) | 2.93 |

      - **As built, the assembled 4D NPC feeds (0.93, nearly 2x Z5 alone) but attends 0.10 less than Z5 alone**,
        unlike 2D. Not lateness (`--lead 30`: 0.350), not newborns or the body's fed state (`--split`: fed founders
        attend 0.37 assembled vs 0.75 in Z5's own worlds).
      - **The cause: memory.** The engine keeps the forager writing the 2 memory units every tick, also while the
        worker net acts (`Simulation.decide_all`), so an assembled worker net reads memory it never wrote. Clamping
        each worker net's memory inputs at its own mean on-shift memory (folded into its hidden biases;
        `--clamp-worker-memory`, the neuroevolution expert's design, its notes §4.9) lifts the assembled NPC to 0.571
        attending and 0.983 fed: above each half alone, as in 2D.
      - **For the manager net** (5zorro's subnets from their own halls): a frozen subnet taken from another hall needs
        its own memory (written while it acts, perhaps with a short burn-in), a clamp like this one, or co-training
        with the net that writes the memory (O3b's case). Which is 5zorro's design call; it's on the relay's Shelf.
- **O4. Switch events and controller assignment.** The event stream for
  barks, the LLM pawn's "assign occupation" seam (no frazzled), the
  player-delays-a-worker case from 5zorro's examples.
- **O5. Sandbox duties.** Task tiles at a post that open on timers, first
  come, first served (5zorro, 2026-11-03). Refined by 5zorro (2026-11-29):
  - **Today a post is one cell.** "At the post" means within reach: Manhattan
    distance 1 or less (the cell and its axis neighbours; `within_reach` in
    `sim/work.py`).
  - **An occupation area is bigger, with stations.** For example, a 2x3 area in
    2D with the grindstone in the bottom left and the forge in the top right.
  - **Each station has an occupation-specific smell** that the worker can detect
    on shift. Sandboxing then means moving between stations.
  - **Three kinds of task:**
    - decaying timers: an order at a restaurant until the customer leaves, or
      shaping the metal before the heat leaves;
    - counting up: "this has to be hammered at exactly tick x, or it goes bad";
    - filler when nothing else is open: "you should do the accounting books
      sometime".
  - **Partial success counts:** an NPC that handles all the kinds is great; one
    that handles only one is better than nothing. So the rungs can add the kinds
    one at a time.
  - **The pressure:** sandboxing on post pays a better wage than only standing at
    the post. Then hunger rises round by round until only those who sandbox
    survive (item Z's pattern).
  - **Choosing the task:** at first a script picks which task is open; the
    worker net chooses "stay" or "sandbox", and walks between stations by
    their smells. The net choosing among tasks is a later rung.
  - **Rest reuses this:** a rest area is an occupation zone with no shift, and
    sandboxing on a bed switches rest on (5zorro, 2026-11-29).
  - **Transition points:** O5a the area, its stations and the first task kind
    (a decaying timer; 2D, a 2x3 area, two stations) built in both engines, off
    by default, tests and fingerprints passing; O5b the wage gap and the hunger
    ends calibrated; O5c the rounds, recorded here. More task kinds follow, one
    at a time.
  - **The AI-LLM's choices** (station smells, how the script picks the task,
    timer lengths), made in O5a (relay, 2026-11-29); `sim/sandbox.py` holds the rules,
    `Config.sandbox*` the settings. None changes 5zorro's design above; change freely:
    - **Area:** `sandbox_width` x `sandbox_depth` (2 x 3) cells along axes 0 and 1, from
      the post's cell upward; other axes stay at the post's coordinate (N-dimensional, as
      the posts' ring layout). With sandbox on, "at the post" (wage ticks, the walk, post
      pain, the within-reach sense) means within reach of the post's cell or anywhere in
      the area (`work.at_post`).
    - **Stations:** two, at the area's opposite corners: the post's own cell (bottom left)
      and the far corner (top right), 3 steps apart in a 2 x 3 area.
    - **"Smell":** not a diffusing field yet. With sandbox on, the work senses gain 2 +
      dims inputs: a task is open at my post, its time left (/ `sandbox_task_ticks`),
      and the direction to its station (/ half the world, like the post's direction).
      So the worker smells the station that has work, the way it already senses its post.
      A field per station (a smell that spreads) is a later choice if this proves too easy.
    - **How the script picks the task:** one task per post at a time, only on shift. The
      first opens at the shift's first tick; the next `sandbox_gap` (5) ticks after one
      ends (done or expired); stations alternate (0, 1, 0, ...). No random draws, so the
      engines need no new keyed purpose.
    - **Timer (decaying kind):** a task stays open `sandbox_task_ticks` (20) ticks, its
      opening tick included, then expires. 20 covers the 3-step walk between stations
      several times over; O5b's calibration may shorten it.
    - **The action:** `sandbox`, a new output after `dig` (old brains gain it at the low
      new-output bias, like `eat_pack` and `dig`). It works the open task when the NPC holds
      that post and stands on the task's station; it resolves with `dig`, after every other
      action, in the tick's priority order, so the first such NPC gets it (first come, first
      served); otherwise it's refused (counted).
    - **Pay:** each task done adds `sandbox_wage` to the worker's next wage payment (a meal
      break or the shift's end), out of the soil like the wage (mass conserved). Default 0;
      O5b sets the gap against the plain wage. Needs the graded wage rules ("meal", "pack").
    - Counters: `sandbox_opened`, `sandbox_done`, `sandbox_expired`, `sandbox_unfinished` (still
      open when the shift ended), `sandbox_refused`; opened = done + expired + unfinished (+ one
      open now).
  - **O5a built (2026-11-29):** `sim/sandbox.py`, both engines (state per world `tasks`,
    `sandbox_done`; the action in the dig phase; senses; `work.at_post`), snapshot fields,
    `tests/test_sandbox.py` and two `test_engines` cases (2D pack wage; 4D with the worker
    net and compost holes); off by default. Checked 2026-11-29: the full suite passes and
    `scripts/fingerprint.py`'s six hashes are unchanged (the ones recorded in plan-m3-births).
    Review fixes the same day (fresh review): a brain from a posts world without sandbox
    now warm-starts a sandbox world through `seed_brains` (the sandbox senses are their own
    trailing input group; before, it was refused); the bonus pays at wage 0; tasks still open
    at a shift's end are counted; tallies of the dead are dropped once a day; a loaded
    snapshot's sandbox state is range-checked. Logged, not fixed (private open items): the
    array engine's per-NPC sandbox loops (~10-15% slower per tick with sandbox on, measured by
    the review), and "at the post" written in three places.
  - **O5b, the wage gap and the hunger ends (2D, measured 2026-11-29, rerun twice after review fixes;
    `scripts/o5b_calibrate.py --report-only --csv runs/relay-O5/calib-2d-stay.json`).** Z's zero-food world
    (`z_calibrate.py`'s rules) with `sandbox=true`; the plain wage cut to f x 4.0, each task done paying `sandbox_wage`
    s. Z3's 2D hall (`snapshots/z3-best-2d`, 20) raced clonal (`brain`: they never sandbox, their sandbox senses start
    at zero weight) and in **mixed** worlds, where every 5th founder also runs a hand-built sandboxer (a probe in the
    script, not a rule). Why mixed: one task at a time per post, so ~15 clonal sandboxers share it (~0.3 tasks each a
    shift), while a nursery's first sandboxers are rare and get most of the tasks. The AI-LLM's choices, change freely:
    f and s; the script ignores the brain's eat_most/eat_need (no ground food: these brains use them to stand still);
    while it steers a founder it fills the reaction queue with its choice (else it runs 3 ticks late), and when it
    lets go it refills the queue with `stay`, as the engine does for its own walk-to-post control; race attendance
    (`o2_rung_a.Attend`) counts the area as "at the post", as wages do (unchanged with sandbox off). No outhouses
    (`outhouses` off, as in Z's worlds). Collapses per 1,000 founder ticks, clonal / mixed sandboxers / mixed others:

    | hunger x | 0.2 | 0.25 | 0.3 | 0.35 | 0.45 | 0.6 |
    |---|---|---|---|---|---|---|
    | f 0.25, s 0.4 | 0.15 / 0.02 / 0.15 | 0.45 / 0.02 / 0.43 | 1.27 / 0.09 / 1.19 | 1.82 / 0.21 / 1.79 | 2.60 / 0.47 / 2.54 | 9.94 / 1.68 / 9.32 |
    | f 0.5, s 0.4 | 0.02 / 0.00 / 0.03 | 0.04 / 0.01 / 0.04 | 0.10 / 0.03 / 0.09 | 0.28 / 0.09 / 0.25 | 1.25 / 0.36 / 1.10 | 3.12 / 1.23 / 2.86 |

    - **Two corrections (2026-11-29 and 11-30, reviews of 4bf9ade and b8243aa).** The first run's script left its last
      choice in the reaction queue when it let a founder go (stale actions ran for the next ticks) and also steered
      newborns whose id was a multiple of 5; that run (`calib-2d.json`) showed sandboxers collapsing only about half as
      often, with no hard end. The second (`calib-2d-fixed.json`) refilled the queue with the brain's own choice, which
      gave scripted founders a zero-delay eat_pack; removing it moved little (x0.6: 1.53 -> 1.68). Clonal worlds are
      identical in all three runs (they never run the script). ~50-80 refused `sandbox` a mixed world remain (~1
      clonal), cause not yet traced.
    - Scripted sandboxers do 66-70 of the 77-81 tasks opened per world; clonal worlds do none (the script keeps no
      per-founder task counts, so the plain founders' share in mixed worlds isn't recorded). At f 0.25, once collapses
      appear (x0.3 and up), sandboxers collapse **5-13x less** than the other founders in the same worlds (x0.3 13x,
      x0.35 8.5x, x0.45 5.4x, x0.6 5.5x); at f 0.5, 2.3-3.1x where collapses appear (x0.45, x0.6). s above ~0.4 is
      mostly lost to pack room (the first run's note from an s 0.8 run that wasn't saved).
    - **Ends:** f 0.25, s 0.4: easy end x0.3 (clonal 1.27: a few collapses to rank by, Z5's lesson); **hard end x0.6**
      by Z2's thresholds, barely (clonal 9.94 >= 5, sandboxers 1.68 <= 1.7). f 0.5: easy end x0.45, no hard end.
    - **Next (5zorro, 2026-11-30):** not the rounds yet. Card O5r (relay Shelf) rescopes O5: a memory gym first (relay
      item G1, the chime), then per-NPC tasks, three task kinds, a discrimination test, and only then the rounds.
  - **O5s: card O5r's steps 1-3 (relay item O5s, approved through 5zorro's comment on card G2-a, 2026-12-05).**
    Design written 2026-12-06 by relay leg-20261206-040418, before any code; the AI-LLM's choices, each with its
    reason. They keep 5zorro's design above (stations by their smells, a script picks the task, three kinds, partial
    success counts), so none needs a card; a choice that would change it goes to the Shelf instead.
    - **Facts it rests on (checked in the code, 2026-12-06):** several NPCs can stand on one cell (the crowd sense
      counts others in the same cell, `sim/simulation.py`; only eating is one NPC per cell), so per-NPC tasks can
      share the station cells. The clock senses today are the work senses "on shift" and "time until the next
      shift starts" (/ day; `sim/work.py` `work_inputs`). Step 2's shown count is the task's own "time left"
      sense, so no new clock sense is needed until the count is hidden (that version is a memory test: after G3).
    - **Step 1, per-NPC tasks** (rule `sandbox_per_npc`, off by default): each post holder on shift gets its own
      task record (station, opened, next, count, as `sim.tasks` has per post), kept per NPC id, on its own
      schedule (the first shift tick it holds the post, then `sandbox_gap` after its last task ended); only its
      owner can work it, at the shared stations. The senses read the owner's own task. Why: card O5r measured
      ~15 clonal workers sharing one task (~0.3 tasks a shift each), so crowding hid what one brain can do. State
      per world in both engines through the shared helpers in `sim/sandbox.py`, as today; saved in snapshots.
    - **Step 2, the task kinds, one at a time, each with its own "needs work" smell.** The smell is the senses
      the countdown already has (open, time left, direction to its station), one set per kind, shown only to
      the task's owner. Why: those senses already act as a smell (strength and a gradient's direction) and
      5zorro asked for scripted senses that "act like smells" (card G2-a); a diffusing field per station would be
      a bigger rule for no new information at this rung. In order:
      (a) the countdown (built); (b) **the filler** (the accounting books): a third station at the area's middle
      cell, always open on shift, paying `sandbox_filler_wage` per press done (lower than `sandbox_wage`: a
      starting 0.1, against the countdown's 0.4) at most once every `sandbox_filler_ticks` (a starting 10), so
      pressing it on every tick is no money pump; pay from the soil as the wage is (rule 1); (c) **the count-up**:
      opens at a station with a target `sandbox_countup_ticks` ahead (a starting 6); a press on the target tick
      pays `sandbox_wage`, a press on the station before it spoils the task (counted as spoiled), and it expires
      on the tick after the target. Its "time left" counts down to the target, shown (the hidden version waits on
      the memory results). Starting values are tuned in step 3 so the script can earn them.
    - **Step 3, the test before training:** a hand-built script (the best case: `scripts/o5b_calibrate.py`'s
      sandboxer, extended to walk to the most urgent open task by its smell, press on the right tick, and fall
      back to the filler) and untrained brains (the floor: the effort-0.5 pool, `snapshots/g2a-effort05-best-2d`,
      whose new kinds' senses seed at zero weight) in clonal 2D worlds at hunger x0.3. Measured, per kind: the
      share of its own tasks done; with two open, how often the more urgent is done first; the count-up's
      on-target share; the filler's share of shift ticks with nothing else open. A measure that the script can't
      pass is fixed before any training (it would be a broken stick).
    - **Transition points:** O5s1 per-NPC tasks built in both engines, off by default, tests (both engines,
      `tests/test_engines.py`) and fingerprints passing, committed; O5s2b the filler, same bar; O5s2c the
      count-up, same bar; O5s3 the test script and its measurement recorded here. Step 4 (training) is a later
      relay item.
    - **O5s1 built (2026-12-06, relay leg-20261206-040418):** `sandbox_per_npc` (`sim/config.py`; `sim/sandbox.py`
      "Per-NPC tasks"). Both engines share it through `sim/sandbox.py`: one helper (`_advance`) now runs a post's
      record and an NPC's alike, and `act` and `sense` read the record the NPC works (`task_of`). With the chime,
      an NPC's station is drawn keyed on its id and only it hears it. Per-post records stay idle in this mode, so
      the viewer and the gym, which read them, show no task there yet (O5s3's script will read `task_of`; the
      viewer reads each worker's own since 2026-12-08, `scripts/view.py` `worker_tasks`). Tests:
      `tests/test_sandbox.py` "Per-NPC tasks" (own task per worker on a shared station, senses, settings, a
      snapshot resumes), `tests/test_engines.py` cases "sandbox per-NPC tasks ... (O5s)" in 2D (with the chime
      buffer and effort) and 4D, the engines compare the per-NPC records. Fingerprints unchanged (six hashes equal
      to the previous commit's on this machine).
      After the fresh review (2026-12-06): `sandbox_per_npc` can't change mid-run (it is in `STRUCTURAL`); the
      per-post helpers `chiming` and `workable` refuse a per-NPC world; a dead owner's open task counts as
      unfinished when its record is dropped, so opened = done + expired + unfinished + open still holds; direct
      tests for the per-NPC chime, a record made mid-shift and the dead owner. The scripts that read `sim.tasks`
      are open items (`gotchas.md`).
    - **O5s2b built (2026-12-06, relay leg-20261206-080428):** `sandbox_filler` (`sim/config.py`; `sim/sandbox.py`
      "The filler"), off by default, works with shared or per-NPC tasks. The AI-LLM's choices, beyond the design
      above: the filler station is the middle cell at offsets ((width - 1) // 2, (depth - 1) // 2), so an area of
      2 x 2 or less is refused (its middle would be a task station; today's 2 x 3 gives offsets (0, 1)); a press
      during the wait is refused (counted `sandbox_refused`, and with `sandbox_effort` it still costs), a paid one
      counts `sandbox_filler_done`; its smell is the last sense group, 2 + dims: ready now, the wait left
      (/ `sandbox_filler_ticks`, standing in for the countdown's "time left", which a filler doesn't have), and the
      direction to its station, all dark off shift. Its pay joins the task pay in `sandbox.bonus`, so a payment is
      due at wage 0 when only the filler pays (`sandbox.pays`). Tests: `tests/test_sandbox.py` "The filler" (the
      station, settings, at most one pay per wait, closed off shift, pay with the wage and mass conserved, senses,
      snapshot and the dead dropped, a sandbox pool seeds a filler world), `tests/test_engines.py` cases "sandbox
      filler ..." in 2D (per-NPC tasks, effort) and 4D (shared tasks, wage 0), in a 1 x 3 area so random brains
      press the filler 13 and 5 times a run (2 x 3 gave 1 and 0). Fingerprints unchanged (predictions.md "item O5s
      step 2b": F1, F2 HIT).
    - **O5s2c built (2026-12-06, relay leg-20261206-080428):** `sandbox_countup` (`sim/config.py`; `sim/sandbox.py`
      "The count-up"), off by default. The AI-LLM's choices, beyond the design above: it needs `sandbox_per_npc` (a
      shared count-up would be spoiled by any of a post's ~15 workers pressing early); each holder has one count-up
      record (`sim.countup`) beside its countdown, on the same schedule rules (first at the shift's first tick,
      then `sandbox_gap` after the last ended), alternating stations from station 1, so at a shift's start it and
      the countdown sit at opposite corners and the two can be open at once (step 3's "which first" measure); its
      pay goes through the task tally (`sandbox_wage`); one press does one thing, in this order: the count-up on
      its target, the filler, the countdown, then a count-up spoiled early (so working the countdown on a station
      the count-up shares never spoils it); `sandbox_countup_ticks` must be shorter than the shift. Its smell is the
      last sense group (2 + dims): open, ticks to the target (/ `sandbox_countup_ticks`, 0 on the target tick),
      direction to its station. Counters `sandbox_countup_opened`, `_done`, `_spoiled`, `_expired`, `_unfinished`
      (opened = the other four + open now; a dead owner's open record counts unfinished when dropped). Tests:
      `tests/test_sandbox.py` "The count-up" (both engines: pays on the target only, spoils early, expires late,
      not spoiled by the countdown on its station, senses, the tallies add up, snapshot), `tests/test_engines.py`
      cases "sandbox count-up ..." in 2D (with the filler and effort) and 4D. Random brains in those cases do
      0-2 count-ups and spoil 0-1 a run, so the done and spoiled paths rest on the unit tests. Fingerprints
      unchanged (predictions.md "item O5s step 2c": C1, C2 HIT; C2's first run found a filler sense bug, fixed).
    - **O5s3, the test before training (2026-12-06, relay leg-20261206-080428; `scripts/o5s_test.py`, results
      `runs/relay-O5s/test-2d.json`, report `--report-only`).** G2a's effort-0.5 world (zero food, two posts, wage
      1.0, `sandbox_wage` 0.4, `sandbox_effort` 0.5) at hunger x0.3 with all three kinds on at their starting
      settings (countdown 20 ticks, gap 5; filler 0.1 every 10 ticks; count-up 6 ticks); clonal 2D worlds, the 20
      brains of `snapshots/g2a-effort05-best-2d` x 8 scenarios x 1,200 ticks, two arms: `script` (a hand-built
      controller steers every worker on shift: the countdown if it still leaves time for an open count-up, else
      waits on the count-up's station for its tick, else the filler; it eats for itself) and `brains` (the floor,
      as they are; their filler and count-up senses at zero weight). Summed over 160 worlds an arm:

      | measure (card O5r's test) | script | brains |
      |---|---|---|
      | countdowns done / opened ("go to the station with the open task") | 0.945 | 0.121 |
      | count-ups done on target / opened ("hit the exact tick") | 0.730 | 0.006 |
      | count-ups spoiled (pressed early) / opened | 0.000 | 0.069 |
      | "pick the most urgent of two": of task presses with both open, the one with fewer ticks left | 0.683 | 0.124 |
      | pairs open at once with both done (the AI-LLM's addition, see below) | 0.789 | 0.003 |
      | idle shift ticks spent on the filler ("fall back to the filler") | 0.219 | 0.120 |
      | paid filler presses per world | 92.8 | 83.6 |
      | refused presses per world | 383 | 2,775 |
      | collapses per 1,000 founder ticks | 0.26 | 0.56 |

      - **Every measure but the filler's separates the best case from the floor by 5x or more**, so the sticks
        work. The script's ceiling is below 1 for the count-up: on its missed target ticks the engine was walking
        the worker (late to its shift, or to the outhouse) or it was still on its way (a 1-brain check: 134 and
        53 of 187).
      - **"Most urgent first" scores the best plan as wrong:** with a countdown (20 ticks) and a count-up (6) open,
        the best plan often does the countdown first while the count-up can still be made. So beside card O5r's
        measure the script reports "pairs both done"; which one is the stick for training is 5zorro's call
        (Shelf). A test of urgency between two tasks of one kind needs two countdowns open at once, which this
        world doesn't make (one countdown per worker).
      - **The filler is a weak stick here:** idle stretches are short (the count-up is open most of a shift) and
        partly spent walking, so even the script spends only 0.22 of idle ticks on the filler; and the brains earn
        it nearly as often as the script (presses anywhere pay when they land on its cell, 2,775 presses a world).
        A first version, paid presses x wait / idle ticks, went above 1 (tasks split idle stretches) and was
        dropped.
      - **The script had to eat for itself:** the first version kept only the brain's eat_pack and starved its
        workers (8.4 collapses per 1,000): the other eat actions eat the pack in a zero-food world (`gotchas.md`).
        Predictions S0-S4 and R1-R4 in the private log ("item O5s step 3"; R1-R4 all HIT).
      - **Not tuned:** the design above says the starting values are "tuned in step 3"; step 3 ran at them
        unchanged, since the script earns every kind at those values. The filler's weak separation is the one
        open tuning question (card O5s-a, option c).
      - **Next:** step 4 (training) is a later relay item; Shelf card O5s-a asks for it and for the urgency stick.
  - **O5L: the loiter world (relay item LW; 5zorro, attended 2026-12-06: bred workers "always press down" off
    shift and should loiter near their next shift; the spam pressers walk down too).** Facts and 5zorro's words:
    `openitems.md` (private) "Off-shift wandering in the sandbox world" and "Spam pressers walk down too; moving
    shifts". Design written 2026-12-06 by relay leg-20261206-110526, before any code; the AI-LLM's choices, each
    with its reason. All three rules are off by default, in both engines, with fingerprints unchanged.
    - **LW1, the ring (`sandbox_margin`, cells; 0 = off).** The occupation area grows by that many cells on every
      side along axes 0 and 1; the ring counts as at the post (wages, the walk, post pain, the within-reach sense,
      all through `sandbox.in_area`) but holds no station: the stations keep their cells, so they are now inside
      the ring. Why: a down-walker held in the 2 x 3 area ended on station 1's row (5zorro's problem case 1); with
      a ring it ends on a row with no station. Run value 1 (5zorro: "at least one cell"): the area is then 4 x 5.
    - **LW2, moving shift places (`post_moves`, on or off).** At a post's first tick off shift, before its workers
      are tended, its cell is drawn again: `World.random_cell` on the keyed stream (tick, post, purpose
      `keyed.POST_MOVE`), so off walls, and from the seed alone. Its outhouse, area and stations follow (they are
      computed from the cell); the quiet cells (outhouse poop emits no stink) are recomputed, so poop left in the
      old outhouse starts to stink. From that tick the direction-to-post sense, the walk and post pain use the new
      place: a worker knows its next shift's place for the whole time off shift (5zorro: "shift planned to be in
      x,y", then z,w). The cells are saved in snapshots when the rule is on. Why at the shift's end and not its
      start: the sense then points at the next place all the time off shift, which loitering needs.
    - **LW3, the too-far pain (`post_far_pain` per tick, `post_far_distance` steps; 0 pain = off).** Off shift, a
      post holder more than `post_far_distance` steps (wrapped, summed over axes, as the walk counts them) from its
      post's cell takes `post_far_pain` damage a tick, cause "far" (its own cause, so a collapse says which pain);
      not while on its way to the outhouse, as post pain. With `post_pain` inside the area this leaves a band to
      loiter in. Run values: distance 8 and pain 0.005. Why: with the 4 x 5 area the farthest area cell is 5 steps
      from the post's cell, so the band holds 125 cells (145 within 8 steps, less the area's 20); the measured
      off-shift mean is 9.5 steps from the post (openitems), so today's habits sit just outside it. Half
      `post_pain` (0.01) is the gentle start (5zorro on WL: "start gentle"): a worker who walks straight to its next
      place after the shift's end (a new place is ~16 steps away on a 32-cell map) loses ~0.04 health a day, while
      one far for all 200 ticks off shift loses 1.0, a collapse, so the pressure is real. Rule 6: this is a
      consequence 5zorro chose, like post pain, so a result says brains can learn loitering under pressure, not
      that it emerged.
    - **Transition points:** LW1, LW2 and LW3 each built, tested (unit tests and a `tests/test_engines.py` case)
      and committed on its own; LW4 the four arms' loops run; LW5 measured and recorded here.
    - **Built (2026-12-06):** LW1 98fe649, LW2 4c53554, LW3 cf3cdc2; tests `tests/test_loiter.py` and four engine
      cases; fingerprints unchanged. LW1's commit already carried LW2's and LW3's config fields (unused until their
      own commits). After the fresh review: `post_moves` can't be switched mid-run, and loading refuses saved post
      cells without it or with cells that aren't whole numbers.
    - **LW4-LW5, four arms raced and measured (2026-12-06, relay leg-20261206-110526).** Loops from
      `snapshots/g2a-effort05-best-2d` in G3's world with the chime off, 6 rounds of Z's schedule (commands
      `runs/relay-LW/commands.txt`): A today's rules; B the walk off, the ring, moving places; C B plus the far pain
      (8 steps, 0.005); D C with the worker net in charge all day. Kept pools `snapshots/lw-{a,b,c,d}-best-2d`.
      Measured (`runs/relay-LW/measure.py`: 20 entries x 4 seeds, round 5's world, founders' ticks once they hold a
      post), shares of off-shift ticks:
      | pool in world | band (outside the area, within 8 steps) | in the area | farther | one-way moves | attendance |
      |---|---|---|---|---|---|
      | start in A | 0.207 | 0.098 | 0.695 | 0.894 | 0.524 |
      | A in A | 0.192 | 0.096 | 0.711 | 0.922 | 0.512 |
      | start in C | 0.136 | 0.040 | 0.825 | 0.897 | 0.073 |
      | B in B | 0.165 | 0.116 | 0.719 | 0.889 | 0.262 |
      | C in C | 0.180 | 0.145 | 0.676 | 0.690 | 0.265 |
      | D in D | 0.188 | 0.149 | 0.663 | 0.754 | 0.344 |
      - **What it shows:** without the walk script and with moving places, attendance collapses (0.52 -> 0.07 for
        the start pool) and six rounds win back a third of it (B 0.26, C 0.27, D 0.34). The arms learned "walk to the
        post", on and off shift alike: off-shift time moved from far away into the area itself (post pain's cells),
        evenly across the time off shift, not in the band and not as waiting for the shift (check S2). The far pain's
        own effect is less one-way walking (C 0.69, D 0.75 vs B 0.89 and A 0.92: A's brains still walk "down", the
        habit 5zorro saw). The far pain is weak at this hunger: 5% of the collapses in C's worlds, body starvation 87%.
        Fed rose 16x in C (0.010 -> 0.162). Collapses per 1,000 founder-ticks in the loops' own round-5 races: A 10.9,
        B 16.8, C 16.0, D 14.1 (round 0: A 0.9, B 16.3, C 19.3, D 20.3).
      - **Presses and accidents** (the item asked for presses on a station with its task open vs elsewhere; what was
        measured is the world totals of tasks done vs refused presses, every NPC, and founders' presses on vs off
        shift; accidents are founders', summed over the 80 worlds): the start pool in C did 2.4
        tasks a world with 3,748 refused presses, C's pool 7.0 with 4,527 (A in A 40.1 with 7,886: a fixed place
        keeps the spam pressers paid). The start pool spams the poop action (108,355 on shift, 153,161 off in C's
        worlds); C's pool almost stopped (1,291 and 5,609) and has more accidents instead (135 -> 1,145 on shift, 447
        -> 2,808 off): its bowels now empty where they overflow, on and off shift. Not told apart by place.
      - **Predictions** (private log, "item LW"): P1 MISS (band +0.044, not +0.15), P2 HIT, P3 HIT, P4a HIT, P4b MISS
        (B recovers 0.19 of the 0.45 gap), P6 MISS (D no slower than C); slow thinking written there, checks S1 and S2
        HIT.
      - **Next (LW6):** arm C rerun with the far pain 4x (0.02), one loop, predicted first; if the band still doesn't
        fill, hunger drowning the pain becomes a card (Z's schedule is 5zorro's).
    - **LW6, arm C with the far pain at 0.02 (relay leg-20261206-190433; written before the run).** Arm C's
      command with `post_far_pain=0.02` (distance 8 kept), one loop at `--jobs 14`, out `snapshots/lw-c6-2d`, kept
      pool `snapshots/lw-c6-best-2d`. Why 0.02: at 0.005 being far off shift cost less than being in the area
      (post pain 0.01), so "walk to the post" could overshoot into the area for free relative to staying away; at
      0.02 far costs twice the area and the band is the only painless place off shift. A worker far for all 200
      ticks off shift now loses 4.0 health a day; one that walks straight to its next place (~16 steps, 8 of them
      outside the 8-step reach) loses ~0.16. Measured as LW5 (`runs/relay-LW/measure.py`, 1,800 ticks so rows
      compare with LW5's table; collapse causes from the measure worlds, as check S1): the start pool and the kept
      pool in round 5's world of this loop. Predictions in the private log, "item LW", P7-P9.
      - **Result (loop 19:06-21:15, ~2 h 10 min; files `runs/relay-LW/m-{start,C6}-in-C6.json`):**
        | pool in LW6's world | band | in the area | farther | one-way moves | attendance | fed |
        |---|---|---|---|---|---|---|
        | start | 0.160 | 0.043 | 0.796 | 0.904 | 0.054 | 0.003 |
        | LW6 kept | 0.271 | 0.175 | 0.553 | 0.447 | 0.323 | 0.187 |
        At 4x the pain the far time fell by 0.24 and one-way walking halved (0.90 -> 0.45: the "always walk down"
        habit 5zorro saw is mostly gone), but the freed time went to the area as much as to the band (+0.13, +0.11).
        Over half the time off shift is still spent beyond 8 steps, evenly over the off-shift hours and in every
        entry of the pool (0.53-0.58), so it isn't the walk to the new place.
      - **Why (a proxy search, after the third miss on "do they loiter"; private log):** the kept pool walks in like a
        moth to a lamp, a go-toward rule with no learned stop at the area's edge: 65% of its moves in the band head
        toward the post (start pool 43%), and its band time leans on the cells just outside the area (34% in the
        first ring, 2.4x an even spread) without the chatter an on-off rule at the edge would make. In the band it
        mostly stands still eating its wage pack (72% of its band actions are `eat_need`, which in a zero-food world
        eats from the pack). Far pain is 8% of all collapses in LW6's worlds, but that count includes NPCs born in
        the world, who hold no post and can't take it; the post holders' own causes weren't kept.
      - **Next:** a decision for 5zorro (the relay's Shelf, card LW-a).
- **Later:** a rest net and fatigue (an ultradian need that builds and
  resets), a social net (kin sense; openitems 2026-11-18), per-NPC phases,
  the manager net choosing among nets instead of a fixed schedule.

## Item Z: zero food, mutation down, hunger up (5zorro, 2026-11-29)
5zorro's answer to the relay's question after rung C (private Shelf, card C1): for occupations to
have selection pressure, the workers should have no food from foraging. The discriminating test:
(1) zero food, (2) occupations and mating, (3) a lot of mutation at the beginning and less over
time, (4) hunger laddered up from a level where basically everyone survives to one where only
those who do their occupations survive (the pattern used to train the foragers, `scripts/anneal.py`
`--mode ramp`). Parts 1-2 ran once as the zero-food race loop above, with fixed mutation and hunger.
Design (the AI-LLM's choices, change freely):
- The zero-food race loop's settings and start pool (`o2-rungB-start-{2d,4d}`, "Zero-food race
  loop" above), so that loop (`runs/o2-loopZ-{2d,4d}.json`, same nursery and scenario seeds) is the
  fixed-schedule comparison.
- Per-round schedules in `o2_race_loop.py`: `--hunger` scales the world's `nutrient_decay` and
  `metabolism_rate` together (the anneal's one hunger dial); `--mutations` sets
  `mutations_per_birth` (lineage-adaptive scaling stays on). Nurseries and races use the round's
  values; the last value holds.
- The ladder's ends from a calibration (`scripts/z_calibrate.py`): race the start pool and the
  zero-food loop's best at several hunger scales; thresholds in its docstring.
Transition points (relay): **Z1** schedules built and tested, committed; **Z2** calibration run,
ends chosen, recorded here; **Z3** the scheduled loop run, compared with the zero-food loop, and
recorded here.
- **Z1 built (2026-11-29, e4a4f3f).**
- **Z2, calibration (2026-11-29; `z_calibrate.py --report-only --csv runs/relay-Z/calib-{2d,4d}.json`,
  2D also `calib-2d-fine.json`).** 40 brains (start pool + the zero-food loop's best), collapses per
  1,000 founder ticks of the least- / most-attending quarter (attendance 2D ~0.12 / ~0.74, 4D ~0.07 /
  ~0.6):

  | hunger x | 0.1 | 0.2 | 0.3 | 0.35 | 0.4 | 0.45 | 0.7 | 1.0 | 1.5 |
  |---|---|---|---|---|---|---|---|---|---|
  | 2D | 0.00 / 0.10 | 0.03 / 0.22 | 2.55 / 0.92 | 5.26 / 1.44 | 7.26 / 1.61 | 9.90 / 2.41 | 17.3 / 5.11 | 20.4 / 11.0 | 23.6 / 22.3 |
  | 4D | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | | | 0.00 / 0.01 | 2.42 / 0.06 | 11.1 / 0.42 | 18.3 / 2.19 |

  Ends (thresholds in `z_calibrate.py`): **2D x0.2 to x0.35, 4D x0.45 to x1.0.** At x1.0, where the
  zero-food loop ran, 2D's best quarter collapses 11 per 1,000: in 2D that loop was past the point
  where attending saves a worker, which may be why it selected weakly there (0.22 -> 0.37).
- **Z3, the run (design):** the zero-food loop's settings and start pool, 6 rounds,
  `--mutations 120 91 69 52 40 30` (4x the default down to it, geometric), `--hunger` geometric
  from the easy to the hard end (2D 0.2 0.224 0.25 0.28 0.313 0.35; 4D 0.45 0.528 0.619 0.726 0.852
  1.0). Queue `runs/relay-Z/queue.json`. Then the brains arm's kept pool, `o2-loopZ-best` and the
  start pool race at the hard end (`z_calibrate.py`).
  - **Prediction (the AI-LLM, before results; private predictions log, "item Z3"):** round-5 brains
    arm attendance 2D >= 0.47, 4D >= 0.665 (the zero-food loop's round 3 + 0.1); at the hard end Z's
    pool attends >= 0.05 more than `o2-loopZ-best` in 2D, within 0.05 in 4D, collapses no higher;
    attendance and collapses correlate (Spearman <= -0.5) in the last round's race.
  - **Results (2026-11-29; 2D 126 min, 4D 163 min; `o2_race_loop.py --report-only --csv
    runs/relay-Z/z3-{2d,4d}.json`, `o2_by_nursery.py`).** Attendance, mean over nurseries; the
    zero-food loop (fixed x1.0 hunger, 30 mutations) in brackets:

    | round | hunger 2D / 4D | mutations | 2D brains | 2D control | 4D brains | 4D control | 4D halls |
    |---|---|---|---|---|---|---|---|
    | 0 | 0.2 / 0.45 | 120 | 0.220 (0.221) | | 0.079 (0.102) | | |
    | 1 | 0.224 / 0.528 | 91 | 0.391 (0.279) | 0.380 | 0.108 (0.257) | 0.085 | 0.084 |
    | 2 | 0.25 / 0.619 | 69 | 0.498 (0.290) | 0.425 | 0.194 (0.414) | 0.107 | 0.134 |
    | 3 | 0.28 / 0.726 | 52 | 0.591 (0.370) | 0.477 | 0.256 (0.565) | 0.173 | 0.204 |
    | 4 | 0.313 / 0.852 | 40 | 0.678 | 0.528 | 0.273 | 0.182 | 0.349 |
    | 5 | 0.35 / 1.0 | 30 | 0.734 | 0.568 | 0.325 | 0.231 | 0.519 |

    - **2D: the ladder works.** Attendance rises every round, ahead of control in 6 of 6 nurseries
      from round 3. Raced at the hard end (x0.35, `z_calibrate.py`, `runs/relay-Z/hard-2d.json`), the
      kept pool attends 0.821 with 0.07 collapses per 1,000 ticks and fed 0.805, against the
      zero-food loop's best 0.668 / 1.69 / 0.660 and the start pool 0.150 / 4.68 / 0.071. At x1.0
      it still leads (0.590 / 10.0 vs 0.521 / 11.7).
    - **4D: the ladder loses to fixed hunger.** 0.08 -> 0.33 in 6 rounds, against the zero-food
      loop's 0.10 -> 0.57 in 3. At x1.0 the kept pool attends 0.356 (collapses 0.40, fed 0.395)
      against that loop's best 0.637 (0.44, 0.740). At the easy end (x0.45-0.53) 4D race
      collapses are ~0 for every brain, while mutation is at its highest. The halls arm (whole halls
      kept) does better than the brains arm from round 4 (0.519 at round 5).
    - Attending pays in fed throughout (Spearman with fed +0.6 to +0.99); with collapses only
      weakly in the brains arm (round 5: 2D -0.37, 4D -0.12; control -0.76, -0.74).
    - **Prediction check:** 2D held; 4D missed on round-5 attendance and the hard-end race; the
      collapse correlation missed for the brains arm in both dims. The relay consulted the
      neuroevolution expert before a last 4D attempt (private predictions log, "item Z3").
    - **Why 4D lost, one cause ruled out:** the expert's mechanism (120 mutations spread the kept
      pool past 4D's crossover break, research-tuning "A crossover child breaks") doesn't hold.
      Mean pairwise distance of the brains arm's kept pools (`scripts/pool_distance.py`), rounds
      0-5: Z3 4D 0.50, 0.65, 0.62, 0.50, 0.21, 0.29; fixed-hunger loop 4D 0.54, 0.62, 0.47, 0.37;
      Z3 2D 0.99, 0.94, 0.79, 0.63, 0.63, 0.30 (2D thrived at the widest spread). Left: no collapse
      pressure in 4D's easy rounds. Either last attempt changes part of 5zorro's design for 4D,
      so the choice is 5zorro's (relay Shelf, private). 5zorro chose a cheap check first (Z4).
- **Z4, mutation-load check (measured 2026-11-29; `scripts/z4_mutation_load.py --report-only`, rows
  `runs/relay-Z/z4-mutation-load.json`).** Z3's 4D round-1 kept pool (20 brains, attendance 0.154); 60
  children of random parent pairs, each made three ways from the same draws (crossover only, +30,
  +120 mutations at the base rate; a 4D forager has 2,469 weights), raced with the parents at round
  1's hunger (x0.528) and at x1.0. Child minus parents' mean attendance at x0.528: crossover only
  -0.003, 30 -0.002, 120 -0.008; 120 minus 30, paired by child, -0.007 (SE 0.004); at x1.0 -0.005
  (SE 0.004). The bar for "120 hurts clearly more" was -0.02 beyond 2 SE (the AI-LLM's, set before the
  run), so it doesn't: a child keeps nearly all its parents' attending at either rate.
  - **What it points to instead (measured, a lookup in the loops' brain records):** in Z3's 4D easy
    rounds the nurseries had nothing to rank lives by. The hall of fame ranks by mean excess
    collapses (merit); its spread over raced brains, rounds 0-2: Z3 4D 0.007, 0.032, 0.022
    (Spearman with attendance about -0.09), fixed-hunger 4D 0.18, 0.22, 0.11, Z3 2D 0.21-0.38. Race
    collapses: Z3 4D 0.00-0.29 vs fixed 4D 1.3-8.0. So by Z-a's rule the last 4D attempt (Z5) keeps
    the mutation schedule and starts hunger at x0.7, where non-attenders collapse (option b).
- **Z5, 4D's last attempt (started 2026-11-29 11:35, running):** Z3's 4D command with `--hunger 0.7
  0.752 0.807 0.867 0.931 1` (geometric), `--out snapshots/z5-4d --csv runs/relay-Z/z5-4d.json`
  (rerunning the same command resumes after the last saved round), then `--export brains
  snapshots/z5-best-4d` and the hard-end race (`z_calibrate.py --dims 4 --pools snapshots/z5-best-4d
  snapshots/o2-loopZ-best-4d snapshots/o2-rungB-start-4d --scales 1.0 --csv
  runs/relay-Z/hard-z5-4d.json`). Prediction (private log, "item Z5"): Z5's pool attends at least 0.587
  at x1.0 (`o2-loopZ-best-4d` 0.637 minus 0.05).
  - **Results (2026-11-29, 171 min; `o2_race_loop.py --report-only --csv runs/relay-Z/z5-4d.json`,
    `o2_by_nursery.py`).** Brains arm attendance by nursery, rounds 0-5: 0.124 (shared), 0.299, 0.423,
    0.591, 0.711, 0.768 (control 0.188 -> 0.280), ahead of control in 6 of 6 nurseries every round. Z3's
    4D reached 0.325, the fixed-hunger loop 0.565 by round 3.
  - **Hard-end race at x1.0 (`runs/relay-Z/hard-z5-4d.json`), per pool of 20:** Z5 (`snapshots/z5-best-4d`)
    attends 0.819 (SE 0.014), collapses 0.18 per 1,000, fed 0.882; the fixed-hunger loop's best 0.637 /
    0.44 / 0.740; the start pool 0.076 / 10.4 / 0.002 (the reference pools exactly as in Z3's race). The
    prediction held: **with the ladder started where non-attenders collapse, 4D's zero-food ladder beats
    fixed hunger**, as 2D's did.
  - **Why it worked (measured):** in rounds 0-2 the nurseries' hall-of-fame merit spread 0.18, 0.08, 0.37
    (Spearman with attendance -0.19 to -0.36), against Z3's 0.007-0.03; race collapses 1.0-1.4 per 1,000
    against Z3's 0-0.3. A nursery ranks lives by excess collapses, so an easy end where nobody collapses
    leaves it nothing to select on. For 5zorro's pattern (part 4, "from a level where basically everyone
    survives"): in 4D the easy end needs a few collapses among the non-attenders (x0.7: 2.4 per 1,000 in
    Z2's calibration), not none.

## Rules this touches
Both engines (rule 7), fingerprints unchanged with `n_posts = 0`, mass
conservation for wages (rule 1), N-dimensional posts and walks (rule 2), no
outside I/O (rule 8: the LLM pawn stays a controller outside `sim/`), and no
fitness rewards for emergent behavior (rule 6: wages and frazzled are world
rules for the job).

## Compost holes (5zorro, 2026-11-26; merged into main 2026-11-28, off by default)
5zorro: "can there be an action to 'dig compost hole' that protects stink the same
way an outhouse does, but can only be done outside of city limits?" Design answers:
city limits are a radius around any post; "a tiny hole can be dug in a single tick
that takes up only one poop"; it "fills up and only lasts n ticks, whatever comes
first"; "one additional output, and no additional inputs" (the "occupation area"
senses 5zorro first proposed are deferred).
- **Built (both engines, `sim/compost.py`):** `compost_holes` adds a `dig` output
  (last, after `eat_pack`; old brains gain a row, `nursery.add_new_outputs`).
  `dig` opens a hole on the NPC's cell for `compost_hole_ticks` (default 300,
  counted from the next tick),
  refused within `compost_city_radius` (default 4) of any post or where a hole is
  open. The next `poop` action there goes straight into that cell's soil (no poop
  pool, so no stink) and closes the hole. Accidents and the dead drop poop as
  before. `dig` resolves in its own phase after every poop of the tick. Counters
  `holes_dug`, `holes_refused`, `holes_expired`, `hole_poops`. Open holes are
  saved in snapshots.
- **Choices to confirm (the AI-LLM's):** buried poop skips the poop-to-soil delay
  (it is soil at once, so it fertilizes there sooner than an outhouse's would);
  only the `poop` action uses a hole, not an accident; the defaults 300 / 4.
- **Tests:** `tests/test_compost.py`; two engine-parity worlds (2D with posts and
  `eat_pack`, 4D without posts).
- **Fresh review (2026-11-26) fixes:** a hole was open one tick short; burying
  is an exact transfer (the bowel keeps any rounding residue); mid-run
  `set_rule` checks the compost settings; the city check is one array test;
  the parity test compares open holes; old snapshots with the dole resume
  `dole_satiation` 1.0 (the rule they were saved under).
- **Known limit (logged):** `nursery.add_new_outputs` maps missing rows by
  count, so a brain trained with `dig` but without `eat_pack`, put in a world
  with both, would be mis-mapped silently (no such brains exist yet; a
  name-based map needs the brain's action list in the pool).
- **Potty training (5zorro, 2026-11-27: "have the occupation and off work (has food
  in the pack, but no outhouse nearby) on whether they can be potty trained into
  digging a hole"):** `o2_race_loop.py` with rung B's settings plus
  `compost_holes=true` (these worlds have no outhouses; digging is refused within 4
  of a post, so only off work, away from it), from rung B again's round-3 brains
  (`snapshots/o2-loopBZ-best-{2d,4d}`), 4 rounds, score fed + collapses. "buried" =
  poop actions into a hole / all poop actions, measured, never scored (rule 6).
  - Prediction (the AI-LLM, before results): buried under 0.02 everywhere and no
    arm ahead by round 3, because the dig output starts silent and a hole's payoff
    (less stink) goes to everyone nearby, not the digger.
  - **Result (measured, `runs/queue-potty/summary.txt`; the per-brain max from the
    rows in `runs/queue-potty/potty-{2d,4d}.json`): they don't learn it.** Buried share
    0.0001-0.0005 per arm (one brain at most 0.0036) in every arm and round, 2D and 4D: the
    dig output fires by chance and a poop sometimes lands in the hole. No arm pulls
    ahead (round 3, 2D brains 0.0002 vs control 0.0004; 4D 0.0005 vs 0.0002).
  - A rerun after the warm-start fix (d9e26bd) was bit-identical: the race loop
    races nursery-trained brains, which `o2_race.fit` never changes.
  - Untested ways it might take hold: a payoff the digger keeps (its own stink
    exposure), a sense for holes (the deferred occupation-area senses), many more
    rounds.
- **Holes and the stink ceiling (measured 2026-11-28):** a hand-built digger burying ~97%
  of poops lifts K by at most ~1 bin (plan-m3, "Would compost holes raise K if used?").
- **Potty pain (5zorro's design, 2026-11-28; built 2026-11-28, both engines, off by default,
  fingerprints unchanged):** `potty_pain` (damage per tick, cause "potty") for
  `potty_pain_ticks` ticks after a poop lands in the poop pool outside an outhouse: a
  `poop` action with no open hole, or a bowel accident; a new poop restarts the count. A
  consequence like `post_pain`, not a fitness reward: today a loafer faces no more
  selection pressure than a potty-trained brain. Accidents count because they are poops
  outside a hole too (otherwise never pooping and having accidents escapes it); that
  reading is 5zorro's to confirm. Tests: `tests/test_potty.py`, two `test_engines` cases.
  - **Ladder (measured 2026-11-28, `scripts/potty_ladder.py`, `runs/relay-D/ladder.log`; the
    potty run's world, 6 best brains of `o2-loopBZ-best-{2d,4d}` x 4 scenarios x 1,200
    ticks; loafer = the brains as they are, digger = `probe_digger.py` over them).** The
    digger buries only 55-58% of poops in 2D and 29-44% in 4D: accidents, and poops within
    4 of a post (no digging in the city, and these worlds have no outhouses), stay in the
    pool. Collapses (every cause; races don't split them, so burying's lower stink is in
    here too) per 1,000 founder NPC-ticks, loafer vs digger; in brackets the edge divided
    by its SE (by hand from the report's edge and SE columns); selected cells of the
    2 x 13 grid (the full grid: `potty_ladder.py --report-only --csv runs/relay-D/ladder.json`):
    2D 0 cell 1.17 vs 1.26; 0.01 x 3: 1.55 vs 1.33 (2.8 SE); 0.02 x 3: 3.82 vs 1.50
    (8.6 SE); 0.02 x 10: 12.4 vs 5.9; 0.04 x 3: 10.9 vs 2.3; 0.04 x 30: 54 vs 44.
    4D 0 cell 0.01 vs 0.00; 0.01 x 10: 0.14 vs 0.07 (2.7 SE); 0.02 x 3: 0.12 vs 0.07
    (2.0 SE); 0.02 x 10: 0.73 vs 0.27 (2.6 SE); 0.04 x 10: 2.96 vs 1.25 (4.3 SE).
    Fed barely moves (2D digger -0.01 to -0.03 at low damage: a dig tick costs a little).
    Reading: burying pays wherever the pain bites, most clearly at short durations (3-10
    ticks), where a buried poop escapes it entirely; at 30 ticks both arms are in pain
    most of the time (the unburied share keeps the digger hurting too). 4D's edges are
    small in absolute terms because 4D's brains collapse little at all.
  - **Potty rounds (measured 2026-11-28, D3; `runs/relay-D/d3/queue.json`, report:
    `o2_race_loop.py --report-only --csv runs/relay-D/d3/potty-pain-{2d,4d}.json`).** The
    no-pain potty run above, same seeds and settings, plus potty pain at 2D 0.02 x 3 and 4D
    0.04 x 10 (4D's loafer collapse rate there, 2.96, is closest to 2D's 3.82; the setting
    was the AI-LLM's pick, D-a on the relay shelf). Pools `snapshots/potty-pain-{2d,4d}`.
    Race rows now count collapses by cause (potty% / stink% columns).
    - **2D: race selection raises burying, slowly.** Buried (hole poops / poop actions),
      brains arm, rounds 0-3: 0.0002, 0.0004, 0.0008, 0.0021, against 0.0001-0.0002 without
      pain (round 3: 10x; permutation p = 1e-4 every round). The control arm (same pain and
      nurseries, no race) stays at the no-pain level, so it's selection, not the pain alone.
      In round 3, 16 of 120 raced brains bury more than 0.5% (max 1.6%), mostly two
      nurseries. Those brains collapse no less than the rest (2.24 vs 2.23) but are better
      fed (0.42 vs 0.37), so the race may be keeping them for being fed, with burying along
      for the ride (untested; a dig knock-out race would tell).
    - **4D: no burying signal** (0.0003 every round, no arm above the no-pain run). Potty
      pain causes 96-99% of race collapses in every arm and round; collapses fall in every
      arm, control too (0.67 -> 0.23-0.34 per 1,000), so the relief there comes from the
      nurseries, not the race, and not through burying.
    - Costs: 2D fed falls in every arm (0.45 -> 0.33-0.38), collapses rise a little by round
      3 (2.1 -> 2.2-2.6); 2D potty share of collapses 25.7% -> 7.2% (brains), 14.1% (control).
      Attendance still goes with fed (Spearman +0.75 to +0.92).
    - Reading: with pain, selection beats luck for burying in 2D (brains arm vs control),
      but at 0.2% of poop actions it's far from potty training, and accidents (which can't
      be buried) stay. 5zorro chose a dig knock-out race next (relay shelf D-b).
  - **Dig knock-out race (measured 2026-11-29, relay item D4; `scripts/d4_dig_knockout.py`, report:
    `--report-only`, rows `runs/relay-D/d4/knockout-2d.json`).** D3's 16 round-3 2D brains-arm brains
    that bury (buried > 0.005) raced on round 3's own 8 scenarios, intact and with the dig output
    forced off (its row's weights zeroed, bias -1e9: no holes dug, 0 vs 1,607 intact). The intact race
    reproduces D3's saved brain means exactly. Off minus intact, mean over the 16 brains (SE): fed
    -0.0003 (0.0022), founders' collapses +0.005 (0.028) per 1,000 ticks, the world's potty collapses
    -0.14 (0.32) per race, attendance -0.001 (0.003); hole poops 2.4 -> 0 per race, against ~509
    accidents and ~369 poop actions. Reading (the item's rule, 2 SE): burying is not selected for its
    own payoff: at 2.4 buried poops in ~880 it spares too little pain to show, and switching it off
    costs nothing in fed either. So D3's rise rode on something else (a linked trait or drift; this
    test doesn't split those). Potty rounds in the zero-food setup (relay item D5) were to run only if
    burying were selected for itself, so they are skipped.
  - **The potty gym (5zorro's design, 2026-12-09, in chat with card WL-a; not built).** Potty pain
    and race rounds didn't train burying (D3, D4 above), and the ~97% burial figure above came from
    `scripts/probe_digger.py`, a hand-built digger script, not a trained brain. The gym selects on
    the skill directly, in two stages:
    1. **Dig before pooping:** take brains from a hall of fame (for example Z3's 2D hall,
       `snapshots/z3-best-2d`, the brains in the rooms and border worlds), each starting ready to
       poop (bowel nearly full), and race them in pairs: who digs a hole before it poops. Keep the
       best.
    2. **Dig, then poop in it:** the kept brains with a little mutation, raced again: who both digs
       first and poops in the hole. Repeat until burying is near the hand-built digger's level, then
       return the brains to the race loop.
    - **Rule 6, a change of approach (5zorro's call):** item D made poop a consequence (potty pain),
      not a reward; this gym selects on burying itself, as a skill gym (like the hunter gym,
      `docs/plan-hunting.md` HU4).
    - **What the code means for it (read 2026-12-09):** `compost_holes` adds the `dig` output and
      no senses (`sim/config.py`), so a brain can't feel that it stands on a hole: "dig, then poop"
      has to be carried by the bowel sense and memory alone. **5zorro decided (2026-12-09): add a
      "hole here" sense** (rule 6 allows senses), so stage 2 can be learned in one step; a world
      rule in both engines like any sense, older pools widened at zero weight. Digs are refused
      within a post's area and where a hole is already open, so the gym has no posts. Accidents
      (bowel overflows) can't be buried and were more than half of all poops in D4 (~509 accidents
      against ~369 poop actions a race): the gym's ticks must end before a full bowel overflows, or
      count accidents as failures.
    - **Measure:** buried share of poops (hole poops / all poops, accidents included) per brain,
      against the start hall (floor) and the hand-built digger (best case); prediction before each
      stage.
    - **Why now:** card WL-a measured that half of NPC time in the border world is spent at the
      wall, with stink there twice the no-walls level and 88% of deaths from stink. If WL-a's first
      probe shows the stink is the wall-sitters' own poop, this gym is the fix it points to.
