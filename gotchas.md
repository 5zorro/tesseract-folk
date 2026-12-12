# Gotchas

Traps that already bit us, by area. Add to this when something surprises you.

## Measuring evolution
- **`--until-stable` used to be satisfied by the population floor** (fixed in M1
  slice 3). The old check passed a population held at exactly `min_population`
  by top-ups (zero variance) as long as one stray birth occurred. Now
  `stability_problems()` rejects top-up-heavy windows and populations on the
  floor. Expect `--until-stable` to run to `--max-ticks` and report why until M3
  is solved; that's honest, not broken.
- **`ScriptedController` overrides don't survive the top-up.** Overrides are keyed
  by NPC id. Spawned and born NPCs get new ids and run their random or evolved
  brain, so a "scripted population" run is scripted only for the starting NPCs.
  Use `scripts/sweep.py --variant controller=scripted`, which re-covers every NPC
  each tick (`cover_with`).
- **One seed is an anecdote.** Collapse counts swing a lot between windows and
  seeds. Compare configs with `scripts/sweep.py` (5+ seeds).
- **Negative soil made food growth explode (found and fixed 2026-11-26).** When a
  world's soil runs to ~0 (here a 1D density world whose population died out
  and whose fast food, growth 0.08, soaked up nearly all mass), float32 rounding
  in growth's exact transfer leaves cells slightly negative. Growth then uses
  soil / (soil + 0.5) < 0, and `scale = min(1, soil / max(total, 1e-12))`
  divides by the 1e-12 clamp: negative x huge negative = huge positive growth,
  soil plunges (-14 in one tick) and the mass plug raises. Fixed: growth reads
  soil clamped at 0 in both engines (`sim/world.py` World.step, the array
  engine's world step); fingerprints unchanged. Status: fixed. Guarded by:
  `tests/test_soil_clamp.py` (fails on the old code). Found in: `predictions.md`, 2026-11-26,
  "density ladder queue: the growth ladder's crash".
- **No soil cell can absorb the rounding entry (found 2026-11-27, fixed 2026-11-28).** In the
  stink lever ladders, 18 of 480 tasks raised "RuntimeError: world N, tick T: no soil cell
  can absorb the rounding entry" (+2.7e-6 to +2.3e-5, once -2.4e-5), all at extreme stink
  (`stink_damage` 0.04-0.08 or `stink_decay` 0.0125-0.025) in the two smallest tiles of 1D-4D.
  Cause (measured 2026-11-28, 1D side 128, damage 0.08): the top-up floor pumps soil into
  poop. About 4 NPCs a tick die of stink, each replaced by a newcomer whose body comes from
  the soil; each body lies as poop for ~1 / `poop_decompose_rate` = 100 ticks, so the poop
  stock settles near deaths a tick x body / decompose rate (~410 predicted, 440 measured of
  ~470 mass) and the soil is ~0 everywhere (0.003 in all, largest cell 5e-5). Fix: when no
  soil cell can take the entry, the plug posts it to a poop cell (also world mass) and
  counts it (`stats.mass_plugs_poop`, sweep and density rows), so such worlds stay
  visible; it still raises if neither can. Fingerprints unchanged. The worlds themselves are a
  measuring-stick artifact: at extreme stink the floor, not the brains, sets what happens.
  Guarded by: `tests/test_precision.py` (`..._posts_to_the_poop`, `..._still_raises`).
  Found in: `predictions.md`, 2026-11-26, "idle-hunger and stink-decay ladders" (results,
  2026-11-27); cause in "the extreme-stink crash" (2026-11-28).
- **A step advances the tick first.** `step()` does `tick += 1` before the
  work rules and metabolism run, so tick 0 never runs: with `day_length` 20
  and `shift_length` 6, post 0's first-day shift is ticks 1-5 and tick 6 is
  pay day. Tests that count shift ticks after `run(n)` must count from 1
  (tests/test_zero_food.py guards it).
- **Race founders start at age 0 and take a post only at `adult_age` (300).** A race or probe shorter than ~300 ticks
  measures no work at all (attendance nan, no workers on shift); the race scripts default to 900-1,200 ticks. Status:
  known, guarded by each script's default `--ticks`. Found in: the G1a gym's first smoke (2026-11-30, `scripts/g1_gym.py`).
  The other end: by ~1,500 ticks (`old_age`) the founders die, so a race longer than that can end with none left, and
  `race_brains`' founders-only "collapses" then reads 0 (`founders_left` 0), not "no collapses". Check `founders_left`.
  Found in: relay item LW's measure at 1,800 ticks (2026-12-06, the private predictions log, "item LW", F).
- **Generation 0 is gone by the late window.** By halfway through a 10,000-tick
  run, every generation-0 NPC has died. So late-window comparisons start at g1–2,
  and a "-" in the g0 column there is expected, not a bug.
- **`sweep.py` uses every CPU core by default** (one process per run). Pass
  `--jobs N` if the machine needs to stay responsive.
- **Cause attribution favors big single hits.** A collapse is blamed on the cause
  with the most damage since the NPC was last at full health. One smiting
  (0.3) outweighs 14 ticks of starvation (0.02 each), so an NPC weakened by
  hunger and finished by a smiting counts as "smite". Read cause shares as
  "what finished them off", not as the only reason.
- **Per-generation collapse rates are confounded by time.** Generation 0 lives
  through the chaotic start of a run; later generations live later. Compare
  generations within the same time window (M1 plan, slice 2).
- **An exported brains-arm pool can be mostly clones, and a pool mean weights them (found 2026-12-10).**
  `o2_race_loop.py --export brains` writes the kept pool, and once the brains arm converges the same brain fills
  most of it (item BS's 16-unit run: 6 distinct brains of 20, one with 15 copies). Averaging a race over the pool's
  entries then scores the clone, and the pool's other brains breed differently and crowd their worlds (founders'
  collapses per entry tracked population, Spearman +0.7): with breeding on, the same two pools came out 19% one way
  on the first 8 entries and 15% the other way on all 20. Compare distinct brains (group identical weights), with
  breeding off (`reproduce_min_mass` out of reach), and pick a best brain on some seeds and score it on others.
  Status: guarded for item BS (`scripts/bs_distinct.py`); other pool comparisons still average entries. Found in: `predictions.md`,
  2026-12-10, "item BS", BS2-1b and BS2-1c'.
- **A gym's scenarios rank brains only while the brains differ more than the scenarios' noise (found 2026-12-10).**
  With 4 scenarios the task gym climbed while its brains were far apart (4D from 0: train vs held-out Spearman 0.5)
  and went flat once they were close (2D at once, 4D near 0.09: Spearman ~0, the training score's gain was luck);
  16 scenarios restored a climb of ~0.003 a generation in both. Read the Spearman before trusting a flat gym line.
  Status: partly guarded (both gyms' reports print it, `task_gym.selection_check`; hu4_gym's default is 16;
  task_gym's default stays 4 because TL3b's cited commands rely on it, so pass `--scenarios 16`). Found
  in: `predictions.md`, 2026-12-10, "item TL step TL3 (continued)", SB2 and B1.
- **Prey per cell isn't difficulty across dimensions: a strike reaches 1 + 2 x dims cells (found 2026-12-10).** The
  hunter's cell and its face neighbours (`world.adjacent`, not the diagonals): 5 in 2D, 9 in 4D, so the same creatures
  per cell put 1.8x more prey in a 4D hunter's reach, and 4D's hunger is a third of 2D's; the hunter gym's 4D steps all
  passed at once. (The first reading, 3^dims cells, 9 and 81, was wrong: read `creatures.strike` before counting.)
  Status: guarded (`hu4_gym.reach_cells`, its test strikes every cell). Found in: `predictions.md`, 2026-12-10,
  "item HU4" HU4-5 and HU4-6, then "item HU4 step HU4d" HU4-12..16.
- **The action queue makes moving prey hard for any hunter (found 2026-12-10).** The play world queues every action
  `reaction_queue` (3) ticks, and creature kind A moves every 3 ticks, so a strike lands where the prey was: in the
  hunter gym's 2D step 4 even a scripted hunter that knows every creature's position falls short of its upkeep, and
  passes it 4x with no queue (numbers: RELATIONSHIPS, the hunter-gym row). Judge a hunting gym against such an oracle
  (`scripts/hu4_probe.py`), not only against the upkeep. Status: open (plan-hunting
  HU4d; `scripts/hu4_probe.py` measures it). Found in: `predictions.md`, 2026-12-10, "item HU4 step HU4d", HU4-12..16.
- **`actions_off` changes a brain's shape (found 2026-12-10).** Turning an action off removes its output and its
  reaction-queue inputs, so a pool bred with the action no longer fits (`actions_off=mate`: 99 inputs vs 96, a
  broadcast error). To stop breeding in a measuring world, raise `reproduce_min_mass` instead. Status: not
  guarded. Found in: `predictions.md`, 2026-12-10, "item BS", BS2-1b.
- **Old snapshots resume with today's defaults for new config fields.**
  `Config.from_dict` fills missing keys with current defaults, so a snapshot
  saved before `smiting` existed resumes with smiting off. Resumes are
  identical only within one code version.
- **Per-generation tallies aren't saved in snapshots.** A `--load` run starts its
  `generation_lifetime` and `generation_collapses` from zero.
- **The stats window resets `npc.eaten`.** `diet_diversity` is per sampling window,
  not per lifetime.
- **A pressed `sandbox` costs nothing, so "tasks done" can be spam (found 2026-12-02).** A refused
  `sandbox` press (off the station, or no task open) has no cost, so a brain that presses it on most
  ticks near the post works whatever task opens under it: random founders did 17% of a world's tasks
  with ~1,800 refused presses and no learning at all, and G2a's best random-start pools ~230 refused
  presses per task done. A share of tasks done is not, by itself, skill at going to the open station.
  Status: guarded by an option (5zorro chose a cost, 2026-12-02): `Config.sandbox_effort` makes every press
  cost hunger, off by default; effects in `docs/plan-memory-reaction.md` MR3 "Option a: effort" and after. Guarded by: the
  race loop's jobs table prints refused presses beside tasks done (`scripts/o2_race_loop.py` `jobs`).
  Found in: `predictions.md`, 2026-12-01, "item G2a".
- **A refused `dig` idles, and a gym score that ignores it breeds dig spam (found 2026-12-09).** A dig on a
  cell with an open hole (or within a post's city radius) is refused and does nothing, so the tick counts as
  idle (`did` false): past `idle_grace_ticks` hunger runs `idle_hunger_multiplier` faster. Unlike a refused
  `sandbox` press (above) it isn't free, but a gym that scores only the share of poops buried doesn't see it:
  the potty gym's stage-2 brains pressed dig on their own hole on 43% of race ticks (refused digs 429 per 1,000
  NPC-ticks, the hand-built digger's 14) and 2D hunger collapses doubled. Score what the race world charges
  (refused digs per NPC-tick) beside the skill. Status: guarded in the potty gym (`scripts/pg_gym.py` stage 3
  counts refused digs; `scripts/pg_race_check.py` prints them per 1,000 NPC-ticks). Found in: `predictions.md`,
  2026-12-09, "item PG", CC1.
- **`poops` + `accidents` aren't every bowel emptying in worlds with posts (found 2026-12-10).** A worker
  whose bowel is urgent is walked to its post's outhouse and empties it there (`sim/work.py: toilet_visit`),
  counted only as `work_outhouse_poops`. Brains that rarely poop by choice lean on it: the clean potty brains'
  poop events looked a fifth of their hall's in 4D, but 82% of their emptyings were outhouse walks. Check the
  mass budget (metabolism_rate x body per NPC-tick, over emptyings, must stay under `bowel_capacity`) before
  reading a poop-event count. Status: guarded in `scripts/pg_race_check.py` (prints outhouse poops per 1,000
  NPC-ticks); `o2_race_loop.py`'s race rows still leave them out. Found in: `predictions.md`, 2026-12-10,
  "item PG step PG4", BM4 and OH4.
- **A brain's chosen action isn't the action taken (found 2026-12-06).** `Batch.decide_all` returns what
  the brains picked; `Batch.queued` then runs the reaction queue and, with posts, the fallback walk that
  overrides choices (`sim/simulation.py`, the tick's `self.queued(order, self.decide_all(order))`). A
  probe that counted moves from `decide_all` reported more blocked moves than moves (1,080 per 1,000 for
  one pool on walls). Count what was done after `queued`; count what a brain wants (e.g. "mate" choices)
  from `decide_all`, and say which. Also: blocked moves per NPC-tick compare pools that move at
  different rates. And the posts' fallback walk (`sim/work.py` `walk_action`, with `walk_to_shift`) can't see
  walls: it steps straight along the wrapped difference toward the post, so in walled worlds it makes most
  blocked moves (70-95% on one world per pool, the fresh review of 2026-12-06). Wall skill is blocked moves per
  move the brains chose, with the walk's moves left out (`runs/relay-E1/proxy/probe_brainmoves.py`).
  Status: noted, no guard in code for chosen vs taken. The walk goes around walls since 2026-12-08
  (`Config.walk_around_walls`, card E1-b option b; `docs/plan-sidescroller.md` rung 1), so it now makes
  few bumps; earlier walled results (T1c, E1, WL step 0) were measured with the straight walk.
  Found in: the private predictions log, 2026-12-06, "item E1 proxy search", checks C and D (probes in
  `runs/relay-E1/proxy/`).
- **With `sandbox_per_npc`, the per-post task records stay idle (found 2026-12-06).** Each worker's task lives
  in `sim.npc_tasks`; `sim.tasks` never opens one. Readers of the per-post records would silently see no task:
  `sandbox.chiming` and `sandbox.workable` now refuse such a world, but `scripts/g1_gym.py`,
  `scripts/g2_jobs_source.py` and `scripts/o5b_calibrate.py` read `sim.tasks` directly (the viewer reads each
  worker's own since 2026-12-08, `scripts/view.py` `worker_tasks`). Read
  `sandbox.task_of(sim, npc)` instead. Also, `sandbox_opened` counts one task per worker (~15x a shared post's),
  so a done/opened share from a per-NPC world isn't comparable with a shared-task world's. Status: guarded
  for the two helpers; the scripts are open items. Found in: the fresh review of O5s1, 2026-12-06 (relay
  `relay/review-leg-20261206-040418.md`).
- **A dead owner's task records linger until the next day's start (found 2026-12-10).** Per-NPC countdowns and
  count-ups are advanced only for living post holders and dropped once a day (`sim/sandbox.py` `step`), so a
  snapshot saved mid-day holds dead owners' open count-ups with targets in the past. The loader refused them
  ("count-up records have a target outside their window"), which crashed relay item TL's race loop after its
  nurseries trained. Fixed: the loader's past-target check applies only to living owners (`sandbox.check_owners`,
  after the NPCs load); a dead owner's record must still have an issued id and a target no older than the
  day's start, and the far-target guard (F2) covers every record. Status: fixed. Guarded by:
  `tests/test_sandbox.py` (`test_a_dead_owners_past_countup_survives_...`, fails on the old code). Found in:
  `predictions.md`, 2026-12-10, "item TL".
- **Every eat action but eat_pack eats the pack when the ground is bare (found 2026-12-06).** `eat`, `eat_need`
  and `eat_most` take "a bite from the ground, else from the inventory" (`sim/reference.py` `_eat`). In the
  zero-food worlds that is how brains eat their pay (eat_pack is almost never chosen: 0-2 a world), so a
  controller that overrides those actions starves its NPCs (`scripts/o5s_test.py`'s first script: 8.4
  collapses per 1,000, nearly all body_starve, vs the brains' 1.0). `scripts/o5b_calibrate.py`'s `KEEP`
  comment says the brains pick them "as a way to stand still": wrong; its scripted founders lost those bites
  only while a task was open. Status: guarded in `o5s_test.py` (the script eats for itself); o5b_calibrate is
  an open item. Found in: the private predictions log, "item O5s step 3", S0-S2.

- **Hunting worlds' stats windows hold lists (found 2026-12-08).** `sim.stats.history` entries carry
  `kills_by_kind` (one count per creature kind) and `creatures` as lists, so a script that sums every key
  over the windows raises "unsupported operand ... 'int' and 'list'". Sum those elementwise; take the kind
  count from `creatures.kinds(cfg)`, since a run shorter than `log_every` has no window at all. Status:
  guarded in `scripts/hu2_ladder.py`. Found in: relay item HU2L's first timing run.

- **The prayer gym's best case maximises prayer, not survival (found 2026-12-11).** `scripts/pr_gym.py: PrayerScript` worships whenever piety is low and walks to every secret it learns, overriding the brain's foraging, so its collapses rise with denser secrets (the 2D forager hall: 0.71 per 1,000 NPC-ticks alone, 2.8-4.3 under the script over 1,200 ticks) and say nothing about whether prayer can pay. Use it as the ceiling for claims, never for collapses. Status: by design (it is the claims ceiling); a survival-aware best case is still open: `--hungry` gates on satiation and is open ~90% of the time (PR3-6); `--hungry-nutrient` gates on true hunger and, with the claim-specific eat rule, sits at its floor for a crowd and below it for a lone pray-er; `--bank` still loses (`docs/RELATIONSHIPS.md` "Prayer"). Guarded by: none. Found in: `predictions.md` item PR, PR3-3 to PR3-5.
- **A best case's helper rule can carry the whole cost (found 2026-12-11).** The prayer gym's script once ate any cell holding half a secret's food, which fired on ordinary food on 77% of NPC-ticks: it over-fed the script and, with it, gave most of step 3a's "shrine stink" cost (world rate, 2 shrines: stink collapses 1.63 per 1,000 under the old rule, 0.12 once eating was limited to the NPC's own claim; the script's cost against its floor 4.09x -> 1.24x). When a scripted best case loses to its floor, ablate each of its rules (or count where each fires) before reading the loss as the mechanic's. Status: fixed (`PrayerScript._eat_claim`, leg-20261211-100402); every PR3 result before that leg carried it. Guarded by: `tests/test_pr_gym.py: test_script_eats_only_its_own_claim`. Found in: `predictions.md` item PR, PR3-28 to PR3-30 (the fresh review of leg-20261211-090403 measured the 77%).
- **Collapse causes compete: a collapse refeeds (found 2026-12-11).** `sim/simulation.py: _collapse` tops every
  nutrient up to `collapse_nutrient_floor` (0.4), so an NPC knocked down by one cause (stink) is refed and stops
  counting toward another (hunger). Per-cause collapse counts aren't independent: a policy that adds stink collapses
  can look like it "halves hunger collapses" while feeding no one (the prayer gym's cheap cycle at 2 shrines: hunger
  11.5 -> 6.0 per 1,000 beside stink 0.02 -> 11.0; with 32 shrines, stink ~0, hunger rose to 13.2). Judge a policy on
  total collapses; read causes only to find where the cost is. Status: by design. Guarded by: `scripts/pr_gym.py`
  reports `hunger_k` and `stink_k` beside `collapses_k`. Found in: `predictions.md` item PR, PR3-19 to PR3-20.
- **Every prayer restarts the prayer cooldown, answered or not (found 2026-12-11).** `sim/deity.py: pray` sets
  `last_prayer` before it checks eligibility, so a brain that prays during the cooldown pushes its next answer back:
  spam keeps prayers from being answered even with piety full and smiting off. The prayer gym's best case on the 2D
  forager hall (the script deciding only when it has something to do) got 4.9 guided claims per 1,000 NPC-ticks
  against 4D's 20.9, because that hall spams (64 ignored prayers per 1,000 vs 9). Count ignored prayers beside any
  prayer score. Status: by design (the docstring says "including spamming during the cooldown"). Guarded by:
  `scripts/pr_gym.py` reports ignored prayers. Found in: `predictions.md` item PR, PR1-14.

- **`o2_race.fit` appends missing inputs, so a pool from a world without the chime is seated wrongly in a chime world
  that also has the filler or the count-up (found 2026-12-11).** The sandbox groups go task, chime, buffer, filler,
  count-up (`sandbox.layout`); widening appends at the end, so the old filler and count-up weights land on the chime
  and buffer senses. `g1_gym.versions` caught it with its empty-chime assert; `scripts/view.py` would not.
  Status: fixed for the task gym (`o2_race.insert_sandbox_groups`, `task_gym.fit_pool`); the viewer and `fit` itself
  unchanged (openitems). Guarded by: `tests/test_task_gym.py` (the columns move with their groups, 2D and 4D).
  Found in: predictions.md, item G3 rerun, G3N-5.
- **A worker's tasks done "at a station" can't be read from a record closing early (found 2026-12-11).** A task
  record closes the same way when done, at a shift's end and (one tick later) when expired; a probe that counted
  early closes as done put 90 tasks at the far station where a gym that also checks the owner's owed tally found
  ~1% (and a first version of that gym, reading the owner's owed tally, missed dones on meal-break ticks, where the pay
  clears the tally before the press: 0.15%). Status: noted. Guarded by: `task_gym.StationTally` checks each tick against the engine's `sandbox_done`
  counter (`station_miscount`). Found in: predictions.md, DG-1b and DG-2.
- **In TL's world workers don't walk back to their area (found 2026-12-11).** With `walk_to_shift=false` nothing
  walks them in, and on shift they stand outside the area on ~58% of ticks (2D; 4D ~59%) while their tasks already
  open; the scripted walk alone cuts it to 0.23, fixing the post (`post_moves=false`) alone leaves 0.58. A score on
  work at a far station there sees no difference between brains (Spearman -0.03); with the walk scripted, the post
  fixed and no far pain it ranks them (0.81). Before blaming the brains for not reaching a station, read where they
  stand, and change one rule at a time to name the cause (the first reading blamed the moved post; the fresh review
  found it). Status: noted. Guarded by: none (a probe, `runs/relay-G3/occupancy_probe.py`, local). Found in:
  predictions.md (local), "Check (ii)", OC-1, OC-2, G3D-3, R-2.
- **"Hide the cue" hides more than the direction:** `sandbox_chime_cue=0` zeroes all three task senses (open, time
  left, direction), so a drop at cue 0 shows a brain reacts to an open task, not that it follows the direction. Count
  steps that close on the open station minus steps that open from it, per station, to tell aim from wandering
  (a closing rate alone rises with any extra walking), and leave out the steps the engine's scripted walk made
  (`npc.walking` after the step): they close every time and once made a wandering pool look aimed
  (`runs/relay-G3/heading_probe.py`, local). Status: noted. Found in: predictions.md (local) G3D-6 to G3D-9, R-1.
- **Founders take a post only at `adult_age` (300 ticks):** a smoke run of a posts world shorter than that opens no
  per-NPC task at all (per-post tasks still open, with no one to work them). Found in: G3r-2's smoke, 2026-12-11.

## Time and aging
- **Collapses add `collapse_age_penalty` of age** (300 since 2026-11-02, 600 in
  the nursery). A few collapses can use up most of the 1,500 years before
  `old_age`, so many "deaths" are collapse-accelerated aging, not real old age.
  (Under the old rules, 150 per collapse and ~2 collapses per 250 ticks, NPCs
  hit `old_age` in roughly 700 ticks.)
- `age` only advances while `clock.aging_active` is true. Headless runs default to
  `player_active=True`, so they age normally. `lifetime` always advances.

## Environment
- **Editing docs by script: replace exact anchors, never slice to a marker.** A
  script that rebuilt `handoff.md` as `head + new text` (without the old tail)
  silently cut its Setup, table and rules sections (commit b6101ad; restored in
  3d0c8af). Assert each anchor occurs once, and diff before committing.
- **Bash heredocs can fail on Python with quotes or backslashes** ("unexpected
  EOF"). Write the script to the scratchpad with the Write tool and run it.
- **The AI-LLM's edit tools turn a JSON-style backslash-u escape into the character it names**
  (found 2026-12-05, relay item N1): typed into a file, an escape for an emoji came out as the
  emoji itself, so the native core's tests silently had no escapes or surrogate pairs. Status:
  open. Guarded by: building such strings from parts (`chr(92) + 'u' + ...`, as in
  `core/tools/make_vectors.py`'s `ESCAPES`) and checking the bytes with `od -c`. Found in:
  the N1 review (the README's "Review against the expert's checklist").
- **Python's `write_text` on Windows writes CRLF**, and WSL's bash then rejects a shell script
  ("set: pipefail: invalid option name"). Status: guarded. Guarded by: `.gitattributes`
  `*.sh text eol=lf` for checkouts; for scripts edited in place, `sed -i 's/\r$//'` or
  `write_text(..., newline="\n")`. Found in: relay item N1, 2026-12-05.
- A venv doesn't survive being moved: its `Scripts/*.exe` launchers hard-code
  the old path. After moving the folder, delete `.venv` and recreate it.
- Commit identity: the repo's own `.git/config` pins `user.name`/`user.email`
  to the GitHub noreply identity (2026-11-05), so Windows and WSL git both
  commit as 5zorro. WSL's global git identity is personal: never remove the
  repo-local setting, and set it in any new clone.
- `.venv/` is created on the Windows side (`.venv/Scripts/python`). A WSL shell
  needs its own venv: use `.venv-wsl/` (gitignored), not `.venv/`.
- Line endings: Windows git has `core.autocrlf=true`, WSL git has nothing.
  `.gitattributes` (`* text=auto`) keeps both seeing a clean tree on the same
  checkout; keep it.
- An agent's shell here may be Windows (the desktop app's Bash is Git Bash, and
  plain `python` is Windows Python without pytest: use `.venv/Scripts/python`).
  To run in WSL from it: `wsl.exe -e sh -c 'cd "/mnt/c/Users/.../tesseract-folk" && ...'`.
- The local `commit-msg` hook (`.git/hooks`, untracked) rejects attribution
  lines from any AI tool. It can also reject a harmless message such as "fix
  made by moving the cursor" ("made by ... cursor"); reword it, never
  `--no-verify`. A reinstallable copy lives outside the repo.

## Nursery
- **Probe scripts were throwaway.** The deadlier-collapse, pretraining and seasons
  probes (2026-11-02) ran from a temp folder that's gone now. Their results and
  methods are in the M1 plan. Rebuild them with `sweep.py` features, not from memory.
- **Gentle worlds slowly lose the nursery's advantage.** Generations born under
  the play rules get worse (1.9 → 2.4 → 3.5 collapses per 1,000 NPC-ticks with
  nursery-2), because weak selection lets mutations pile up. Compare whole-run
  rates or early windows when judging a brain pool, not just the late window.
- **Generation numbers carry over** from the pool, so a seeded world starts at
  generation ~5–10, and its g0 column is empty. That's expected.
- **Brain shapes must match:** `dims`, `n_food_types`, `n_nutrients`,
  `hidden_units` and `memory_units` must equal the nursery's, or `seed_brains`
  refuses. A 2D nursery can't seed a 4D world.
- **Pools saved before food scent need `--set food_scent=false`** (nursery-1/2):
  scent adds brain inputs, so `seed_brains` refuses them otherwise. Old
  snapshots `--load` fine: format 1 loads with scent off automatically.
- **In 4D at size 10, default patches cover everything.** Radius 4 reaches every
  cell, so every food grows everywhere and foraging is trivial. Use
  `--set food_patch_radius=2.0` for 4D runs (about half the map per food, like 2D).
- **"Patches" cover most of the map.** With `food_patch_radius=4`, Gaussian tails
  reach ~8 cells, so each food type can hold a full bite on 44–71% of the map,
  even with no thin layer. "Standing on food" checks pass almost everywhere.
- **Results before 2026-11-02 used older rules:** eating counted as idle (2.5×
  hunger while eating), a thin food layer grew everywhere, hunger was faster
  (`nutrient_decay` 0.004) and collapses cheaper (`collapse_age_penalty` 150).
  Don't compare numbers across those changes; the plan's tables say which rules
  each used. Old snapshots
  still resume that way (`snapshot.py: LEGACY`, `food_baseline_fraction` saved
  in their config).
- **A new sense shows nothing from scratch.** Gentle worlds barely select, so a
  sense only pays off after nursery training. Judge senses through the nursery.
- **Pool fitness comes from the nursery's rules.** The hall of fame starts with
  fitness scores earned under harsh rules, so new deaths in a gentle world
  must beat those numbers to get in.
- **A control world changes more than the one thing.** `food_layout=shared`
  also cuts the number of zones from 9 to 3 and crowds NPCs into stink. Always
  run scratch brains in both worlds too: if scratch shows the same gap, it's
  geometry, not learning (M2 slice 3).
- **Bite-based travel metrics inherit the eat instinct.** `eat` picks the food
  that fixes the NPC's deficit, so anything recorded at a bite (zone switches,
  "did it reach the needed food") looks diet-directed even for brains that
  know nothing of diet; the scripted forager scores highest. Measure moves, not
  bites, and compare with scratch brains (M2 slice 3b).
- **Random walks aren't neutral toward targets.** A random step drifts away
  from near targets faster than from far ones, so "moved toward the far,
  needed food" scores positive by chance. Always subtract the random-step null
  (`approach_null`, M2 slice 3c), and treat "scratch" brains as partly
  evolved, not blank. On a lattice the null is far from 0.5: a random move goes
  closer with chance n / 2d (n the axes the offset is non-zero on; an axis offset
  by exactly half an even world counts twice), 1 in 8 in 4D for a target straight
  along an axis, so a "toward minus away" score pays
  standing still (prayer gym, `predictions.md` PR1-28; `pr_gym.py --score excess`
  subtracts the chance per move; its first version missed the half-world case and
  paid a random walk +0.05 a move in 4D, fresh review F1).
- **Brains trained on a torus have a dead move direction (found 2026-12-11).** On a wrapped world a
  one-way walker still reaches every cell, so (model) selection never punishes it; most pools trained without
  walls have an axis like that, in 2D, 3D and 4D. Put such a pool in a world with a border and it piles up
  against the wall on its drift side, poops there, and the stink does the damage (numbers: RELATIONSHIPS
  "Walls"). Measure a pool's moves per direction (`runs/relay-WL/probe_drift.py`, local; the measure is chosen
  actions per direction) before reading a walled result as a wall skill; in 2D and 3D start walled work from
  wall-trained pools (4D rooms training didn't remove the drift). Related: a wall cell holds no stink and the
  stink sense reads that 0, so the wall side always looks clean (not the cause here: making the gradient reflect
  raised the cost, unexplained). Status: open (no rule
  change; ideas in openitems). Guarded by: nothing in code. Found in: relay item WL, plan-sidescroller rung 1
  "WL, card WL-a's probes"; predictions.md WL-8 to WL-12.
- **Matching cell counts across dimensions shrinks the world.** ~1,000 cells is
  32 wide in 2D but 10 in 3D and 6 in 4D, so every food is a few steps away and
  diet needs no travel. Match distances between foods too, not just coverage
  (M2 slice 3d). Bigger brains also evolve slower: 16 hidden units was never
  better than 4.
- **Crumbs are everywhere, and `eat` takes them.** Gaussian patches never reach
  zero, so almost every cell grows a crumb. `eat` takes ground food before
  carried food (so carried food is never eaten while any crumb is underfoot),
  and it picks food by need per unit, ignoring amount. In higher dimensions most
  of a patch is thin edge, so bites shrink (4D: 7% of a full bite). Check bite
  sizes (`scripts/probe_supply.py`) before blaming brains.
- **`mutation_rate` is per weight, so bigger brains get more mutations per
  birth** (~52 at 8 hidden units, ~102 at 16, ~200 at 32). Comparing brain
  sizes at one rate also changes how disruptive each birth is
  (`docs/research-tuning.md`). Use `mutations_per_birth` to hold it fixed; and
  don't go by the textbook 1 per child: it loses here (plan-m2 slice R1).
- **Runs before 2026-11-04's default change aren't comparable to later ones.**
  Mutation became lineage-adaptive at 30 per child; earlier CSVs and
  `snapshots/ladder` nurseries used ~52-102 per weight. Compare against the
  new baselines (`runs/2026-11-04-defaults-*.csv`, `snapshots/ladder2`).
- **1D's ladder world is too big to compare.** Matched on cell count (1,024
  cells), its shortest trip between foods is 82 steps and a random walk takes
  ~10,000, so it fails for world size, not brain size (plan-m2 slice R6). A 1D
  world matched on trip time would be needed before judging 1D brains.
- **One life is a noisy score.** A brain picked for a perfect life (no
  collapses) has near-clones that are barely better than average (plan-m2
  slice R3). Judge brains over several lives or lineages, and don't read much
  into "child beat parent".
- **Smell isn't weak in 4D, whatever the decay length says.** NPCs sense the
  scent difference relative to its sum, so even a faint smell points the right
  way (92-100% in 2D-4D, `scripts/probe_scent.py`). Don't "fix" reach unless
  senses get noise or a threshold.
- **Speed refactors must keep the hashes.** Run `scripts/fingerprint.py` before
  and after; they must match. Since G1 (2026-11-05) draws are keyed, so an
  extra draw no longer shifts the others, but a changed key does (a different
  id, tick or purpose). New purposes go at the end of `sim/keyed.py`'s list;
  never renumber one.
- **Sweeps and the ladder run in float32; `Config()` is float64** (2026-11-06,
  `RESEARCH_DEFAULTS` in `scripts/sweep.py`). A run started by hand with
  `Simulation(Config())`, the tests and the reference engine are float64, so
  they won't match a sweep's numbers bit for bit; `--set precision=float64`
  makes a sweep match. Old nursery folders (float64) aren't reused by the
  ladder now; retrain into a new `--out`. Mass in float32 is good to ~1e-6
  (tests use `rel=1e-5`), not 1e-13.
- **The rounding plug can hide nothing big, but it does move mass.** With
  `mass_plug_every` on (sweeps), soil gets ~1e-9 of the mass posted now and
  then; a difference above `mass_plug_max` raises "conservation bug". Changing
  mass by hand between ticks (`sim.npcs = ...`, writing world arrays plus
  `world_changed()`) restarts the ledger; writing arrays without
  `world_changed()` and then stepping is exactly the bug it reports.
- **A world's arrays are views into its batch (G3).** Write them in place
  (`sim.world.food[...] = x`), never rebind (`sim.world.food = x` detaches
  the world from the engine), then call `sim.world_changed()`. Stepping any
  Simulation in a batch steps all of them. Worlds in a batch must share
  `STRUCTURAL` settings and the tick.
- **4D speed is memory-bound now, not Python-bound** (G3). More processes don't
  help 4D sweeps much; the world step's 4D maps share the memory bus. Measure
  with the whole machine loaded, not one process.
- **Don't keep `sim.npcs` entries across ticks.** They're views into array
  slots, and a dead NPC's slot is reused; a stale view raises `LookupError`
  rather than read the newcomer. Keep ids. `sim.npcs` is rebuilt (by id) on
  every access, so `sim.npcs.pop()` or `.reverse()` changes nothing: set
  `npc.alive = False`, or assign `sim.npcs = [...]`.
- **Hooks on per-NPC methods only fire in the reference engine.** The array
  engine never calls `_decide`/`_act` per NPC; a probe that wraps them must
  build `sim.reference.ReferenceSimulation` (same results, slower).
- **The engines test is bit-exact, and that depends on the math library.**
  Batched `np.matmul` equals per-NPC `@` with this machine's NumPy/OpenBLAS.
  If `tests/test_engines.py` fails on another machine with only last-bit
  differences, that's why; check with a tolerance before suspecting the rules.
- **Nothing may depend on the order of `sim.npcs`.** Arrays (G2 of the GPU
  plan) won't keep it. Choices among neighbors sort by id; every phase of a
  tick goes in the keyed priority order. `tests/test_tick_rules.py` reverses
  the list every tick and expects the same run.
- **Snapshots from before G1 (format < 4) don't resume** (other tick rules);
  `--brains-from` still takes their brains. Old nursery folders under
  `snapshots/` are pre-G1: retrain into a new `--out` (ladder.py refuses to
  reuse them).

## Research runs (2026-11-06)
- **`runs/` is gitignored, on purpose (5zorro, 2026-11-06: no published CSVs).**
  Plan tables quote `runs/*.csv`, but the CSVs live only on the machine that
  made them. The tables in the plan are the durable record; to check one, rerun
  the named script (keyed randomness reproduces the CSV).
- **Most snapshot folders named in older plan and handoff entries are gone.**
  On 2026-11-06 only the snapshots that pass M2 under the current rules were
  kept (2D/3D `ladder3`, `sizes`, `outputs`, `ramp-e1.0-f30`; 4D since
  2026-11-08: `arena-fixed`, plan-m2 R15). Rebuild any other folder with the
  command next to it.
- **Editing a script while a background run uses it can crash the run.** On
  Windows, worker processes re-import the script when a pool starts, so a
  half-edited file reaches them mid-run. Finish edits (and `py_compile`) before
  a run reaches its next pool, or copy the script for long runs. The same re-import means a module
  global set in `main()` never reaches the workers (they see its import-time value): pass such a
  setting through each task's arguments (`runs/relay-LW/measure.py --label-owners`, 2026-12-11).
- **`o2_race_loop.py --export` works only with `--report-only`** (2026-12-06, item E1). Run alone with
  `--csv` and `--export`, it checks the settings first and stops with "was made with other settings; use
  another --csv", which reads like a clash with the run. Use
  `--report-only --csv <run's json> --export brains <folder>`.
- **A pool that breeds more crowds its own measuring worlds** (2026-12-06, item E1). In zero-food clonal
  worlds, collapses per 1,000 NPC-ticks rise with population (no walls: Spearman +0.78 over 120 worlds),
  so pools that breed differently aren't comparable on that rate. `t1_walls.py` also reports the
  founders' own rate; compare pools on that.
- **Change a rule mid-run with `Simulation.set_rule`,** not `sim.cfg.x = ...`:
  the array engine reads most rules from `batch.par`, which only `set_rule`
  updates (the reference reads `cfg`).
- **A new sense goes into three places:** `Simulation.sensor_size`,
  `ReferenceSimulation.sensor_size` (its own copy) and `sense_layout`, plus both
  engines' sense code. `tests/test_senses.py` checks the counts match.
- **A new sense moves the founders' start cells (found 2026-12-10).** Each founder's keyed INIT stream draws
  its random brain first, then its start cell (`Simulation.__init__`'s populate loop), so a world with more
  inputs (e.g. `wall_sight` on) puts every founder somewhere else, even when the brains are then replaced by a
  pool's (clonal worlds, `seed_brains`). Two arms that differ only in a sense are not paired on start cells:
  a zero-weight pool reads differently from tick 0. Compare such arms over seeds, with the zero-weight pool as
  the noise floor. Status: noted, no guard (changing the draw order would re-baseline the fingerprints).
  Found in: the private predictions log, 2026-12-10, "item WS step WS2", WS2-0.
- **`ladder.py --set` applies to play worlds too,** so a rule tested that way
  also changes scratch (crossover top-ups raised scratch collapses ~0.3).
  Compare nursery rows against their own scratch, or set nursery-only rules
  in the nursery config.
- **Fixed-rules nurseries are almost all top-ups:** 28-30 of the 30 NPCs at
  the end, 0-3 births, in 3D and 4D. Selection there is the ranked hall of
  fame, not breeding; a sense that only matters for breeding can't show there.
- **Do-nothing outputs are cheap to learn away** (one bias), so they don't
  price a real action. `extra_stay_actions` changes the scratch baseline (more
  idling) more than it slows learning.
- **The rounding plug needs soil to post into:** after a population boom most
  soil cells are empty; it now posts to the median of the cells that can absorb
  the entry (a negative entry in an empty cell broke growth's soil / (soil + k)).
- **4D nurseries peak, then decay** (50-200k ticks; plan-m2 R10), so "train
  longer" isn't free: score checkpoints (`scripts/long_nursery.py`) instead of one
  end point, and expect a single nursery's curve to wander +-0.3 between them.
- **Run Python from the venv:** `.venv\Scripts\python.exe` (`python` on PATH is a
  system Python without pytest).
- **A checkpoint's own NPCs don't show a nursery's quality.** The collapse rate of
  the ~30 NPCs alive at a checkpoint is too noisy (it looked flat while fresh
  worlds from the same checkpoints decayed). Score fresh worlds from it.
- **Freezing the hall of fame stops evolution too** (`hall_of_fame_frozen`):
  top-ups copy the frozen entries, so generations and weights barely move. It
  can't tell hall-of-fame churn from weight drift.
- **Trials spend top-ups.** With `hall_of_fame_trials=2`, about 2 of every 3
  top-ups are exact clones under test, so mutated copies (the search) run at a
  third of the rate. Clones spawn only at top-ups: a world above its floor
  doesn't test candidates, and waiting ones expire oldest first past
  `trials.limit` (4 x hall_of_fame_size; stat `trial_expired`).
- **`sim/trials.py` is shared by both engines,** so `tests/test_engines.py` can't
  catch a bug inside it; `tests/test_trials.py` is its only check.
- **Births are the line, not extinction:** top-ups keep every world at its floor,
  so nothing dies out. Today's 1x hunger is already past 3D's and 4D's fertile
  range (plan-m2 R11), so 3D and 4D nursery selection is top-ups only.
- **Editing `sim/` during a background pool run** is safe only once every worker
  has spawned (they import at spawn); a pool the script opens later (e.g. its
  play phase) imports the edited code.

- **Raced hall-of-fame entries (`raced`, `scripts/arena.py` arm `persist`) are
  pinned only inside the nursery that raced them.** They rank first, take no
  credit from copies' lives and dodge the 5-copies floor, so their record is
  frozen at the race's. A world started from that snapshot (`brains_from`,
  `seed_brains`) drops the mark and treats them as ordinary entries; until the
  review of 2026-11-08 it didn't, and every seeded world kept them pinned
  forever. A loaded mark must be 1 (a shared snapshot can't set a bigger one).
  Their merit is in race units (collapses in the 1x-hunger test worlds vs the
  field), not the nursery's (vs the population): top-up tournaments compare
  the two as if they were one scale. Not yet measured whether that matters.
- **Research scripts reuse finished runs by file name.** `hunger_search.py`
  names runs by dims, hunger keys, brain size (`-u<N>`, other than 16) and
  level; `variation_ladder.py` checks rounds, round length, nursery seeds and
  scored rounds against the cell's CSV and tags a non-default `--hunger`;
  `arena.py --start-round` refuses a `--dims`, `--hidden` or `--breed` that
  differs from the checkpoint's. Anything else that differs (e.g. `ladder.py`
  defaults changed between runs) is still reused silently: delete the CSV.
- **10,000-tick play worlds can't see a boom-and-crash.** M2's ladders and the
  arena score 10k ticks; a births-arm 4D world hits the cap at 2k and starves
  to the floor by 15k as its food cores lose their soil (plan-m3 S3). Judge
  population claims with `scripts/m3_ladder.py` (30k ticks, second half).
- **Soil diffusion is on since 2026-11-08 (`soil_diffusion` 0.1).** Before it,
  rich patch cores lost their soil (eaten there, pooped everywhere): food
  stopped regrowing there within ~3k ticks in breeding worlds and over ~30k in
  scratch ones (plan-m3 S3, S3b). Every M2 number and M3's S1-S3 were measured
  that way. Snapshots without the field resume with 0 (LEGACY); worlds seeded
  from them get 0.1. Ladder nurseries from before count as other settings.
- **Result names carry physics changed since older runs** (review
  2026-11-09): `hunger_search` and `variation_ladder` file names end in
  `-soil0.1` (`ladder.physics_tag()`), `m3_ladder` settings record it, and
  `arena.py --start-round` refuses a checkpoint bred under soil mining. Files
  without the tag are from before 2026-11-08. A future default change goes
  into `ladder.PHYSICS` the same way.
- **`trace_soil.py --variant default`** means today's rules (soil 0.1); soil
  mining is `soil_diffusion=0`. Its S3b table's "off" row predates the default.
- **Cap-2,000 worlds are slow:** a 4D world of ~1,500 NPCs is ~10x a floor
  world per tick (the 4D capacity scan took 67 of its 73 minutes).
- **NPC ids repeat across the worlds of a batch.** Each world numbers its NPCs
  from 0, so anything that tracks NPCs over time in a batched run must key on
  (world, id) (`probe_memory.npc_keys`). Keying on id alone interleaved worlds
  and faked a 2-tick memory clock (MR0, 2026-11-10).
- **Each net has its own mutation budget (since 2026-11-11).** The forager
  and the memory net each get `mutations_per_birth` expected mutated weights
  per child (`Brain.own_params`, `memory_rate`); the child's `mutations`
  counts both. MR2 (2026-11-10) ran before this, with one shared budget
  (4D forager ~20 instead of 30).
- **New senses go last, in order: queue, then memory slots, then work (O1).** Warm starts
  (`seed_brains`) widen old brains by appending zero-weight inputs, which only
  works because these groups are at the end. A future sense group that old
  brains should keep using must go after them.
- **A new action is new inputs too (found and fixed 2026-11-27).** With a reaction queue, the
  queue sense is one block of n_actions one-hots per slot, so a new action (`dig`) adds one
  input per slot in the middle of the sense vector, not at the end: rung B's brains had 99
  inputs, the compost world 102. `nursery.add_new_outputs` inserts those columns at zero
  weight and must run before `Brain.widen` (widening first shifted every later input; the
  first potty run's round-0 race went through that path in `o2_race.fit`). Status: fixed.
  Guarded by: `tests/test_compost.py` (every warm-start path, with posts and memory slots).
  Found in: `predictions.md`, 2026-11-27, "potty training" (first launch) and the fresh
  review the same day.
- **Memory "follow" needs a blind baseline.** Remembered food cells are food
  patches NPCs walk to by scent anyway; untrained memory already "follows"
  above chance in 4D (+0.03). Compare against the same brains with slot
  senses zeroed (`mr2_experiment.slots_blind`).
- **Controllers now keep the brain running** (MR1): an NPC under a
  controller updates its recurrent memory and memory net every tick, and a
  controller may return None to let the brain decide.
- **The occupations fallback walk overrides controllers** (O1). A worker on
  the walk resolves a step toward its post whatever its brain or controller
  chose, and its reaction queue is held at "stay". A controller that wants
  control back must clear `npc.walking` (and expect the next lateness check).
- **Work counters count events, not workers.** `work_late` includes adults
  assigned mid-shift; a worker that wanders off after being walked in is
  counted again as `work_left` (untrained brains do this constantly).

- **Standing at a post is idling (O2 smoke, 2026-11-19).** After
  `idle_grace_ticks` of not moving, hunger runs `idle_hunger_multiplier`
  (2.5x) faster, so a worker that stays put at its post burns food faster
  than one that wanders. Fixed the same day (5zorro): a worker within reach
  of its post on shift is busy (`work.tend` resets `idle_streak`). Foragers
  still pay idle hunger off shift.
- **Poop piles up wherever NPCs gather** (O2 stink probe): 11-167x the
  world's density near workplaces, and stink there caused most collapses
  until outhouses. Any new gathering place (markets, shrines) will do the
  same.
- **Food eaten in one lump is mostly wasted:** satiation hits 1.0 after ~3
  bites of a type and recovers 0.01 a tick, so a 2.0 meal at once adds only
  ~0.32 per nutrient; spread out, the same food feeds ~1.7x as much. Any
  bulk feeding (wages, gifts, caches) should be spread over time.
