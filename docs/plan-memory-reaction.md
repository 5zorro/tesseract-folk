# Plan: reaction queue and memory net (MR)

Status: **in progress**; where each step stands is the Status table at the end (its one home).
What is built (the reaction queue, memory slots and the memory net, the chime rules) is in
`docs/ARCHITECTURE.md` §3-4; what was measured (MR0-MR2, the chime gyms G1-G3) is in
`docs/RELATIONSHIPS.md` "Brain". The finished slices, with their runs and predictions, were
removed on 2026-12-09: `git show 75554f6:docs/plan-memory-reaction.md` (`docs/RELATIONSHIPS.md`,
"Archived plans").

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
from memory). The single-brain version was to be the comparison (MR4, superseded by plan-occupations O3).

A research plan, not a milestone. It feeds M4 (trade needs memories of where
and who) and the game layer (the queue is where the LLM pawn or an
occupation takes over; see "The AI-model pawn").

## Open work

### MR3, the chime in a one-task-per-worker world (queued: relay item G3; card G3-a decided 2026-12-09)
No brain has used the chime, with learned memory or a scripted buffer, with free or costly
presses. Two causes were left (model, untested): about 15 workers shared each post's one task, so
following the chime paid one worker in 15; and once the cue fades the buffer names the station
but not its direction. Per-NPC tasks now exist (`sandbox_per_npc`), which removes the first. The
next test the relay proposes is the chime in that world (card G3-a).
- **The rerun's design (relay leg-20261211-140407; the AI-LLM's, vetoable).** G3's loop as it ran
  (`runs/relay-G3/commands.txt`, "loop": from `snapshots/g2a-effort05-best-2d`, cue 1 -> 0, hunger x0.3 -> x0.6,
  mutations 120 -> 30, 6 rounds, `sandbox_effort=0.5`, chime delay 2, buffer 12) with `sandbox_per_npc=true` added,
  out `snapshots/g3n-buffer-2d`, ~2 h at `--jobs 14` (an estimate: G3's own loop took 2 h alone). The engine already chimes each NPC's own task
  (`sandbox._chiming` on its record), but `scripts/g1_gym.py` reads per-post chimes (`sandbox.chiming`, which
  raises with `sandbox_per_npc`): the gym's chime events become per NPC (its own record's chime; hit = standing on
  its own named station), built under carry-on rule R3, the per-post path unchanged. The measure stays G1's gym lift
  (as trained minus deaf) at delays 1, 2, 4, 8, with `sandbox_per_npc=true` in the gym's world. Option b (card G3-a)
  follows only if a shows nothing (carry-on rule R5). 4D: the 2D loop first; 4D (R6) from `snapshots/tl-gym-4d-s2x16`
  or Z5's pool `snapshots/o2-loopZ-best-4d`, smaller.
- **Transition points:** G3r-1 the design written (this bullet); G3r-2 the loop run and its pool exported; G3r-3 the
  gym's per-NPC chime events built and tested; G3r-4 the gym run, 2D and 4D, recorded.
- **Results (leg-20261211-170407; predictions.md "item G3 rerun").** G3r-2: the loop ran (2 h 10 min); the kept
  pool's own-task share fell 0.073 -> 0.054 from round 1 to 5 as the cue faded and hunger rose (control fell too).
  G3r-4 2D: no chime skill (gym lift +0.001 / +0.000 / -0.003 / -0.005 at delays 1 / 2 / 4 / 8, 0 of 20 brains above
  2 se; `runs/relay-G3/gym-n-buffer-2d.log`). Why, measured: no pool follows the station's direction even when it
  is shown (next section), so naming the station can't help. G3r-4 in 4D was not run (the same reason); option b
  (the direction kept in the buffer) would go unused for the same reason.

### The chime on task-trained brains (built; the direction gym in progress, its long runs on card G3-b)
**The AI-LLM's design under carry-on rule R2, vetoable.** The chime as task-gym stages: `scripts/task_gym.py
--stages chime` (TL's world with G3's chime, delay 2, and buffer, 12 ticks; the cue faded 1 / 0.5 / 0.25 / 0 over
four stages; scored on the worker's own task pay, as TL's stages) from a pool that does its tasks, then `--deaf`
(tasks done as saved minus with the chime and buffer zeroed, cue 0, held out) as the measure. The check before it
(R4): TL's pools, the only task-trained ones, do as many chime tasks with the station's direction shown as without
it (2D 0.135 vs 0.137, 4D 0.074 vs 0.078; `runs/relay-G3/chime-cue-check-*.json`): their tasks are done at the post's
own cell (station 0), not by walking (the direction gym, below). The stages wait for a pool that follows a shown direction (cue 1 minus cue 0 at least +0.05: the
AI-LLM's bar), which is item TL's open problem (cards TL-c, TL-i option c); the run is ~1 h at 16 scenarios (an
estimate from a timed smoke).
- **The direction gym (the AI-LLM's design under carry-on rules R2 and R3, vetoable; leg-20261211-170407).** Why no
  pool follows a shown station (model): in the 2 x 3 work area the two stations are 1-3 steps apart, so a worker
  near both does tasks without the direction (the escape route). The gym closes it with settings only: the chime
  stages' stage 1 (random stations shown at cue 1, no memory needed) in a bigger area (`sandbox_width=4,
  sandbox_depth=5`: the far station 3 + 4 = 7 steps from the post's cell; the AI-LLM's numbers), move rows mutable
  (`--parts moves`), from TL's 2D pool, 8 generations at 16 scenarios. Measure: the saved pool's cue check (cue 1
  minus cue 0, held out) against the bar +0.05. Transition points: DG-1 the area's cue check on the start pool;
  DG-2 the gym run and its cue check, recorded. The chime stages follow only on a pool that passes the bar.
  - **Updated after DG-2:** the measure became the far station's share (not the cue check), in the default 2 x 3 area
    (a bigger one can't move station 0 off the post's cell).
  - **DG-1 (2D):** the 4 x 5 area left the share unchanged (0.136 vs 0.135), so covering isn't the escape; a probe (DG-1b)
    put 82-84% of tasks done at station 0 (a lower bound). Changed to the far-station score (`--stages direction`,
    `StationTally`), since a bigger area can't move station 0 off the post's cell.
  - **DG-2 (2D, 47 min):** selection stopped pressing by gen 3 (`runs/relay-G3/dg-gym-2d.json`; its kept group is
    `snapshots/dg-gym-2d`, brains that never press: not a pool to build on). Void in part: its station tally missed
    tasks done on meal-break ticks (the fresh review's F1; fixed, guarded by a test), so it read 0.15% of far tasks
    where the fixed tally reads ~1% (TL's first brain, 4 worlds) and the far pay it selected on was ~5x too low; to be
    rerun with the fixed tally. Slow thinking (predictions.md, after DG-2) points next to (a) no variance and
    (b) the press price: check (ii), gen 0 with 20-tick windows and no press price (~3 min), then the gym there
    and the window stepped down, which waits on card G3-b (R7's 4 h).
  - **Check (ii) and the easy gym (2D, leg-20261211-210407; predictions.md "Check (ii)", G3D-1 to G3D-10, and "The
    fresh review's corrections", R-1, R-2).** In TL's world 20-tick windows and free presses left the far share at
    0.0021 (median of gen 0's 40 brains, training scenarios; training vs held-out Spearman -0.03): no variance, and
    the press price wasn't the block. Where workers stand (`runs/relay-G3/occupancy_probe.py`, local): outside the
    area on ~58% of on-shift ticks (4D ~59%), because they don't walk back on their own: the scripted walk alone
    (`walk_to_shift=true`, the post still moving) cuts it to 0.23; fixing the post alone leaves 0.58. In the gym's
    EASY rules (`walk_to_shift=true,post_moves=false,post_far_pain=0`; which of the three matters for the ranking is
    unread) the far share is 0.010 (same statistic) and ranks brains (Spearman 0.81), and 8 generations raised the
    kept 10's held-out median 0.015 -> 0.063 (`snapshots/dg-easy-gym-2d`, 21 min; the saved generation was picked on
    those held-out seeds, a small winner's curse: generations 5-6 read 0.056), with the near station 0.32 -> 0.12.
    It is wandering, with no aim: hiding the task senses cuts the far share 10x (0.063 -> 0.006), yet by the brains'
    own moves (scripted walk-in steps left out: `runs/relay-G3/heading_probe.py`, local) net steps toward the open
    station went from +0.024 / +0.002 (near / far) to -0.045 / -0.029, while their own steps away rose ~0.02 -> ~0.12:
    an open task makes these brains walk about, and a 20-tick window pays that by chance. 4D has nothing to select
    even with the easy rules (16 far tasks done of 88,366). Next (card G3-b, updated): from this pool, step the window
    down 20 -> 12 -> 8 -> 4, where wandering pays less; 4D needs a longer window or a graded score first. View:
    `view-2d.bat` case 17.

### G1b, the manager net's memory options in the chime world (waiting on 5zorro, card O3c-m)
Card O3c-m's memory options for a subnet from another hall (clamp, own memory paused, reset on
switch-in, always running, memory only in a memory net), raced on two-net NPCs in a world where
some senses require memory.

### The obstruction gym (not started)
Sight-only food behind an obstruction, walked around for a few cells: memory's second gym, now
possible with walls (`docs/plan-sidescroller.md` rung 1 "Unlocks"). Needs a sight model
(card SC1-a, decided, not built).

### MR2c, a sparse-food world where information pays (parked by 5zorro 2026-11-18)
Designed 2026-11-11 and never run: "not all nets need memory". The design is in the archived
file (section "MR2c"), for when a sparse world is wanted for its own sake.

## The AI-model pawn (5zorro: a slow model on the player's API key; not built, ROADMAP M8)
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

## Status

| Step | State |
|---|---|
| MR0 do brains use today's 2 recurrent units? | done 2026-11-10 (a short echo; keep them) |
| MR1 the reaction queue | done 2026-11-10 |
| MR2, MR2b memory slots and net; short scent | done 2026-11-11 |
| MR2c sparse-food world | parked by 5zorro 2026-11-18 |
| MR3 G1a the chime gym | done 2026-11-30 (no skill) |
| MR3 G2 sandboxing first, then the chime; effort | done 2026-12-05 (no skill) |
| MR3 G3 the scripted chime where guessing costs | in progress: the rerun with per-NPC tasks done 2026-12-11 (G3r-1 to G3r-4 in 2D: no chime skill; 4D not run, since no pool follows a shown direction); the chime stages built, not run; the direction gym DG-1, DG-2, check (ii) and the easy gym done (2D: in the easy rules selection grows wandering on an open task, with no aim; 4D: nothing to select), the window step-down waits on card G3-b; G3 done 2026-12-06 (no skill) |
| MR3 G1b the manager net's memory options | waiting on 5zorro (card O3c-m) |
| The obstruction gym | not started (needs a sight model) |
| MR4 one brain vs two nets | superseded by plan-occupations O3 (one brain vs two on a real second job) |
| The AI-model pawn | not started (ROADMAP M8) |
