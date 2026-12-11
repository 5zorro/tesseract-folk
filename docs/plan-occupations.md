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

### O5s step 4. Training on the three-task world (queued: relay item TL)
Training rounds on the world with countdown, filler and count-up tasks, judged against the
hand-built script's best case (`scripts/o5s_test.py`). 5zorro's idea, recorded with the card:
one hall per task kind ("always ready", "just in time", count-up), like the foragers'
nutrients; a count-up hall needs its own wage setting (countdown and count-up share
`sandbox_wage` today; a `sim/` change in both engines).

**Decided (5zorro, 2026-12-09, card O5s-a and "yes, queue it").** 5zorro watched case 13 in the viewer:
its brains (`g2a-effort05-best-2d`, bred before the loiter world) walk down, get walked to the post,
then stay in the sandbox corner after a countdown ends. So step 4 runs with item LW's loiter rules on
(`post_moves`, `post_far_pain`, `post_far_distance`) and starts from LW's hall
(`snapshots/lw-c6-best-2d`), after item BS. Measures: LW's (off-shift moves, where off-shift time is
spent) and O5s's task scores; the urgency measure as card O5s-a planned. 4D (rule R6): no LW 4D hall
exists, so the 4D arm starts from Z5's 4D hall (`snapshots/z5-best-4d`) and meets the loiter rules
untrained. If a task kind stays unlearned, one gym per task kind follows (5zorro's idea above). Not
built: 5zorro's "radius around the sandbox that is still 'on shift'".
- **The TL world:** `scripts/o5s_test.py`'s WORLD_SET plus LW6's loiter rules, `--extra-set
  "sandbox_task_ticks=4,walk_to_shift=false,sandbox_margin=1,post_moves=true,post_far_pain=0.02,post_far_distance=8"`
  (every command: `runs/relay-TL/commands.txt`, local only: `runs/` is gitignored). Its 4-tick countdowns clash with the count-up, so the hand-built
  script's best case there is 0.60 of countdowns and 0.74 of count-ups (0.94 with 20-tick countdowns): judge trained
  brains as a share of the script's, not against step 3's 0.95.
- **Transition points (marked by leg-20261210-090343):** TL1 the floors (start pools in the TL world, 2D and 4D), the
  Price check and the 4D hunger calibration recorded; TL2 the 2D loop done and measured (task scores, LW's off-shift
  measures); TL3 the 4D task gym, then the 4D loop from its group, done and measured; TL4 the 3D check, the
  results in RELATIONSHIPS and a view-2d.bat case.
- **TL1 (2026-12-10):** in the TL world LW's 2D hall does 0.017 of countdowns (the script 0.60) and starves (11.8
  collapses per 1,000 at x0.3), but tasks done link to the race score across its 20 distinct brains (vs fed +0.67,
  vs collapses -0.51), so the 2D loop runs as planned. Z5's 4D hall does no task at all (the script 0.57) and no
  hunger from x0.3 to x1.0 is easy for it (collapses 8-23 per 1,000; far pain at x0.3, starving above): no link to
  read, so 4D gets a countdown gym first (rule R2's default). The AI-LLM's design, vetoable: `scripts/pg_gym.py`'s
  shape (only the sandbox output's row and bias and the task senses' columns mutate; the senses read zero off shift, but the bias raises pressing on every tick, so foraging is not untouched: the review of 2026-12-10),
  scored on countdowns done per shift tick with refused presses priced as the world prices them (effort's hunger),
  the easiest version first (20-tick countdowns, no count-up, no post moves), then 4 ticks and the loiter rules on.
  Numbers and predictions: `predictions.md` "item TL" (private).
- **TL2 (2026-12-10):** 6 race-loop rounds (`scripts/o2_race_loop.py --dims 2 --food 0 --wage 1.0 --posts 2
  --meal-breaks 5 --rounds 6 --score fed+collapses --start snapshots/lw-c6-best-2d --hunger 0.3 0.345 0.397 0.456
  0.524 0.6 --mutations 120 91 69 52 40 30`, `--set` the TL world's rules; exported pool `snapshots/tl-best-2d`).
  Task scores (`o5s_test.py`, the TL world at x0.3): countdowns done 0.017 -> 0.069 (11% of the script's 0.60; the
  loop's control arm ~0.005 in its races), count-up on target 0.003, filler 5 pays a world (the script 335), founders'
  collapses 11.8 per 1,000 before and after. Off-shift time (LW's measure, `runs/relay-LW/measure.py`, the loop's
  round-5 world at x0.6): far away 0.55 -> 0.47, the band 0.27 -> 0.34, the area 0.18 both.
  So R2's default follows in 2D too: one gym per task kind (the 4D countdown gym above, then the count-up and the
  filler), sized at 16 hidden units (item BS: 32 were no better in 2D).
- **TL3 transition points:** TL3a the task gym built (all three kinds, a stage per kind, the AI-LLM's design above),
  tests passing, information card posted; TL3b the gym run in 2D and 4D with a race check; TL3c race-loop rounds from
  the gym groups, measured. The 4D loop runs flat at hunger x1.0 with wage 4 (the AI-LLM's choice, vetoable: no
  tested scale is easy for Z5's hall in this world, and x1.0 is its own training end and the least deadly tested).
- **TL3a built (2026-12-10, leg-20261210-130341):** `scripts/task_gym.py`, the AI-LLM's design, vetoable (card TL-i);
  its docstring is the one home of the stages, the score and the gym-only settings. Built as one group carried
  through four cumulative stages, not one hall per task kind (5zorro's idea): card TL-i asks. Starts: 2D
  `snapshots/tl-best-2d` (TL2's pool), 4D `snapshots/z5-best-4d`. The TL world's rules: `scripts/tl_world.py`.
- **TL3b (2026-12-10, leg-20261210-130341):** the gym from each start pool (40 brains, keep 10, 4 + 4 scenarios x 600
  ticks, up to 8 generations a stage). Held-out medians of the kept group, countdowns done / opened: **2D**
  (`snapshots/tl-gym-2d`) stage 1 0.148 -> 0.211, then flat ~0.12 through stages 2-4 (count-up 0.003, filler ~0); **4D**
  (`snapshots/tl-gym-4d`) stage 1 stayed 0 (ended early: the stop rule never sees a new best while the median is 0, an
  open item), then from stage 2 on 0 -> 0.088, still rising (count-up 0.007). Race check in the TL world (`o5s_test.py`;
  2D x0.3, 4D x1.0 wage 4): countdowns 2D 0.124 (TL2's pool 0.069; 21% of the script's 0.60), 4D 0.057 (hall 0; 10% of
  0.57); count-ups on target 0.004 / 0.007; founders' collapses 2D 7.5 per 1,000 (11.8), 4D 9.7 (14.2); refused presses a
  world 4,157 / 9,191 (spam is cheap at the world's price). Why 2D stalled: in its TL stages a kept brain's training
  score didn't predict its held-out score (median Spearman 0.10, -0.31, 0.04; 4D 0.50, 0.33, 0.30), so selection picked
  luck on 4 scenarios (`runs/relay-TL/sb_check.py`, local, on the gym's JSON). A 16-scenario rerun of stage 2 checks
  that (its state: the Status table). Untested: whether the frozen
  move rows cap the countdown (card TL-i option c). Numbers and slow thinking: `predictions.md` "item TL step TL3".
- **TL3b checks (2026-12-10, leg-20261210-150340; `task_gym.py` fixed by the fresh review's findings, and `--parts
  moves`):** stage 2 alone at 16 scenarios climbs ~0.003 a generation in both dimensions (2D 0.116 -> 0.148 over 16
  generations, slowing to 0.0012 near 0.15; 4D 0.078 -> 0.098 in 8, where 4 scenarios had gone flat), with the
  train vs held-out Spearman ~0.5; with the move rows mutable too, 2D stayed flat (0.119). Race check in the TL world:
  `snapshots/tl-gym-2d-s2x16b` 0.163 of countdowns (collapses 6.9 per 1,000), `snapshots/tl-gym-4d-s2x16` 0.063
  (11.7). These two are TL3c's start pools. Gym runs from here use 16 scenarios. The count-up and the filler are
  still untrained (stages 3-4 not rerun at 16).

### Owners loiter, everyone else is pushed out (done: relay item LW, 2026-12-11; card LW-a decided 2026-12-09)
5zorro (2026-12-08): owners and managers may loiter inside their own occupation's area;
everyone else feels pain there, so the loiter band has pressure to sit outside the area.
Today every worker has the same role; `post_pain` already is the "everyone else" half.
- **Steps and transition points (marked by relay leg-20261211-110402):** LW7 the far-time probe (card LW-a's
  option d) recorded; LW8 the rule built in both engines, off by default, tests and fingerprints passing, committed
  (an R3 build: the AI-LLM's design, vetoable, written here first); LW9 race rounds from `snapshots/lw-c6-best-2d`
  with it on, LW's measures, 2D and 4D.
- **LW7, the far time (relay leg-20261211-110402).** LW6's world (round 5, hunger x0.6), founders off shift, 20
  entries x 4 seeds x 1,800 ticks (`runs/relay-LW/probe_far.py`, local; predictions LF-1 to LF-3 in the private log).
  The kept pool's far founders (0.55 of off-shift time) aren't lost or hungry: their lowest nutrient is the best of
  the three places (far 0.37, band 0.28, area 0.26); eat_need is the action taken on 59% of far ticks (it eats from
  the ground first, then the pack; which one fed them wasn't counted), and their move+1 lean is 41% of all their moves
  taken (the start pool's 89%). Their mean health is lower far (0.28) than in the band (0.33); damage by cause
  wasn't counted, so the far pain's share is model. Their way back doesn't need their least-used direction more than
  chance (0.48; counted on moves taken, not chosen as in item WL's drift measure, so not directly comparable).
  Reading (model): the carried pack makes being far cheap, and only the far pain pulls them back. 2D only so far
  (LW's world is 2D; the probe's far-direction count is 2D-only, so LW9's 4D check needs it extended).
- **LW8, the rule (the AI-LLM's design under carry-on rule R3, vetoable; relay leg-20261211-140407).** Today
  every adult in LW's world holds one of the 2 posts (`workers_per_post = 0`, no cap), and `post_pain` hurts a
  holder only inside its own post's area (within reach, or the occupation area with its ring) while that
  post's shift is off. The rule adds two switches, both off by default, both scaled by `post_pain` (cause
  "pain", one amount a tick however many areas an NPC stands in):
  - `post_owners` (a whole number, 0 = no owners): each post's owners are its `post_owners` living holders
    with the lowest ids (ids rise with birth, and `work.assign` hands posts out lowest id first, so these
    are its longest-serving workers; when one dies the next takes over). An owner may stay in its own post's
    area off shift without `post_pain`. Why the lowest ids: it needs no new state or draw, can't depend on
    `sim.npcs` order, and matches "owner or manager" as the senior worker. The set is taken once a tick,
    before any damage (both engines), over the NPCs metabolising that tick.
  - `post_pain_others` (on or off): `post_pain` also hurts anyone inside a post's area who isn't that post's
    holder, shift on or off: other posts' workers and children. A post's own holders keep today's rule (hurt
    off shift unless an owner, never on shift). The outhouse walk and the just-relieved are spared, as today.
  - Where two posts' areas overlap (cells are drawn at random and move), a worker standing in its own area is also
    inside the other post's and is hurt by `post_pain_others`, on shift or as an owner: not intended, not handled
    (found in review 2026-12-11; openitems; card LW-i). Measured rarely: founders spend 0.014 of their ticks in
    another post's area at all (LW9 step 0).
  - Not built (vetoable choices): no "I own my post" sense (brains can't tell they are owners; with 1 owner
    in ~10 holders per post, selection on owners' behaviour is weak anyway, so a sense is the next step only
    if LW9 shows owners and the rest needing different habits); owners still feel the far pain.
  - Checks: tests in both engines (owners spared, others hurt, the order of `sim.npcs` doesn't matter, dims=4),
    `tests/test_engines.py` on a world with both switches on, fingerprints unchanged. Built (bc9d5d6).
  - **Step 0, before training (measured; 2D):** the kept pool `snapshots/lw-c6-best-2d` in LW6's world with
    `post_owners = 1`, `post_pain_others = true` (20 entries x 4 seeds x 1,800 ticks, `runs/relay-LW/measure.py
    --set`, local; predictions LO-1 to LO-4 in the private log). Off-shift shares hardly move overall (area 0.175,
    band 0.269, far 0.556). Owners (one per post, ~7% of founders' off-shift ticks) sit in the area 0.242 of their
    off-shift time against the others' 0.170; with the same founders labelled as would-be owners in the old world
    (nobody spared), 0.184 against 0.175, so the gap is the exemption's, on unchanged brains (reading, model: the
    brains already react to the area pain). Founders in another post's area: 0.014 of their ticks (0.019 without
    the rule); children in any area 0.021 (0.035). Price check (carry-on rule R2) across the 20 entries: area time
    goes with the race's fed score (Spearman +0.40), so selection on fed favours sitting in the area, against the pain.
- **LW9, race rounds with the rule on (relay leg-20261211-140407; 2D).** 4 race-loop rounds from
  `snapshots/lw-c6-best-2d`, LW6's settings plus `post_owners = 1`, `post_pain_others = true`, hunger x0.6 and
  mutations 30 each round (~90 min; kept pool `snapshots/lw9-best-2d`; command in `runs/relay-LW/commands.txt`).
  Measured in the same world as step 0: non-owners' off-shift area 0.170 -> 0.157 and band 0.269 -> 0.283, both
  within the noise between two pools (per-entry z -1.5 and 1.2), far 0.56 unchanged; pain collapses 47.5 -> 37.8 a
  world, far collapses 162 -> 180. Owners still sit in the area more (0.204 vs 0.157). No clear push-out in 4
  rounds; no no-rule control loop was run, so plain drift at hunger x0.6 isn't separated.
- **LW9's 4D and 3D checks (carry-on rule R6; same leg).** Worlds built by one-round race loops with the rule on
  (`snapshots/lw9-4d`, `lw9-3d`), start pools measured with the rule on and with it off, founders labelled as would-be
  owners. Neither start pool uses the area (4D `o2-loopZ-best-4d` 0.006 of off-shift time, 3D forager nursery
  `ws2-3d-w0-r3-s100` 0.011, against 2D's 0.175), so the stick is the relative gap: 4D owners +21% (0.0070 vs 0.0058,
  16 seeds, z 1.3), 3D +7% (0.0116 vs 0.0108, too few ticks to read). 2D's own start pool `g2a-effort05-best-2d`, as
  low in the area (0.043), shows +30% (owners 0.055 with the rule vs would-be owners 0.042 without), so low exposure
  doesn't hide the effect in 2D. **Scope (the leg's call, recorded here):** the step named race rounds in 2D and 4D;
  4D got only these start-pool checks, because its start pools don't use the area, so 4D rounds from them would
  train a different habit first; a loiter-trained 4D pool needs LW1-LW6 in 4D (hours; card LW-i, option c). A loiter-trained 4D pool (LW1-LW6 in 4D, hours) would read 4D properly;
  not run.

### The manager net (waiting on 5zorro, card O3c-m)
Frozen subnets from their own halls, with a manager choosing among them. A subnet needs its
own memory (measured in O3c); 5zorro wants a consensus first: race the memory options only in
a world where some senses require memory.

### The potty gym (decided 2026-12-09; queued: relay item PG)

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
   first and poops in the hole. Repeat until the kept group's middle brain buries at least 0.8 of
   its poops, accidents counted (the AI-LLM's pass mark, vetoable; the hand-built digger buried
   ~0.97 without posts), then return the brains to the race loop.
- **Every net (5zorro, 2026-12-09):** "i want all nets to be potty trained via the gym either
  way": the forager first (Z3's 2D hall, then Z5's 4D hall, rule R6), then each subnet as it
  is built (hunter, worker, and later ones).
- **Rule 6:** a skill gym (AGENT_CONVENTIONS rule 6). Item D made poop a consequence (potty
  pain); this gym selects on burying itself.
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
- **Transition points (marked by leg-20261209-230354):** PG1 the sense built in both engines, off by
  default, tests and fingerprints passing, committed; PG2 the gym's stages 1-2 and the race check (hall,
  gym group, hand-built digger) recorded in 2D and 4D; PG3 stage 3 ("clean burying", below) and its race
  check recorded; PG4 the gym groups' race-loop rounds recorded.
- **Built (2026-12-09, leg-20261209-230354):** `Config.hole_sense` (`docs/ARCHITECTURE.md`),
  `scripts/pg_gym.py` (its docstring holds the AI-LLM's design: only the potty weights mutate, the dig
  and poop rows and biases and the hole sense's column, so foraging stays as bred) and
  `scripts/pg_race_check.py`. Results: `docs/RELATIONSHIPS.md` "Work, wages and occupations" (three
  rows from "A skill gym trains burying"). Stage 3 ("clean burying", the AI-LLM's design, vetoable;
  `pg_gym.py` docstring) was added after stage 2's score bred dig spam and small frequent poops.
  The gym's pools for PG4: `snapshots/pg-clean-2d`, `snapshots/pg-clean-4d` (stage 3, 10 brains each).
- **Why now:** 5zorro wants every net potty-trained "either way". It may also be the fix for
  the border world (card WL-a: half of NPC time at the wall, stink there twice the no-walls
  level, 88% of deaths from stink) if the stink is the wall-sitters' own poop.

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
| O5s step 4 training rounds | in progress (relay item TL; card O5s-a decided 2026-12-09): TL1, TL2 done 2026-12-10 (results: "O5s step 4" above); TL3a (the task gym) built, TL3b (its runs and race checks) done 2026-12-10, its 16-scenario checks done the same day (results above: TL3c starts from `tl-gym-2d-s2x16b` and `tl-gym-4d-s2x16`); TL3c waiting on 5zorro (card TL-c: its runs take item TL past the relay's 4 hours) |
| O5L the loiter world (LW1-LW9) | LW1-LW6 done 2026-12-06; relay item LW: LW7 (the far time) done 2026-12-11, LW8 (the owners-loiter rule) built 2026-12-11 (bc9d5d6), LW9 done 2026-12-11 in 2D, with start-pool checks only in 4D and 3D ("LW9's 4D and 3D checks": scope) |
| Item D potty pain and potty rounds (D1-D4) | done 2026-11-29 (D5 skipped: burying not selected for itself) |
| The potty gym and its "hole here" sense | done for the forager (relay item PG): PG1 done (18e38b6); PG2 and PG3 done 2026-12-09 (stage 3 3f31b4d; results in RELATIONSHIPS); PG4 done 2026-12-10 (race-loop rounds from `snapshots/pg-clean-{2d,4d}`, pools `snapshots/pg-clean-loop-{2d,4d}`; burying kept but slipping, RELATIONSHIPS). Each later net goes through the gym when it is built |
| Compost holes | done 2026-11-28 |
