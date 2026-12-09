# Handoff: Tesseract Folk

Read this first instead of searching around. Read `gotchas.md` before measuring
anything. Stray ideas go in `openitems.md`, not into the current plan.
(`openitems.md` is 5zorro's private brainstorming: gitignored, local only.)

## What it is
An artificial-life society in Python: tiny neural-net NPCs (Creatures-style),
aging, hunger with nutrients, poop → stink → fertilizer, prayer and stale secrets,
all on a conserved-mass loop. It runs in N dimensions (2D now, 4D later) and is
meant to be ported to a C++ mod for 4D Miner. Full design: `docs/DESIGN.md`.
Milestones: `docs/ROADMAP.md`. Rules for working in the code: `AGENT_CONVENTIONS.md`.

## Status (2026-11-02)
- **M0 (plumbing) is done and verified:** all tests pass, 2D and 4D headless runs
  work, mass drift ~1e-13, snapshot resume is bit-identical.
- **Safety first:** `docs/SAFETY.md` (threat model, rules marked
  enforced/planned/decision) and `SECURITY.md` (how to report) exist. `sim/`'s
  no-outside-I/O rule is enforced by `tests/test_safety.py`.
- **Public on GitHub: https://github.com/5zorro/tesseract-folk** (branch `main`,
  first pushed 2026-11-02). 5zorro pushes; agents only commit locally. Licensed **AGPL-3.0-or-later** (`LICENSE`; notes on
  monetizing, contributors and the 4D Miner mod in `openitems.md`). Still open:
  CI, private vulnerability reporting, and a contributor agreement before
  accepting outside PRs.
- **M1 survival is done** (5zorro, 2026-11-02). Plan: `docs/plan-m1-survival.md`. Done: slices
  1–3 (collapse causes, multi-seed `scripts/sweep.py`, honest stability check),
  **4b, the nursery** (`sim/nursery.py`, `--brains-from`) and **6, food scent**
  (`Config.food_scent`, on by default), plus an economy retune with 5zorro:
  eating counts as busy, food only in patches, slower hunger (0.003), costlier
  collapses (300). Criteria settled by 5zorro (plan, Goal): **all four met, in 2D
  and 4D** (3 only easily). 4D uses `food_patch_radius=2.0`.
- **M2 diet drives travel is done** (2026-11-07): passes in 2D, 3D and 4D, with
  4D's diet goal moved to 0.8 by 5zorro. Hunger: 2D 1x, 3D 0.9x, 4D 0.36x.
  4D recipe and the hints for revisiting 4D diet: plan-m2 slice R15.
- `--until-stable` honestly fails (top-ups, population on the floor) and prints
  why. Expect that until M3.
- **M3 started (2026-11-08):** `docs/plan-m3-births.md`.
- **Smiting is off** (`Config.smiting = False`, 5zorro 2026-11-02) until a snapshot
  survives hunger. Piety and smiting return in M5.
- **Decided (5zorro):** play-world hunger stays easy (`nutrient_decay` 0.003);
  harshness, like food scarcity, belongs in the nursery.
- **Decided:** keep pillar 4 ("young can't die") in play. Evolution's deaths
  happen offline in the nursery (harsh `collapse_age_penalty=600`), and gentle
  play worlds start from its best brains.
- Honest state, hunger only (5 seeds × 10,000 ticks, 2D, today's defaults, unseen maps):
  | | From scratch | From `nursery-8` |
  |---|---|---|
  | Collapses / 1,000 NPC-ticks | 1.8 | **0.9** |
  | Lowest nutrient (bar: 0.4) | 0.44 | 0.51 |
  | Births vs top-ups | 19 vs 215 | 85 vs 129 |
  - Collapse causes: nutrients ~60%, body mass ~35% (new: NPCs keep nutrients
    up but don't take in enough mass).
  - Food scent only pays off through the nursery.
  - Nursery snapshots are local only (`snapshots/` is gitignored, ~1 MB each).
    `nursery-7/8` match today's rules; so do `nursery-scarce-1/2` (trained on
    half food) and `nursery-4d-1/2` (4D, `--dims 4 --size 10`, radius 2). Older ones were trained under older rules
    (`nursery-1/2` also need `--set food_scent=false`). Retrain with the
    commands in `scripts/run_headless.py`'s docstring.
    `snapshots/ladder/` holds the slice 3d/3e/3f nurseries, named by world
    (`d{dims}-s{size}-r{radius}-h{hidden}[-rule]-n{seed}`); `ladder.py` reuses
    one only if its saved settings match.
  - Nobody learns or shares secrets, and there's no channel for food
    locations. No social structure is measurable yet (`openitems.md`).
  - 4D needs `food_patch_radius=2.0`: at the default radius every 4D cell grows
    every food, and foraging is trivial (`gotchas.md`).

## Where to pick up
**Relay, 2026-12-08 (leg-20261208-220433): WL step 1 built, step 2 shelved.** `scripts/o2_race_loop.py --door 15 9 5 3 1` is the adaptive door (each round's `wall_door_width`; the kept pool's door check on fresh scenarios against `--door-base`; narrows at 1.25x, stops after 3 rounds stuck). Calibrated first, in the loop's own race world: the doorway's width costs nothing measurable; the border alone multiplies Z3's hall's founders' collapses ~95x at hunger x0.2 (0.010 -> 0.941 per 1,000), 88% stink, with half of NPC time spent standing at the wall (`docs/plan-sidescroller.md` rung 1, "WL step 1" and "Calibration before step 2"). So the doorway ladder has nothing to climb; what to ladder instead is card WL-a (`relay/shelf.md`, private). Relay item HU2L is next.
**Pick up here (2026-12-08, attended): the posts' walk goes around walls (card E1-b option b, built).** `Config.walk_around_walls` (on by default, both engines; no effect without walls): the scripted walks to a post and to an outhouse follow `World.path_steps`, and the outhouse urgency counts the way round. Rooms founders' collapses per 1,000 9.46 -> 1.80, border 8.01 -> 1.48 (no walls 0.99); `docs/plan-sidescroller.md` rung 1 "The walk goes around walls". Earlier walled results (T1c, E1, WL step 0) used the straight walk: `--set walk_around_walls=false` reproduces them row for row. Relay item WL is unblocked (from step 1); the relay stays DONE and paused until 5zorro queues it. Card E1-a's breeding rerun would now run with the new walk. `view-2d.bat` cases 6 and 7 quote the new numbers. Also 2026-12-08: problem cases 13-15 show the sandbox task
gyms (5zorro asked on card G3-a), and the viewer draws one-task-per-worker worlds (the clicked worker's countdown,
count-up and filler; counts when nobody is clicked). 5zorro's other Shelf comments of 2026-12-08 are recorded in
`openitems.md` "From 5zorro's Shelf comments (2026-12-08)". A precompact review the same evening fixed its findings: the walk's distance-map cache is bounded (`sim/world.py` MAX_PATH_MAPS), and `tests/test_view.py` checks launcher case 13 against `scripts/o5s_test.py`'s world.
Also 2026-12-08: hunting level 1 (the apex predator) is planned in `docs/plan-hunting.md` (draft). Its four choices (Shelf cards HU-a to HU-d) were decided the same evening: 5zorro took the AI-LLM's picks, including a game-style relative level as the threat sense. Slice HU1 (creatures exist: `sim/creatures.py`, `Config.creature_counts`) is built the same evening; HU2's code (the `strike` action, kills into the pack, the creature scent and relative-level senses; `Config.hunting`) is built the same evening; its hunger ladder (`docs/plan-hunting.md` HU2) is queued for the relay as item HU2L, after WL (5zorro, "WL and HU2 ladder"; the relay set RUNNING). The scheduled task was turned on at 5zorro's word the same evening (~21:20) after their usage reset, while the app still read weekly 95%: if the first leg set Status to `STOPPED (weekly 90%)`, set it back to RUNNING once the weekly figure is under 90% (WL and HU2L stay queued). A precompact review that night fixed its findings: the warm-start queue offset now counts the creature senses (`sim/nursery.py` `queue_start`; an old queue brain's weights had landed on the wrong inputs in hunting worlds with posts), saved creatures are checked harder, and the plan's text matches the code; the rest is logged in `openitems.md` "Review findings, hunting HU1-HU2".
**Pick up here (2026-12-07, attended): the relay is DONE and its scheduled task paused; the Shelf's open cards wait for 5zorro.** `view-2d.bat`'s problems menu now has cases 9-12 for the latest results (the loiter world before and after LW6, card LW-a; the border run's breeders, card E1-a; the chime with costly presses, card G3-a), and case 7 quotes WL step 0's split of the rooms world's collapses; each case's Watch line names its source. A review found that LW's accident counts may include outhouse visits (openitems, "Review findings, relay item LW"): check that before reading LW4-LW5's accident numbers.
**Pick up here (2026-12-06, relay leg-20261206-190433): the relay is DONE; two cards wait for 5zorro.** LW done: at far pain 0.02 off-shift one-way walking halves (0.90 -> 0.45) and far time falls 0.24, but the freed time goes into the work area as much as into the band round it; read as a walk-in with no learned stop at the area's edge, and in the band the brains stand eating their wage pack (`docs/plan-occupations.md` O5L "LW6", 3b75e37); next step on card LW-a. WL shelved at step 0: the posts' wall-blind walk causes 81% of the rooms world's extra founder collapses (9.46 vs 2.57 per 1,000 founder-ticks with a wall-aware walk, 0.99 without walls; `docs/plan-sidescroller.md` rung 1, d375c78), so the ladder waits on card E1-b option b (a wall-aware walk in both engines). Both cards are on the Shelf (`relay/shelf.md`, private).
**Pick up here (2026-12-06, attended): the relay is set to RUNNING on items LW then WL** (`relay/goal.md`,
private; 5zorro unpauses the hourly task). LW, the loiter world: 5zorro saw bred workers "always press down"
off shift (measured on one world: 39% of off-shift moves, 9.5 cells from their post); LW first builds a
station-free ring round the shift area, moving shift places and a too-far pain, then races four arms. WL, the
rooms ladder: 5zorro, "start the rooms pattern gentle and make it more harsh as the brains adapt"
(`docs/plan-sidescroller.md` rung 1, "The rooms ladder"). Built attended: `Config.wall_door_width`, outhouses
moved off walls in both engines (c889597); the viewer draws outhouses, calls the old "foraging" state "off
shift" (a state, not a net), counts the nets in charge (`scripts/view.py` `NETS`, ready for a manager choosing
among occupation, forager, hunter, resting and bartering nets); `view-2d.bat`'s problem cases say what each
taught or tests, and mark solved ones. The chime is not solved by press effort (G3 measured it; card G3-a).
**Relay, 2026-12-06 (leg-20261206-110526): item LW built and measured, not finished.** Three world rules, off by default in both engines (98fe649, 4c53554, cf3cdc2): `sandbox_margin` (a station-free ring round the shift area), `post_moves` (a post's place is drawn again when its shift ends) and `post_far_pain` / `post_far_distance` (off shift, too far from the next place hurts, cause "far"). Four arms raced and measured (632ae48; `docs/plan-occupations.md` slice O5 "O5L"): without the walk script the brains learn to walk to the post on and off shift, into the area rather than a band round it; the far pain at 0.005 only cuts one-way walking. Next: LW6, arm C with the far pain at 0.02 (`relay/goal.md`, private).
**Relay, 2026-12-06 (leg-20261206-040418):** E1 done: the border bred breeders (its brains pick "mate" on 28%
of ticks) whose own moves bump walls less (44% on rooms), and the posts' scripted walk can't see walls
(`docs/plan-sidescroller.md` rung 1 "E1", "Why"; Shelf cards E1-a, E1-b). G3 done: costly presses didn't make
the scripted chime worth following (gym lift ~0; `docs/plan-memory-reaction.md` MR3 "G3"; card G3-a). O5s step 1
built (d0b0f6a): `sandbox_per_npc`, per-NPC tasks in both engines, off by default; the gym, the viewer and
`g2_jobs_source.py` still read the per-post tasks only (`gotchas.md`). O5s step 2b built (2026-12-06):
`sandbox_filler`, the always-on filler station, both engines, off by default; step 2c too: `sandbox_countup`,
each worker's exact-tick task; step 3 measured (`scripts/o5s_test.py`: the hand-built script does 0.95 of
its countdowns and 0.73 of its count-ups, untrained brains 0.12 and 0.006). Next: step 4 (training) waits on
Shelf card O5s-a (`docs/plan-occupations.md` slice O5 "O5s3").
**Relay, 2026-12-06 (leg-20261205-231204):** V3 done (the viewer pans: right-drag, C/Home or the recenter
button; 94328e0). L1 done: `docs/licence-exception.md`, a draft section 7 permission for closed games, not in
effect (950d387). E1 measured (ffc13c7): border-trained brains make 7.5-12.6% fewer blocked moves but collapse
more and breed 2-3x (`docs/plan-sidescroller.md` rung 1 "E1"); its next step and G3, O5s are in the relay's
items (`relay/goal.md`, private).
**Pick up here (2026-12-05, evening, attended): the relay is RUNNING again** on items V3, E1, G3, O5s
and L1 (`relay/goal.md`, private), queued from 5zorro's answers to the Shelf cards T1-a, SC1-a, H1-a..n,
G2-a and O5r; the host decisions live in `docs/host-interface.md` section 9, T1-a and SC1-a in
`docs/plan-sidescroller.md`. The viewer gained time controls (ticks per second, 0.5 to 1920, buttons, a
rate bar, the wheel) and a drawn legend (`scripts/view.py` docstring); `view-2d.bat` has a "problems" menu
that opens each failed or surprising case as measured. Food types get unequal totals per seed (a type's
total = 603 / the peak of its overlapping patches; even over 400 seeds); 5zorro: leave it, keep trainers
multi-seed.
**Also open (2026-12-05): the memory gym and effort** (`docs/plan-memory-reaction.md` MR3, from "G1a" to
"Smaller effort"). No brain has used the chime, with learned memory or a scripted buffer (G1, G2). A free
`sandbox` press was the shortcut (check e); `Config.sandbox_effort` makes presses cost hunger. From G2a's pool,
jobs hold up to effort 0.5 and fall at 1.0. 5zorro decided (Shelf card G2-a, 2026-12-05): the scripted chime
(G2b's buffer arm) from the effort 0.5 pool, relay item G3. Porting architecture: `docs/DESIGN.md` section 13.
**Pick up here (2026-12-05, later): the native core's first step** (relay item N1). `core/` holds a C++
brain loader and forward pass behind a plain C interface, built and tested in WSL Ubuntu under AddressSanitizer
and UBSan, fuzzed, and checked against the Python brain (`core/README.md`: how to run it, the parity
measured, where the loader is stricter than Python, and what is not done yet). Next on the
port (ROADMAP M11 step 2) waits on the host-interface cards.
**Pick up here (2026-12-05): porting groundwork and walls** (relay items V2, H1, SC1, T1, queued by
5zorro; item N1, the native core's first step, is next). Done, each with its home:
- viewer hover: `scripts/view.py` (hover a tile: what is stored there and every sense an NPC there would
  feel, from the sim's own `Simulation.sense_at`, both engines);
- host interface draft: `docs/host-interface.md` (its 14 open choices wait on 5zorro);
- side-scroller plan: `docs/plan-sidescroller.md` (7 rungs; the sight model waits on 5zorro);
- walls, rung 1: `Config.walls` ("border", "rooms"), both engines, off by default, fingerprints unchanged;
  measured in the plan's rung 1 "Result": walls raise collapses 8-11x for warm brains, likely because every
  direction sense still points the wrap-around way (untested; a decision for 5zorro).
**Now (2026-11-18): occupations plan drafted.** `docs/plan-occupations.md`:
posts with shifts, senses for ticks-until-late and the post's direction, a
fallback walk that leaves late workers frazzled, then a second (worker) net
switched on by the shift, against one brain (5zorro's MR4 question on a
real second job). O0 settled ("Use the defaults"); **O1 built** (2026-11-18:
`sim/work.py`, both engines, `Config.n_posts`, fingerprints unchanged) and its
experiment done (`python scripts/o1_occupations.py --report-only`): nothing
was learned (on time ~0.5%, workers leave 7-13 times a shift, never paid),
working costs 4D foraging, and 2D posts-arm nurseries stopped breeding.
Reading: lateness is nearly free to selection. Next: measure what a shift
costs a worker and test a hand-built stay-at-post controller, then 5zorro
decides whether lateness should cost more.
**Pick up here (2026-11-28, evening): the unattended relay's first working leg**
- The relay (private: `relay/goal.md` holds its items, status and shelf) worked items E, S,
  H, C, A, B, I and D1-D2 on main (commits 7580cf6..3a7cc8a). Results, each in its plan:
  - E: 4D pool n101 never breeds because its brains almost never choose "mate" (plan-m3,
    lever-ladder note); H: idle hunger moves nothing because brains are idle past the
    grace in <= 1% of NPC-ticks (`scripts/probe_idle.py`; plan-m3 "Stink decay and idle
    hunger").
  - A, B: K rises with stink decay (~10-32x for 8x) and with the stink threshold (~5.6-10x
    for 4x) where stink binds (plan-m3 "K against stink decay" / "K against the stink
    threshold"); I: a hand-built digger (`scripts/probe_digger.py`) lifts K by at most ~1
    bin, stink still 54-100% of deaths (plan-m3 "Would compost holes raise K if used?").
  - C: O2's attendance parts fail in 2D after rung C rounds 4-7 (plan-occupations "Rung C,
    rounds 4-7"); next step is 5zorro's.
  - D1: new rule `potty_pain` / `potty_pain_ticks` (both engines, off by default,
    fingerprints unchanged; `tests/test_potty.py`); D2: its ladder
    (`scripts/potty_ladder.py`; plan-occupations "Potty pain"); D3 (second leg): potty rounds,
    2D's race arm buries 10x the no-pain run by round 3 but only 0.2% of poop actions, 4D
    nothing (plan-occupations "Potty rounds"). Next for D is 5zorro's.
  - O3a (second leg): the worker net (`worker_net`, `worker_lead_ticks`, `freeze_forager`; both
    engines, off by default, fingerprints unchanged; plan-occupations slice O3 has the
    implementation choices). O3b (third leg, 2026-11-29): two nets with a frozen forager
    attend more than one brain in rung C's loop (round 3: 2D 0.61 vs 0.48, 4D 0.66 vs 0.52, fed no
    lower), mostly because the frozen forager keeps the start pool's attending, which one-brain
    nurseries erode (plan-occupations slice O3, "O3b").
  - Z (third leg, 5zorro's zero-food test: mutation 120 -> 30, hunger laddered up): in 2D attendance
    0.22 -> 0.73, and its pool beats the fixed-hunger loop's best at the hard end (0.82 vs 0.67,
    collapses 0.07 vs 1.69); 4D lost to fixed hunger (0.33 vs 0.57). The 4D follow-up is 5zorro's call
    (plan-occupations "Item Z").
  - Fourth leg (2026-11-29), on 5zorro's Shelf answers: D4, the dig knock-out race: switching burying
    off changes neither fed nor collapses, so D3's rise wasn't selected for burying's own payoff, and
    the zero-food potty rounds were skipped (plan-occupations "Potty rounds"). Z4: 120 mutations a child
    cost 4D attending only 0.007 more than 30; Z3's 4D easy rounds left the nurseries' hall of fame
    nearly blind (no collapses to rank by), so 4D's last attempt, Z5, laddered hunger from x0.7:
    it worked (0.12 -> 0.77; at x1.0 its pool `snapshots/z5-best-4d` attends 0.82 vs the fixed
    loop's best 0.64), so 4D's easy end needs a few collapses ("Item Z"). O3c: an NPC assembled from an M2 forager and Z3's 2D worker nets attends and feeds
    better than either half alone, below O3b's pool trained in that world (slice O3). O5a: sandbox
    duties built (`sim/sandbox.py`, both engines, off by default; the AI-LLM's choices in slice O5).
  - Fifth leg (2026-11-29): O3c in 4D: the assembled NPC feeds (0.93) but attends less than Z5's workers alone, because
    its worker net reads memory only the forager writes; clamping that memory lifts it to 0.57 attending (slice O3, "O3c").
    O5b, 2D (rerun twice after review fixes in its script): at plain wage x0.25 a scripted sandboxer collapses 5-13x
    less than workers who only stand at the post, and the ladder x0.3 -> x0.6 has a hard end, barely (slice O5, "O5b";
    the first run's "about half as often" was the script's bugs). Next on O5 is card O5r on the relay Shelf (a memory
    gym first, relay item G1); card O3c-m stays open.
  - Sixth leg (2026-11-30): G1a, the memory gym. New rule `sandbox_chime` / `sandbox_chime_delay` (`sim/sandbox.py` "The
    chime", both engines, off by default, fingerprints unchanged): a one-tick chime names a random station, workable only
    after the delay. `scripts/g1_gym.py` measures whether workers stand on the named station. Z3's 2D hall with random
    chime weights shows no skill at delays 1-8, and 6 race-loop rounds in that world gave 0 tasks done and no skill
    (plan-memory-reaction "MR3: memory gym"). Next is 5zorro's (relay Shelf card G1-a).
  - Seventh leg (2026-12-01): G2a, sandboxing with the task visible (5zorro chose two stages). Race-loop rounds from
    random-seed brains (`o2_race_loop.py --start random`) do jobs: their raced arm's kept pool does 0.41-0.53 of the
    tasks in rounds 1-5 while its unraced control falls to 0.03; Z3's warm hall never passes 2%. The route is pressing
    `sandbox` on most ticks near the post (a refused press is free; gotchas.md). Pool `snapshots/g2a-best-2d`, G2b's
    start (plan-memory-reaction MR3 "G2a"). G2b (same leg): a visible cue faded over rounds (`sandbox_chime_cue`) vs a scripted per-NPC chime
    buffer (`sandbox_chime_memory`), both new rules, off by default: neither arm learned the chime (gym lift within
    +-0.004 at every delay); next is 5zorro's (relay Shelf card G2-a; plan MR3 "G2b").
- Predictions and HIT/MISS: the private predictions log.

**Before that (2026-11-28): one branch again; debugging the extreme-stink crash**
- `compost-hole` is merged into main (471c067); branch and worktree removed. Work on main
  only from now on (5zorro, 2026-11-28). The potty runs and snapshots moved here:
  `runs/queue-potty/`, `snapshots/potty-{2d,4d}` (run 1's bit-identical copies as `run1-*`).
- Findings are written up (f955471): plan-m3 "Lever ladder results" to "What limits each
  world" (stink sets K; stink decay the strongest lever; 4D enrichment overshoot; big tiles
  reach-limited; an Allee threshold near 0.005-0.01 a cell), plan-occupations "O2: rung B
  again and rung C" and the compost section's potty result (no digging learned in 4 rounds),
  rows in `docs/research-tuning.md`. Predictions and HIT/MISS: the private predictions log.
- Fixed 2026-11-28 (78010bc): the extreme-stink crash (gotchas, "No soil cell can absorb
  the rounding entry": the top-up floor pumps the soil into poop; the plug now falls back
  to a poop cell, counted as `mass_plugs_poop`).
- Next queue (one queue, from main): the open tests are listed in `openitems.md`, "Next
  queue candidates (2026-11-28)". Write each prediction before launching; launch in a
  background shell; resume with `python scripts/run_queue.py <queue.json> --resume`.

**Before that (2026-11-27): both overnight queues finished; results read, not yet written up**
- Density queue done 22:40, O2 queue done 05:28 (`runs/queue-*/status.json`). Both
  stink ladders exit 1: 18 of 480 tasks hit an open mass-plug crash (gotchas, "No soil
  cell can absorb the rounding entry"); their rows are saved, report them with
  `density_ladder.py --report-only --csv runs/queue-density/stink.json` and
  `runs/queue-o2/stink-decay.json`.
- Results and HIT/MISS are in the private predictions log (lever ladders MISS with slow
  thinking written out; stink decay the strongest lever; 4D: more food, fewer NPCs;
  idle hunger no effect; rung B again MISS, rung C HIT). Next, waiting on 5zorro: which
  of slow thinking's two tests to run, the gotcha fix, then the write-up into
  `docs/research-tuning.md` and the plans, and the compost merge.

**Before that (2026-11-26): an unattended queue of density lever ladders was running**
- What: `scripts/run_queue.py runs/queue-density/queue.json`, started detached
  2026-11-26 19:15, stopped ~20:25 after the growth ladder crashed on the
  negative-soil bug (gotchas; fixed f4fcbf1), relaunched 20:29 (python pid 8944,
  hidden). About 45 min per ladder (growth: 71/240 tasks at 13 min). Ladders now save per task to `<name>.partial.jsonl` and resume. Four ladders of
  `scripts/density_ladder.py --lever` (food growth, stink damage, patches per
  type, soil per cell; each at 5 values, 1D-4D, 6 tile sides, 3 seeds x 20k,
  floor 30). 5zorro's question: the stable population when food grows only in
  patches D apart, and how it scales by dimension ("I want to see the
  relationships here").
- Check: `runs/queue-density/status.json` (state, minutes, exit per ladder);
  when all are done, `runs/queue-density/summary.txt` holds every report. A
  ladder alone: `python scripts/density_ladder.py --report-only --csv
  runs/queue-density/<name>.json`. If the queue died, re-run the same command:
  it skips ladders already done.
- Then, chained (a hidden pwsh waits for the density queue's python, pid 8944 since the
  relaunch; chain pwsh pid 9204, to exit): `scripts/run_queue.py runs/queue-o2/queue.json`, four
  `o2_race_loop.py` loops from `snapshots/o2-loopZ-best-{2d,4d}`: rung B again
  (`o2-loopBZ-*`) and rung C (`o2-loopC-*`, `walk_to_shift=false`), 2D first;
  ~1 h per 2D loop, ~2.3 h per 4D loop. Then two more lever ladders, added
  2026-11-26 at 5zorro's request (survival-mechanics expert: games and physiology
  charge less hunger at rest): `idle-hunger` (`idle_hunger_multiplier` 0.5-4.0)
  and `stink-decay` (`stink_decay` 0.0125-0.2), rows in `runs/queue-o2/<name>.json`.
  Whole chain ~11-12 h from the relaunch. Status in `runs/queue-o2/status.json`,
  reports in `runs/queue-o2/summary.txt`. If the chain died, run that command
  (it resumes). Predictions: `predictions.md`, "rung B again and rung C" and
  "idle-hunger and stink-decay ladders".
- Predictions (written before): `predictions.md`, "density lever ladders".
  Mark HIT/MISS there, then write the relationships into
  `docs/research-tuning.md` and a plan section.
- While they run: don't edit `scripts/density_ladder.py`, `scripts/o2_race_loop.py`, `scripts/o2_race.py`, `scripts/m3_ladder.py`,
  `scripts/ladder.py`, `scripts/sweep.py` or `sim/` (the queue imports them).
- Compost holes: merged 2026-11-28 (plan-occupations "Compost holes").
- Disk: ~100 GB free on C: (5zorro, 2026-11-26): no need to be stingy with
  snapshots yet; deleting them is not urgent.
- Four experts exist (private): `.claude/agents/{neuroevolution,survival-mechanics,c-memory-safety,game-modding}-expert.md`
  with notes in `experts/` (README there; the last two built 2026-12-04 for the port).
- Fix after the queues (fresh review 2026-11-26; done 2026-11-27: entry checks, utf-8, the
  Windows replace retry, PIDs in the status, args-changed reruns, `--resume`/`--fresh`, exit 1
  on a failed run, int levers):
  - `run_queue.py`: still no lock and no timeouts (PIDs are recorded, not checked), so
    `--resume` while an old runner or child is alive runs a ladder twice (openitems).
  - `density_ladder.py`: `food_capacity` builds a float64 Config without
    RESEARCH_DEFAULTS; report nits (floor share exactly 0.05, all-NaN causes print 0%, the header
    prints `--patches` when patches is the lever).
  - `sim/snapshot.py` on main: old dole snapshots resume with the new gate
    (`dole_satiation` 0); the compost branch adds LEGACY 1.0 (resume as saved).
- Known limit (compost branch): `nursery.add_new_outputs` maps missing output
  rows by count, so a brain trained with `dig` but without `eat_pack`, put in a
  world with both, would be mis-mapped silently.
- The first density ladder (floor 4) sat mostly on the floor: a MISS, logged in
  `predictions.md`; the compost-hole design (5zorro's answers) is in
  `openitems.md` "Compost hole" (built on the branch above).

**Pick up here (2026-11-22): the zero-food world is built and read**
(plan-occupations "5zorro's zero-food world"). Rules (both engines, off by
default): `post_pain`, `carry_body_ratio`, `unemployment_dole` (newcomers fed
just enough until their first shift tick). Hand-built worker check: 4D
carries itself on births with the dole, 2D breeds but not enough (bodies
hold 100 ticks). Race loop there (`runs/o2-loopZ-{2d,4d}.json`): attending
pays (Spearman +0.84 to +1.00), 4D attendance 0.10 -> 0.57. Head to head
(`o2_head_to_head.py`): in rung B's world the zero-food best attend 3-7x
rung B's best and are as fed. Pools: `snapshots/o2-loopZ-{best,control}-{2d,4d}`,
`snapshots/o2-loopB-best-{2d,4d}`. Open for 5zorro: rung B again from them,
rung C, 2D's reserve (week-of-reserve idea).
Fifth review (2026-11-26) found the dole could overfeed (satiation ratchet);
fixed the same day (`dole_satiation`, empty stomach on the nutrient
trigger). The check rerun moved nothing (4D identical, 2D within +-15%), so
the zero-food results stand; plan-occupations "The dole fix" / "Rerun
results". Gaps in "Known gaps (fifth pre-compaction review)".

**Before that (2026-11-21, fourth compaction): 5zorro's zero-food world.**
5zorro's newest idea: no wild food at all, and the workplaces become
"pain" spaces when not on shift; see whether brains feed and breed from
their packs. Not built: the facts checked and the design questions are in
plan-occupations "5zorro's zero-food world"; ask 5zorro those questions
first. Before it, the proposed check: the hand-built worker in rung B's
world. Current state: plan-occupations "O2: next and open (updated
2026-11-21, fourth compaction)"; fourth-review gaps there too.

**Before that (2026-11-21, evening): rung B is read** (plan-occupations
"O2 rung B", results): no attendance gain (2D +0.003, 4D -0.010 over
control); luck removed, attending costs in rung B (more collapses in 2D;
less fed and more collapses in 4D), so selection has nothing to climb.
Calibration couldn't hit rung A's target (the wage is a weak knob when
brains earn 10-20% of it); 5zorro picked the solver's nearest point.
Proposed next: the hand-built worker check in rung B's world (does a
perfect attender beat naive?). Race fed to mate saturates in 4D (short
races from full bodies).

**Before that (2026-11-21): rung A in the backpack world is read.** No
average selection for attendance (2D -0.023, 4D +0.007, as in the meal
world); one borderline 2D jumper (n101 s201); pack eating on shift rose in
4D and follows attendance in 2D. The race-based selection loop is designed
(plan-occupations "O2: race-based selection loop"): 5zorro chose fed to mate,
4 rounds, and testing top-20 brains vs whole halls (crossover check each
round). M2 recheck done: the M2 pools still pass under today's physics and
O2's forager shape (`scripts/m2_verdict.py`), so round 0 can start from
them. `scripts/o2_race_loop.py` ran 4 rounds in 2D and 4D (results in
plan-occupations "O2: next and open"): race selection on fed to mate raises
fed in both and attendance in 2D (+0.06), at +45% collapses in 2D; a
crossover child breaks beyond parents' weight distance ~1.0 (a threshold in
4D). Next is 5zorro's call (score with collapses too, more rounds, the
head-to-head race with a distance-based similarity factor); 5zorro's new idea, carry room 2 x the nutrients (6),
is written up in plan-occupations "O2: next and open", not built.
Snapshots `snapshots/o2a-pack-{2d,4d}` added (not M2-checked).

**Before that (2026-11-20, later): read rung A in the backpack world.**
5zorro chose "Backpack world". Running: `o2_rung_a.py --set
wage_rule=pack,eat_pack_action=true,carry_capacity=2` at the harder targets
(2D and 4D, out `snapshots/o2a-pack-{2d,4d}`), then races of the rung A
halls (`runs/o2-race-pack-{2d,4d}.json`). Read with `--report-only --csv`
on `runs/o2-rung-a-pack-{2d,4d}.json` and the race files; compare with the
prediction (plan-occupations "Rung A in the backpack world") and with step 3
(`runs/o2-rung-a-harder-{2d,4d}.json`). Correction made: any eat action
eats from the pack on a bare cell, so naive brains take ~4% of bites from
the pack, not 0.1-0.2% (that was `eat_pack` alone).

**Before that (2026-11-20, after the third compaction): 5zorro picks how
to train after the pack check.** Read (plan-occupations "Pack check
results", "Probe results", "O2: next and open"): old brains can't use a
packed wage (jumper halls lose attendance in pack-world races); a hand-built
worker that eats its pack on shift does about as well as in the meal world,
one that eats only off shift collapses 2x as often. Options: train in the
pack world, keep the meal world, or meal plus leftovers into the pack.
`o2_check.py` gained `--pack-on-shift`, `--pack-hunger`, `--arms`.

**Before that (2026-11-20, third compaction): read the pack check.** Two
runs were going at compaction (plan-occupations "O2: next and open" has the
read commands): meal vs pack worlds (`o2_check.py --set
wage_rule=pack,eat_pack_action=true,carry_capacity=2`) at the harder
calibrated targets, and the old halls raced in a pack world. The prediction
is in the plan ("Pack check"). Built since the last compaction: the pack
wage and the `eat_pack` output (5zorro's backpack idea, one output, off by
default, both engines, fingerprints unchanged), races (`o2_race.py`),
long-term races (`o2_longterm.py`), surprise probe (`o2_surprise.py`),
calibration solver (`o2_target.py`), payoff reader (`o2_payoff.py`).
5zorro's decisions this stretch: relationships first ("a quick flag change
and a 20 min run"), seasons match on starving share and fed to mate, no
skipped steps, train/measure by races, occupations shouldn't require long
travel, one eat-from-pack output. Open for 5zorro: the head-to-head
breeding race with a similarity factor (rule 6 caution), snapshots to keep.
Third-review gaps are in the plan.

**Before that (2026-11-19, after the second compaction): the nursery-rules
grid is in (plan-occupations O2 "Grid results").** 5zorro decided:
relationships first (a world is a set of flags), seasons match on starving
share and fed to mate, no skipped steps. The grid found starving share
peaks (~10% 2D, ~4.5% 4D per life) then falls, likely set by the collapse
rule's nutrient top-up. The collapse-floor test (plan "Collapse-floor
results") found the floor is part of the cause, and starving per life
divided by the never-eater ceiling is the same in 2D and 4D (~0.4-0.5).
Step 2 is done (plan "Confirmation results"): `o2_target.py` solved the
grid for two hardness targets and both dimensions landed on them. Step 3
(plan "Step 3 results"): rung A at both targets selected no attendance in
either dimension. The payoff probe (plan "Payoff results") found
attending does pay and is selected within every harder nursery, so the null
is in the response: attendance looks barely heritable. Proposed next:
measure heritability (copy vs source) and repeatability (same brain twice).
Then races (5zorro: "having the race would allow us to really see if the
'one off nursery' ... is a good consistent long term hall of fame";
`scripts/o2_race.py`, plan "Race results"): the jumper nurseries' halls
are consistent (attendance ~97% brain), 5 of 18 jumped, so the bottleneck
is discovery. Next proposed: continue jumper and sibling nurseries and race
again (long term); 5zorro's head-to-head breeding race with a similarity
factor is a design question in the plan (rule 6 caution). Race
surprises (plan "Surprise results"): in 4D the post is where attenders
find mates (they breed ~200x more; soil diffusion irrelevant in a race);
in 2D attenders eat more but starve on a nutrient (not breeding; reading:
the post narrows their diet).
Earlier floor-probe differentials were pooled across nurseries; within
nursery they differ (corrected in the plan). New snapshots: `snapshots/o2a-{gentle,harder}-{2d,4d}` (~140 MB,
not M2-checked; 5zorro decides whether to keep).

**Before that (2026-11-19, second compaction): 5zorro picks how to
calibrate the work season, then rung A trains there.** The wage ladder
(naive M2 pools, wild food x 0.01, wage 2.5 -> 0) found rewards hit a ~9%
starving ceiling in 2D (the shortage moves into thin bodies and lost
births) and 4D barely starves even with no wage (the wage moves fed to
mate instead). Options in plan-occupations O2 "Wage ladder results": a
target under the ceiling, a second breeding measure, or food and wage cut
together. Hunger is fixed per dimension (5zorro: arbitrary; seasons differ
by rewards; DESIGN "Hunger is fixed"). Second-review gaps are in the plan.

**Before that (2026-11-19): shortfall defined and tested.** Rung A raised attendance only in 4D pool n100. In
2D, scarcer wild food and more hunger turned selection on attendance on.
5zorro wants one hunger for every season (forage, work, hunt) with rewards
normalized; rewards / k turned out much gentler than hunger x k. The
measure that lines both up is the **starving share** (ticks with the lowest
nutrient under 0.1): hunger collapses ~ 27 x starving share, both arms on
one line, and selection on work switched on at ~6-7% starving. Body
shortfall (ticks under min body mass) is a separate channel to keep near 0.
Plan-occupations O2 "Shortfall" has the table and a proposed calibration
rule; research-tuning has the relationship rows. Calibration on the naive M2 pools (`o2_calibrate.py`, 5zorro's pick of
reference): 2D starving rises ~2.2 points per halving of wild food and
tops out near 9% (the paid forced half is a floor); 4D never starves at its
hunger (the wage alone covers need). Open: the one hunger (5zorro), then a
wage ladder to the starving target in 2D and 4D; 2D's usable setting until
then is food x 0.01, hunger x 1.25. snapshots/o2a (93 MB) not checked against M2.

**Before that (2026-11-18): O2 designed.**
`docs/plan-occupations.md` "O2": work is how they forage (food per tick at
the post, the only reward; no task score, no masking, one brain). The script
brings them to work and pulls them back through the reaction queue for the
forced part of the shift; the optional part pays; scarce wild food means
skipping work leaves them barely alive and rarely breeding. Ladders A (forced
then optional), B (all optional, still delivered), C (no help getting there).
Every training adult has a job (workplaces without a cap). Step 0 is a
measurement (forager intake per tick, births vs scarcity, work-phase cost),
then build, then a hand-built controller check, then rung A with a
prediction. Memory work is parked; social kin-sense idea in openitems.

**Before that (2026-11-10, 5zorro's design): reaction queue and memory net.** Plan:
`docs/plan-memory-reaction.md` (results, predictions, known gaps).
- **MR0 done:** today's 2 recurrent units are a few-tick echo plus a per-NPC
  offset; holding them at 0 hurts 2 of 8 4D nurseries (kept). The shrine
  sense sways choices most (why: open).
- **MR1 done:** `Config.reaction_queue` built (both engines, LLM pawn seams,
  warm start by widening brains). A delay of 1-5 ticks costs today's brains
  nothing measurable.
- **MR2 done:** `Config.memory_slots` + a memory net carried in the genome
  (`Brain.memory`), `write_memory` for controllers. Experiment
  (`scripts/mr2_experiment.py --report-only`): after 60k ticks the forager
  ignores its slots (memory minus blind follow = 0 in 2D and 4D); writing
  stays at the random start; score gaps are nursery bistability. Next:
  5zorro picks between giving memory a job (worlds where scent doesn't
  reach) and helping the search; fix the plan's "Known gaps" (mutation
  budget split first) before any rerun.
- **MR2b done (2026-11-11):** memory net now has its own mutation budget;
  `Config.scent_floor` hides weak scent. At floor 1.0 foraging didn't change
  at all and memory stayed unused: in these dense worlds far scent isn't
  what NPCs rely on. Next: a scoring-only probe at floors 0-10, then
  probably sparser food for memory (plan, MR2b results).
- **Scent probe done (2026-11-11, `scripts/scent_floor_probe.py`):** today's
  foragers don't use food scent at all (no scent: 4D diet slightly better).
  The worlds are dense enough for local senses. Memory (and scent) need
  sparser food; 5zorro decides the world change.
- **MR2c designed (2026-11-11, not run):** sparse-food worlds (1 patch per
  type, small rich patches; plan "MR2c") where a blind search costs about
  the nutrient slack; 3 steps (world check, does scent pay, memory).
- Next after MR2: MR3 (hall of fame), MR4 (one brain vs two). M3 history below.

**Now (2026-11-08): M3, stable population from real births.** Plan:
`docs/plan-m3-births.md` (goal rewritten with 5zorro: births 10x top-ups, off
the floor and the cap, cv < 0.15, in 2D/3D/4D at each dimension's M2 hunger).
S1 baseline done: 3 of 55 worlds pass (all 3D, nursery n100); most worlds fall
from 60 to the 30 floor over 30k ticks; 4D's trained brains have fewer births
than scratch (0-10 vs 35). S1b (`probe_births.py`): a steady world needs ~2
children per life, most sources have 0.3-1.2; 3 of 4 4D nurseries stopped
trying to mate; children of distant parents collapse more. Next: S3 (race for
births, 5zorro's cross-entry idea) or S4 (axes x brain size), 5zorro's pick.
**S3 done (2026-11-08):** scoring births in the race restores 4D mating (~1,100
births per play world), but worlds boom to the cap, then starve: the rich food
cores lose their soil (eaten there, pooped everywhere, nothing carries it
back). M3 needs a soil rule first (plan-m3 S3 result, open decision 6).
**S3b done (2026-11-08):** `Config.poop_diffusion` / `soil_diffusion` (off by
default; `scripts/trace_soil.py`). Soil diffusion (0.03 or more) keeps the
cores fertile; poop diffusion doesn't help. The births-race worlds now sit at
the cap (250) instead of crashing. 5zorro: soil diffusion as the default,
hunger may move, every world should pass M3, fix M2's 4D diet goal if the map
caused it. `soil_diffusion` 0.1 is the default since 2026-11-08 (re-baseline
in plan-m3 S3b; every earlier M2/M3 number was measured with soil mining).
**S3c (2026-11-08):** with the 250 cap every world sits on a rail; with it at
2,000, 4D births worlds pass M3 at 0.6x (12/12) and 0.75x (10/12), steady at
~1,500 / ~770 NPCs (stink-held). M3's 30-250 band is below 4D's viable density
(~0.08 NPCs per cell; 250 on 10,000 cells is 0.025). Near the floor, mating
fails on hunger and on density, not age. Smaller 4D maps (size 6-8) bring the
population into the band (84-267 NPCs) but it cycles (cv 0.45-0.95, stink
deaths ~95%), like 2D. **Next:** confirm stink as a delayed regulator (trace),
then a stink-rule test; S3e (small maps raise 4D diet to ~0.9), S3d.
**M3 closed by 5zorro (2026-11-09):** populations hold on births and boom/bust
on stink; "mark it done and move on" (ROADMAP, plan-m3 top). Next is 5zorro's
pick: M4 (trade), S3e (M2's 4D diet 0.9 via map shape), S3d (whole-meal
plants), or game-layer design (performance/LOD notes in `openitems.md`).

0. **State at 2026-11-06 (end):** results of the day are in
   `docs/plan-m2-diet-travel.md` slices R7-R9 and the laws table in
   `docs/research-tuning.md` ("Relationships we measured"). 2D and 3D pass M2
   (two eat actions and the track record are defaults now); 4D fails. Ruled out
   for 4D: senses (a sense-only forager passes), the action draw, brain size
   (4-64 units), crossover top-ups, anneal and ramp nurseries, the craving and
   mating senses. **4D nurseries peak at 50-200k ticks and then decay: mutation
   load under weak selection** (slice R10: not the nursery rules, not luck;
   freezing the hall of fame holds the peak; weights drift at the neutral rate).
   **Births can't carry selection yet:** today's 1x hunger is past 3D's and 4D's
   fertile range, and 4D births are density-limited (slice R11). Also built, off:
   hall-of-fame birth bonus, child credit, trials (`sim/trials.py`), frozen;
   `scripts/probe_decay.py`, `scripts/hunger_ladder.py`. **2026-11-07 (R12):** the
   travel-time worlds are sane (never-moving NPCs starve); at each dimension's
   fertile hunger 2D passes, 3D loses diet and collapses, 4D still fails diet
   and types: hunger isn't 4D's lever, but 4D at 0.36x has births. **R13 (2026-11-07):** trials lose in 4D at
   0.36x (no collapse signal to rank; half the generations); split hunger
   (body burn low, nutrient decay 1x) gives no births. **R14 (2026-11-07):**
   `scripts/arena.py` races the hall of fame on shared scenarios (common random
   numbers, successive halving). To 700k ticks in 4D at 0.36x: no advantage over
   the plain nursery; both level off at ~2.65 food types (types goal met after
   ~200-300k), diet stuck at ~0.80-0.86. Luck: after ~60k ticks the hall of
   fame's brains are near-equal and its own ranking predicts the race at chance;
   race verdicts are washed out within one 20k round (~1% of kept entries
   survive). With the picks made to persist (raced entries, arm `persist`):
   same types ceiling, diet +0.05 (0.85), still short of 0.9; luck isn't the
   cap (rescored 2026-11-08 after the review fixed raced marks leaking into
   seeded worlds: same numbers within 0.01 diet). **R15:** mutation size (inverted U at the default) and brain size
   (8-32, flat) don't move it either; diet ~0.78-0.80 in every cell. 4D's diet
   ceiling isn't a training-method limit. **5zorro moved 4D's diet goal to
   0.8 and closed M2 (2026-11-07);** revisit hints are in R15. Next: M3
   (births, `docs/ROADMAP.md`) or the manager nets (`openitems.md`), 5zorro's pick. Pick of hunger per dimension
   waiting on 5zorro: 2D 1x, 3D 0.9x, 4D 0.36x. Built and off by default: `topup_crossover`,
   `craving_sense`, `mate_sense` (pheromone call), `actions_off`,
   `extra_stay_actions`, `hidden_units=0`; `Simulation.set_rule`. 5zorro's open
   questions: the private `openitems.md` (2026-11-06 list).
   ~38 commits local, unpushed (5zorro pushes). Snapshots kept: only the ones
   that pass M2 under the current rules (2D/3D: `snapshots/ladder3`, `sizes`,
   `outputs`, `ramp-e1.0-f30`). Older folders named below are gone; rebuild
   them with the command next to them. CSVs aren't published: evidence = rerun
   the script.
1. **M2: diet drives travel.** Plan: `docs/plan-m2-diet-travel.md` (the history
   of slices 1–3f with every table lives there). Where it stands (2026-11-04):
   - **2D passes every criterion,** with criterion 3 measured by the move-based
     metric (slice 3c: nursery brains head for their needed food beyond random
     steps and beyond scratch). 5zorro hasn't accepted that revised criterion 3.
   - **Higher dimensions fail on food types per life:** 3D (size 14) 2.3 of 2.5,
     4D far worse. **5zorro (2026-11-04): don't move the goalposts; explain the
     trend first.**
   - **Found cause (slice 3f): crumbs.** Gaussian patches leave crumbs
     everywhere, and the eat instinct picks food by need *per unit*, so it takes
     a crumb of the needed food even beside a full bite of another (84% of crumb
     bites in 2D). In 4D, crumbs dominate (mean bite 7% of a full one, 88% body
     starvation). Brains don't learn to skip crumbs. Carried food is never eaten.
   - **Meal scent** (`Config.scent_min_food`, default off) was tested: no effect
     alone.
   - **Next (5zorro's design, plan slice 3f):** two eat actions, `eat_most` (biggest
     bite) and `eat_need` (today's rule), chosen by the brain; then meal scent
     on top; then the memory stack (slice 4a).
   - **Research slice R (2026-11-04, 5zorro: settle the research before new
     levers):** smell reach is *not* why 4D fails (the smell points the right way
     92-100% of the time in every dimension). Mutations per child: the textbook 1
     per child loses; 10-100 is a plateau; with mutations held equal, 16 hidden
     units are no longer worse than 8. A chosen parent's score is mostly luck
     (R3). **5zorro's lineage-adaptive mutation (R4) is the best 3D result yet:**
     collapses 0.75 vs 1.03, food types 2.36 vs 2.12 (6 of 6 pairs); base 10
     lost. **Now the defaults** (5zorro, 2026-11-04): `mutations_per_birth = 30`,
     `mutation_lineage = true`. Earlier runs and ladder nurseries used the old
     rule: rerun baselines before comparing, and retrain nurseries (`ladder.py`
     refuses stale ones). **Hall-of-fame track record (R5, 5zorro, on by default since 2026-11-06):**
     2D collapses 0.95 -> 0.60 (best yet); 3D same mean, steadier. Proposed as the
     default. 1D/2D regression check: nothing broke. New nurseries live in
     `snapshots/ladder2`. Next idea: gentle-to-harsh nursery ramp (`openitems.md`).
   - **Random-walk luck (R6, 5zorro):** search time per extra dimension grows by
     ~0.7 x width / target size at fixed width; our travel-time worlds keep 3D
     close to 2D. 40,000-tick 3D nurseries = 20,000-tick ones. Not 3D's limit.
   - **5zorro's two eat actions (slice 3g, 2026-11-05, built, off): 3D meets every
     goal** (food types 2.36 -> 2.69; lowest nutrient 0.41, on the line). Body
     starvation nearly gone everywhere; 4D collapses 6.3 -> 2.6 but 4D still
     fails. Brains use a fixed eat_most/eat_need habit per dimension, not
     situational choice. **Both two eat and the track record are on by default
     since 2026-11-06 (5zorro).**
   - **Slice R7 (2026-11-06): width and the anneal nursery.** 3D passes at every
     brain width, even linear (`hidden_units=0`, new); collapses are U-shaped in
     width with the best at 4 in 3D and 4D; 4D fails at every width (not brain
     capacity). 5zorro's anneal nursery (`scripts/anneal.py`) loses to the fixed
     nursery, because hunger settles at 0.2-0.6x play under a 150-NPC line.
     5zorro's ramp (hunger only rises, top-up floor 30/100) doesn't beat the
     fixed nursery either: more ticks at full pressure = better so far. Next
     proposed: crossover top-ups (a top-up is the child of two tournament
     winners), spawn-near-food as a separate switch.
   - **Slice R8 (2026-11-06): the 4D senses are fine.** A sense-only forager
     (`SenseController`, `scripts/probe_senses.py`) meets the diet goals in 2D-4D;
     brains fail to learn the need x gradient product. Proposed lever: a craving
     sense (needed food's scent gradient per axis). Crossover top-ups built
     (`topup_crossover`, off): no consistent effect. Nurseries end with 28-30 of
     30 NPCs being top-ups: selection there is already the hall of fame.
   - **Craving sense (`craving_sense`, built, off):** no fix for 4D at any width,
     even linear. 2D/3D pass everywhere. **R9:** 4D is 10x sparser for mates
     (someone within reach 3% vs 17% in 2D), but most mate attempts come from
     NPCs too young/thin/unwell to mate; births are rare in every dimension.
     **Next:** a hand-built craving-following brain through the normal action
     draw: does a working 4D brain exist? **Answered:** the action draw isn't
     the limit (a forager right 30% of the time passes 4D); the search is.
     **4D nursery length (5zorro):** at 16 units 4D improves steadily from
     20,000 to 120,000 ticks (types 1.96 -> 2.23, still failing); at 4 units it
     plateaus and worsens. **Mating sense with a pheromone call** built
     (`mate_sense`, off); no births in any 4D nursery with it. **Brain size vs
     training length:** ticks to the knee ~ sqrt(weights) in 2D and 3D.
     **4D 700k baseline peaks at 100-200k ticks, then decays** (cause untested).
     Outputs vs training time: no clean law (dummy outputs are cheap). 64 units
     peak at 100k too and never beat 16/32. Open with 5zorro: a second hidden layer; directional
     movement (5zorro plans to test).
   - **4D Miner targets (5zorro, 2026-11-04):** land walkers on 3D surfaces, 4D fish
     and birds in full 4D. Both 3D and 4D must pass.
   - Speed: ticks 27-39% faster (bit-identical); `scripts/fingerprint.py` checks
     refactors. 5zorro's keyed-randomness idea (seed, tick, entity) is an open
     decision (`openitems.md` Speed).
   - Tools: `scripts/ladder.py` (dims × brain size, `--worlds time`, `--set`),
     `scripts/travel_time.py`, `scripts/probe_supply.py`, `scripts/probe_crumbs.py`,
     `scripts/probe_scent.py`, `scripts/fingerprint.py`, `scripts/mutation_success.py`,
     `scripts/probe_random_walk.py`, `scripts/probe_eat_choice.py`, `scripts/compare_runs.py` (nursery-by-nursery
     tables). Nurseries under today's defaults: `snapshots/ladder2` (and
     `ladder2-40k`); `snapshots/ladder` is pre-default-change.
1b. **Next (5zorro, 2026-11-05): make the sim CPU/GPU-agnostic.** Start from
   `openitems.md` Speed (profile, the 4-step path, AMD-on-Windows nuances) and
   keyed randomness (needed for batched worlds). Shape: one array-module seam
   (`xp` = NumPy or a GPU array library) instead of NumPy calls scattered
   through `sim/`; struct-of-arrays NPC state; actions as masks. Guards:
   `scripts/fingerprint.py` must stay identical on the NumPy backend, mass
   checks stay at ~1e-13, `tests/test_safety.py` stays green. Hardware: AMD
   RX 6800 XT (RDNA2, gfx1030), i7-10700K. Environment facts (2026-11-05): WSL
   has `/dev/dxg` (GPU paravirtualization) but no `/dev/kfd`; whether ROCm on
   WSL supports this RDNA2 card is unverified (check AMD's ROCm-on-WSL
   compatibility list before planning on it). Windows-native options don't
   depend on that. Plan: `docs/plan-gpu-backend.md`. **2026-11-05: G0 and G1
   done** (new tick rules + keyed randomness, one re-baseline; the M2 re-check
   gives the same verdicts within seed noise). **G2 done:** array engine
   (`sim/simulation.py` + `sim/population.py`) bit-identical to the per-NPC
   reference (`sim/reference.py`), 2.5-3x faster. **G3 done:** `Batch` runs many
   worlds in one set of arrays; sweeps and the ladder use it. 2D sweeps 2.5x
   faster (goal met); 4D sweeps memory-bound (one map per pass got them 34 -> 24 s).
   **float32 measured** (`Config.precision`, default float64): 4D sweeps 1.5x
   faster, M2 verdicts unchanged in all 6 rows, mass drifts ~2e-4 per 100k
   ticks; a "move what the receiver gained" fix cuts the map leak ~10,000x
   (scratch-tested). **2026-11-06, 5zorro said yes to both:** exact transfers in both
   engines (new fingerprints in the plan), float32 the default for sweeps and
   the ladder (`Config()` stays float64); M2 verdicts unchanged in all 6 rows;
   float32 drift ~5e-5 per 100k ticks, almost all the soil's float32 sum (the
   mod would need integer mass for exactness). Post-change nurseries:
   `snapshots/ladder-exact{,-twoeat}`. **Then (5zorro, 2026-11-06): G4 parked**
   (goal met without it), and his **rounding plug** built: float32 research runs
   post rounding to the median soil cell every 100 ticks and raise on a real
   leak (`Config.mass_plug_every`, `scripts/mass_drift.py`). Pre-compaction review
   (2026-11-06): snapshot NPC records validated at load; stale views check their
   world; known gaps listed in the plan ("Known gaps"). Next real work is back
   on M2 (its open decisions above), not speed. Post-G1 nurseries:
   `snapshots/ladder-g1`, `snapshots/ladder-g1-twoeat` (older folders are pre-G1). Talk to 5zorro before PyTorch
   (D4) or anything C++.
2. Known gaps carried from M1: body starvation is ~35% of collapses; births
   still trail top-ups in 2D (M3's job).
3. Other levers: a harsher scarcity nursery (half food gave a mild win); **seasons** as a config schedule (famine winters, mostly for
   consistency); play-world drift fixes (re-seed, lower mutation in play).
   **Research (2026-11-04):** `docs/research-tuning.md` lists tuning rules
   that map onto our knobs (mutations per genome, the 1/5 success rule, Pólya's
   random walks, smell reach per dimension, the marginal value theorem) and
   similar projects (Polyworld, The Bibites, EvoJAX). Three candidate slices.
4. Later (M5): the piety lifecycle (full until adulthood, then declines; share
   piety like a secret) as the path to answered prayers and shared secrets.
5. **5zorro's brainstorm (2026-11-03)** is in `openitems.md` (clock and day/night,
   occupations and wages, places with abilities, memory stack, sus and monsters,
   mutation schedule and brain size, immigrants). A proposed roadmap placement
   was offered on 2026-11-03; `docs/ROADMAP.md` is unchanged until 5zorro decides.

## Setup (Windows)
```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m pytest -q
.venv/Scripts/python scripts/run_headless.py --ticks 3000
```
In WSL, make a separate venv (`.venv/bin/python`); see `gotchas.md`.

## Where things are (examples to copy from)
| Need | Look at |
|---|---|
| Tick order (sense → think → act → metabolize) | `sim/simulation.py: step` |
| Every damage source | `sim/simulation.py: _metabolize`, `sim/deity.py: pray`; always via `NPC.take_damage` so the cause is recorded |
| Collapse causes, per-generation rates | `sim/stats.py: CAUSES, collapse_rate_by_generation`; printed by `run_headless.py: print_summary` |
| Nursery: evolve offline, start fresh worlds from the best brains | `sim/nursery.py`; commands in `scripts/run_headless.py` docstring; `sweep.py --variant brains_from=<snapshot>` |
| Food scent (sense and field) | `sim/world.py: step, scent_at`, `sim/simulation.py: sense` |
| Food zones, travel metrics, the shared-patches control (M2) | `sim/world.py: _make_capacity` (`Config.food_layout`), `zone_at`, `sim/npc.py: record_zone`, `sim/stats.py: record_life, travel_summary` |
| What counts as busy vs idle | `sim/simulation.py: _act` (`did`), `Config.busy_resets_idle` |
| Old snapshots keeping old rules | `sim/snapshot.py: LEGACY`, `FORMAT` |
| Brain size vs dimension (nurseries + play worlds, verdicts per goal) | `scripts/ladder.py` (`--report-only` re-reads the CSV) |
| A one-off diagnostic probe to copy | `scripts/probe_nutrients.py` |
| Comparing configs over many seeds | `scripts/sweep.py` (e.g. `--seeds 5 --ticks 10000 --variant metabolism_rate=0.008 --variant controller=scripted`) |
| Collapse vs death, the hall-of-fame top-up | `sim/simulation.py: _collapse, _die, _top_up` |
| Adding a tunable | `sim/config.py` (every number lives here) |
| Adding a stats counter | `sim/stats.py: COUNTERS`, then `run_headless.py: COLUMNS/HEADERS` |
| Moving mass without breaking the invariant | `sim/simulation.py: _give`, `sim/deity.py: step` |
| A non-brain controller | `sim/controllers.py: ScriptedController` |
| Test style, small configs | `tests/test_simulation.py: small()` |
| N-d helpers | `sim/world.py: neighbor, adjacent, wrapped_delta` |
| Safety rules, threat model, release checklist | `docs/SAFETY.md`, guard tests in `tests/test_safety.py` |

## Working rules (short version; the full list is in AGENT_CONVENTIONS.md)
- Mass is conserved; new mechanics move matter between pools.
- Stay N-dimensional; test new features at dims=4.
- No ML frameworks; never script or reward the emergent behaviors.
- All randomness keyed through `sim/keyed.py`; nothing depends on `sim.npcs` order.
- 5zorro pushes. Agents may commit locally, with no Co-Authored-By or AI attribution
  lines (a local commit-msg hook in `.git/hooks`, not tracked, rejects them for any AI tool).
