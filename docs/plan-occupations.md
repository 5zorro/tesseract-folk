# Plan: occupations and a second net switched by the shift (O)

Status: **in progress**; where each step stands is the Status table at the end (its one home).
What is built is in `docs/ARCHITECTURE.md` §3-4 and what was measured in
`docs/RELATIONSHIPS.md` "Work, wages and occupations". The finished slices (O1-O3, O5a-O5s
steps 1-3, the loiter world LW1-LW6, item Z, item D, compost holes), with their runs and
predictions, were removed on 2026-12-09: `git show 75554f6:docs/plan-occupations.md`
(`docs/RELATIONSHIPS.md`, "Archived plans").

## Why
5zorro (2026-11-18): "humans have several different nets that are either on or off depending
on the time of day. the foraging brain is not the same as the 'social complexities' brain.
Different ultradian rhythms would prioritize different nets. not all nets need memory."

The game layer 5zorro has described since 2026-11-03 needs this:
- **Posts must be filled** (a shopkeeper at the shop, a priest at the shrine).
- **Volunteer first, script as the fallback:** a worker who would be late is walked there by
  the script and arrives frazzled.
- **The AI-model pawn's main lever is assigning occupations** (no frazzled debuff), and a
  manager decides which net is in charge. Switches of the net in charge are where barks and
  reaction animations go.
- **Senses, not memory:** a direction to the post and a "ticks until late" sense.

## Open work

### O4. Switch events and controller assignment (not started)
The event stream for barks; the AI-model pawn's "assign occupation" seam (no frazzled); the
player-delays-a-worker case from 5zorro's examples. Known before starting:
- No checked way to assign a post from outside: a controller setting a post directly skips
  the work checks.
- A player's command should override scripts and nets, but the posts' scripted walk
  overrides even `sim.overrides` today, so a commanded worker would be walked to its post
  anyway; `docs/host-interface.md` has no player-command layer (checked 2026-12-08; 5zorro's
  question on card O5s-a).

### O5s step 4. Training on the three-task world (waiting on 5zorro, card O5s-a)
Training rounds on the world with countdown, filler and count-up tasks, judged against the
hand-built script's best case (`scripts/o5s_test.py`). 5zorro's idea, recorded with the card:
one hall per task kind ("always ready", "just in time", count-up), like the foragers'
nutrients; a count-up hall needs its own wage setting (countdown and count-up share
`sandbox_wage` today; a `sim/` change in both engines).

### Owners loiter, everyone else is pushed out (waiting on 5zorro, card LW-a)
5zorro (2026-12-08): owners and managers may loiter inside their own occupation's area;
everyone else feels pain there, so the loiter band has pressure to sit outside the area.
Today every worker has the same role; `post_pain` already is the "everyone else" half.

### The manager net (waiting on 5zorro, card O3c-m)
Frozen subnets from their own halls, with a manager choosing among them. A subnet needs its
own memory (measured in O3c); 5zorro wants a consensus first: race the memory options only in
a world where some senses require memory.

### The potty gym (decided 2026-12-09, not built or queued)

5zorro's design (2026-12-09, in chat with card WL-a). Potty pain and race rounds didn't train
burying (items D3, D4: `docs/RELATIONSHIPS.md` "Work, wages and occupations"), and the ~97%
burial figure (item I) came from `scripts/probe_digger.py`, a hand-built digger script, not a
trained brain. The gym selects on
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

### Smaller open questions (carried from the O2 notes, 2026-11-26)
- 2D's body reserve in rung C; long term (5zorro): a week of body reserve in play worlds, and
  carry room as slots (food types, ranged, melee, maybe a potion) with a gear reserve once
  gear exists.
- A head-to-head breeding race with the similarity factor; the heal threshold 0.4 is
  hard-coded; the outhouse trigger.

## Measures
- Punctuality: share of shifts started on time; fallback walks per shift; ticks frazzled per
  life; leaving the post mid-shift.
- Foraging as in M2 (diet, food types per life, lowest nutrient, collapses by cause, births),
  to see what work costs the forager.
- Switch cost: the action mix in the first Q + 10 ticks after each switch against later.
- Compared by nursery, not by scoring seed, against a no-occupation control trained the same
  way; luck removed by races on shared scenarios.

## Rules this touches
Both engines (rule 7), fingerprints unchanged with `n_posts = 0`, mass conservation for wages
(rule 1), N-dimensional posts and walks (rule 2), no outside I/O (rule 8: the AI-model pawn
stays a controller outside `sim/`), and no fitness rewards for emergent behaviour (rule 6:
wages, pains and frazzled are world rules for the job; the potty gym is 5zorro's deliberate
skill-gym exception, above).

## Status

| Step | State |
|---|---|
| O0 decisions | done 2026-11-18 ("Use the defaults") |
| O1 posts, shifts, the fallback walk | done 2026-11-18 |
| O2 work feeds them, then the support comes off | superseded by item Z: O2's attendance criterion failed in 2D's rung C (relay item C, 2026-11-28); 5zorro's discriminating test, item Z, passed in 2D and, with the ladder started higher, 4D (Z5, 2026-11-29) |
| O3 two nets (O3a, O3b, O3c) | waiting on 5zorro (card O3c-m, the manager net's memory); O3a-O3c done 2026-11-29 |
| O4 switch events and controller assignment | not started |
| O5a-O5b sandbox area, stations, the wage gap | done 2026-11-29 |
| O5s steps 1-3 per-NPC tasks, three task kinds, the test before training | done 2026-12-06 |
| O5s step 4 training rounds | waiting on 5zorro (card O5s-a) |
| O5L the loiter world (LW1-LW6) | waiting on 5zorro (card LW-a); LW1-LW6 done 2026-12-06 |
| Item D potty pain and potty rounds (D1-D4) | done 2026-11-29 (D5 skipped: burying not selected for itself) |
| The potty gym and its "hole here" sense | not started (decided 2026-12-09; relay item PG, which 5zorro queues) |
| Compost holes | done 2026-11-28 |
