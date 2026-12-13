# Host interface (draft)

What a game (the **host**) must give the simulation core, what the core gives back, and who
owns each piece of data. DESIGN section 13 decided that this interface comes first, before
any native code, and that every game gets a thin **adapter** behind it: the Godot viewer
first, then 4D Miner. This is a draft by the AI-LLM for 5zorro (relay item H1, 2026-12-05).
Its open choices were decided by 5zorro on 2026-12-05; section 9 holds each decision (the one
home for them), and the Shelf card under "Decided" keeps the options and 5zorro's own words.

Sources. Labels follow the project's evidence ranks: **code** = what `sim/` does today (read
2026-12-05; file and function named), **primary** = a framework's or licence's own text,
**secondary** = a practitioner essay or community wiki, **model** = the AI-LLM's or the
game-modding expert's reasoning, a hypothesis until tested. The game-modding expert
(a private expert persona with researched notes, kept locally) was consulted for this draft;
the sources it relied on are named inline.

Terms used here:
- **cell**: one square of the sim's grid (in 4D, one hypercube). The sim's world is
  `size` cells along each of `dims` axes.
- **tick**: one step of the sim. Every NPC decides once per tick.
- **body**: the game's object for an NPC (its model, collider and position).
- **field**: a number per cell that the sim keeps: food per type, soil, poop, stink, scent,
  pheromone.
- **place**: a fixed spot with a rule attached: shrine, post, sandbox station, outhouse,
  compost hole.

## 1. Two facts about today's sim that shape the interface

1. **Every move succeeds, and the world wraps around** (when this was written; walls came the same
   day, relay item T1, `Config.walls`, off by default). `world.neighbor` wraps at the edges
   (the world is a torus), and the action rule sets `moved` for every move (code:
   `sim/world.py` `neighbor`, `sim/reference.py` `_act`). No trained brain has ever been
   blocked or met an edge. A game has walls, cliffs and an end to the map.
2. **Moves happen first, then the social actions, in the same tick.** `resolve` moves
   everyone, then gives, shares, matings and secret claims use the cells after the moves
   (code: `Batch.resolve`, `reference._act`). So when the core learns where a body really
   went is a rule question, not just plumbing (section 9, H1-a).

## 2. What the game provides

Most "what is near" questions stay inside the core. If the game reports each body's position
once a tick, the core maps it to a cell and answers everything else from its own index:
crowding, a ready partner within one step, the direction to the nearest shrine, the NPC's
post and stations (code: `_spatial_index`, `_shrine_sense`, `work.sense`, `sandbox.sense`).
Each extra question asked of the game would be another call across the interface per NPC
per tick, and more game code to hook (model).

**Every tick, in one batched call (arrays, not one call per NPC):**

| Input | What it is | Today in `sim/` |
|---|---|---|
| advance | how many sim ticks to run (0, 1 or a few; section 5) | `Simulation.step` / `run` |
| positions | each body's cell, by sim id | `pop.pos` (the sim moves NPCs itself) |
| outcomes | for each NPC that tried to move: reached, blocked or displaced (section 3) | blocked only, at walls (`Config.walls`, off by default; counted as `blocked_moves`) |
| player | active or away (AFK), and the player's position | `SimClock.player_active` |

**Once at setup, then again only when it changes:**

| Input | What it is | Today in `sim/` |
|---|---|---|
| grid | anchor point, cell size, region bounds, the brain's dimension count | `Config.size`, `Config.dims` |
| passability | which cells a body can enter, for the whole region; then only changes (a player digs) | `World.wall` from a fixed pattern (`Config.walls`); `World.blocked` |
| places | shrines, posts, stations, outhouses, registered with their cells | `world.shrines`, `sim.posts`, `work.outhouse_cell`, `sandbox.station_cell`, `sim.holes` |

**Line of sight: not needed yet.** No sense uses it today: fields are smell-like gradients,
neighbours are one step away, and the shrine direction ignores walls (code: `sense_layout`).
Sight is a new sense and needs retraining, so it waits for the side-scroller plan's sight
card (relay item SC1).

**Mapping the grid onto a game's continuous world** (model, the expert's proposal):
- cells aligned with the game's axes, anchored at a fixed world point (for example the
  settlement's origin, rounded to the game's chunk);
- the grid's edges: open (section 9, H1-b decided a bounded region for training only, not as the
  adapter's default);
- movement scaled to each body's own game speed, with the reflex queue absorbing the mismatch
  (decided, section 9, H1-e; the method is open);
- hysteresis: a body keeps its old cell until it is clearly past the border (for example 0.6
  of a cell), or NPCs standing on a border flicker between cells;
- walkers: the brain has one axis fewer than the game (DESIGN 13, "a brain's count is one less
  than its game's for walkers"); height lives only in passability.

## 3. What the core returns, and what the game reports back

**Decisions, one per NPC per tick.** The actions are today's (code: `Simulation.actions`):
`move+k` / `move-k` for each axis k, `stay`, `eat_most`, `eat_need`, `eat_pack`, `pick_up`,
`give`, `poop`, `mate`, `pray`, `worship`, `share`, `dig`, `sandbox` (some are off by
`Config`). Only moves ask the game to do something physical; the game steers the body to the
target cell's centre with its own movement. The rest are the sim's bookkeeping, which the
game only animates, so they need no outcome (model).

**Events** (from the tick's results; most exist today, barks don't):
- births: id, cell, parents; and top-up spawns, whose mass comes from the soil (code:
  `_top_up`);
- deaths: the body and bowel become poop on that cell (code: `_die`);
- collapses: the NPC drops its pack and lives on;
- secrets claimed, prayers answered, smitings;
- field changes, for drawing (food plants, poop piles, stink haze);
- barks: reserved as an event type now, so adding them later doesn't change the interface.

**Move outcomes the game reports, and what the sim does with each** (model, the expert's
proposal; today only "reached" exists):

| Outcome | What the sim does |
|---|---|
| reached | the NPC is in the cell it asked for; it senses `moved` = 1 |
| blocked | counts as a stay: the cell doesn't change, and it senses `moved` = 0 next tick |
| displaced (physics, a fall, a push from the player) | the sim takes the reported cell; `moved` = 1 if the cell changed |
| no path | treated as blocked (with one-cell moves the game steers locally, so this only happens if a game pathfinds over many cells) |

A blocked move pairs a move action with `moved` = 0, which no brain has seen. Walls in the
sim itself (relay item T1) give that outcome a source in Python first, and count it, so it
can be measured before any game exists.

Births in a crowded spot: the game always places the body, and NPCs pushed against become
passable for a moment (decided, section 9, H1-h). The child is never deleted, because deleting
it would destroy mass (rule 1).

## 4. Who owns what

The split is DESIGN 13's: the game owns terrain, physics, the player and where bodies are; the
sim owns needs, brains and its fields.

| Data | Owner | The other side's copy | On conflict |
|---|---|---|---|
| terrain, passability | game | the sim caches a map | the game wins; the sim refreshes |
| body positions | game | the sim's cell, mapped from the report | the game wins, except the intended cell held between decision and report (card H1-a) |
| NPC identity | sim (its id) | the body stores the sim id; the adapter keeps id-to-body | the sim wins |
| needs, age, health, brain, memory, piety | sim | none | the sim |
| mass: food, soil, poop, fields, secrets, packs, body, bowel | sim (rule 1) | drawn copies (plants, poop piles, carried items) | the sim wins. A player harvesting, picking up poop or looting goes through a core call that moves mass exactly between pools, or is refused |
| places | sim (its list of places) | the game draws them; a place the game builds is registered by a core call | the sim |
| the player | game | the sim sees position and away only | the game |
| tick count, keyed random draws | sim (rule 7) | none | the sim |
| saves | each side its own file, paired (section 6) | none | section 6 |

## 5. Frame-driven and tick-driven games

Some games run logic every frame, some on their own fixed tick (Minecraft: 20 a second,
secondary: Minecraft Wiki "Tick"). The sim always steps at its own fixed tick, separate from
frames (DESIGN 13), so its keyed draws see the same sequence of ticks every run. The adapter
converts:

- **Accumulate.** Add the game's elapsed time (game time, if the game scales time) to an
  accumulator; while it holds a whole sim tick and fewer than a cap of ticks have run this
  frame, run a tick. Over the cap, drop the excess: the sim slows down, it never skips ticks
  (secondary: Fiedler, "Fix Your Timestep!"; primary: Godot's `max_physics_steps_per_frame`,
  Unity's fixed-update maximum).
- **Game paused:** no game time passes, so no ticks run.
- **Lag:** the cap keeps it from spiralling; the sim falls behind game time while bodies keep
  moving.
- **Away (AFK):** the adapter decides when the player is away (a per-game setting, by default the render distance: section 9, H1-n) and
  sets `SimClock.player_active`; the sim already pauses aging then and keeps NPCs living
  (code: `sim/clock.py`; `freeze_all_when_afk` freezes everything). Whether hunger and poop
  also pause is open (DESIGN 14).
- **Time the player skips (sleep, wait):** hours of game time are thousands of ticks
  (card H1-i).
- **Smooth motion:** the game draws bodies between their last two cells, interpolated (primary:
  Godot's physics interpolation).

## 6. Save state

- **The sim's file sits beside the game's save,** one per save slot, written from the game's
  save hook, with versioned records (secondary: SKSE's co-save, CommonLibSSE wiki
  "Serialization"). Today's format is the snapshot (`sim/snapshot.py`), already validated as
  untrusted input (SAFETY section 4).
- **Bodies carry only the sim id** (primary: 4D Miner's entity attributes, `4dm.h`).
- **A pairing token** is written to both files and compared on load (model; card H1-f).

When the two disagree (model unless cited):

| Case | What happens |
|---|---|
| an NPC in the sim with no body | the game respawns its body at its cell, or the nearest open one: the sim decides who exists |
| a body with an unknown sim id | adopted: its mass comes in through the outside ledger, and goes back out when it despawns (section 9, H1-g) |
| no sim file (mod added to an old save) | a first-load setup (primary: Factorio's `on_init`) |
| tokens don't match | the sim stays off; the files are left alone |
| an older sim file | the recorded upgrade steps run (primary: Mojang's DataFixerUpper, Factorio's migrations) |
| a newer sim file | the sim stays off; the file is left alone |
| after any load | total mass must equal the stored total plus the ledger's net intake, or the load is refused (rule 1) |
| the mod removed | unknown for 4D Miner (a gap in the expert's sources) |

## 7. Version checks, the loader's updater, and the licence

- **Version check.** At start the adapter compares the game's version (4D Miner:
  `getGameVersion()`, primary: `4dm.h`) with the versions the build was tested on. On an
  unknown version a compatibility pass runs first and the sim still starts, writing what failed,
  where and why into the game's log and chat (decided, section 9, H1-j). SKSE instead stays off,
  one game version per build (primary: SKSE's home page). The loader's version is recorded too, because it can re-map the functions a mod
  hooks (primary: `4dm.h` `getFuncAddr`). Every struct passed across the C interface carries an
  interface version number (model).
- **4DModLoader's auto-updater.** The loader calls itself "the DLL Injector and the
  Auto-Updater" (primary: its GitHub page). SAFETY section 6 bans an auto-updater in this mod,
  so the letter of that rule holds, but players would run a loader that updates itself under
  the mod. Whether it can be turned off was not found (card H1-k).
- **AGPL-3.0 with a closed game.** The AGPL core and the GPL-3.0 `4dm.h` may be linked; loaded
  into the closed 4D Miner, the FSF counts plug-in and host as one program, so a GPLv3 section
  7 additional permission is needed, and only the copyright holders can grant it (primary: GNU
  licences FAQ; an example: Skyrim Community Shaders' `EXCEPTIONS.md`). The adapter calls the
  game only through the loader's API, redistributes no game code, and keeps the core a separate
  library behind the C interface (model). Outside contributions wait until the exception is in
  place, because contributors become copyright holders (card H1-l). Not legal advice.
  The proposed permission text and the case list (where it applies and where not) are in
  `docs/licence-exception.md`: a draft, not in effect until 5zorro approves it.

## 8. Today's `sim/` mapped onto the interface

What would stay in the core and what moves behind the interface (code, read 2026-12-05; the
tick order is `Batch._step`):

| Step of a tick (`Batch._step`) | Core or game |
|---|---|
| `_call` (mating calls into the pheromone field), `_world_step` (fields grow, spread, decay) | core |
| `deity.step` (secrets, smiting), `_work` (posts, shifts), `sandbox.step`, `compost.prune` | core; places come from the place list |
| `_priority_order`, `decide_all` (senses, brains), `queued` | core; senses read cells from the reported positions |
| `resolve`: moves | **split**: the core emits move intentions; the game moves bodies and reports outcomes |
| `resolve`: eat, pick up, give, poop, mate, pray, share, dig, sandbox | core (the game animates them) |
| `_metabolize`, `_fall`, births, `_top_up`, `plug_mass` | core; births and deaths are events |
| `clock.consume_tick` | core; the adapter sets `player_active` |
| `world.neighbor`, `adjacent`, `wrapped_delta` | core, with the wrap replaced by bounds plus passability (edges: section 9, H1-b; the direction senses still wrap, decided in card T1-a: brains learn the border) |
| `World.wall`, `World.blocked`, `blocked_moves` | core; filled from the game's passability instead of a pattern |
| `snapshot.save` / `load` | core; the adapter calls them from the game's save hooks |
| `Simulation.sense_at` (the viewer's hover) | core; a debug read for adapters |

## 9. Choices and 5zorro's decisions (2026-12-05)

The one home for these decisions; the sections above link here. The cards (now under
"Decided" in the relay's Shelf) keep the options, costs and 5zorro's own words. The decisions
are 5zorro's; a figure in them is labelled with its source. The sections above that say
"card H1-x" link here.

| Card | Question | Decided (5zorro) |
|---|---|---|
| H1-a | Commit timing: does the core commit a move's target cell at decision time and correct it from next tick's report, or wait for the report? | A per-game setting; default a (commit now, correct next tick). 5zorro recalls that reflex delays barely changed survival when measured (source not linked here), so either is fine. |
| H1-b | World edges: a bounded region with impassable edge cells, or a grid that follows the game's loaded chunks? | a, but for training only: a hall trained with an edge, to see whether it handles random walls better (relay item E1). Not a default or a code requirement. |
| H1-c | Passability as a sense: only the `moved` outcome, or a new input saying which neighbours are open? | a now. 5zorro's direction: brains discover blocked cells and the sim records them, so the game's space gets mapped into the sim over time and can later feed a sense (b). Brainstorm open. |
| H1-d | Fields and walls: do fields (stink, scent) spread through walls, or respect passability? | b: stink (and the other fields) do not pass impassable cells. The Python sim already does this (relay item T1). |
| H1-e | Cell size: one body stride per sim tick, or a fixed number of game units per game? | Neither as written: scale movement to each body's own game speed, and let the reflex queue absorb the mismatch. How to scale and blur: open. |
| H1-f | Save pairing: one sim file per save slot, or one per world plus a token? | a: one sim file per save slot, following the game's save rotation (deleted or overwritten with its slot). |
| H1-g | A body with an unknown sim id on load: despawn it, or adopt it with mass taken from the soil? | b, through a ledger: a body spawned from outside (console, mods) brings its mass from outside, and its mass goes back out when it despawns. Mass conservation counts the ledger. Play worlds don't feed halls of fame. |
| H1-h | A birth the game can't place: alive but unplaced until there's room, or must the game always place it? | The game always places the body. NPCs block movement, but one pushed against for about 2 seconds becomes passable for a moment, with a bark ("excuse me") or a duck animation. This is the default for every blocked NPC, player included. |
| H1-i | Game time the player skips: run every tick, a "good enough" bulk update, or freeze the sim? | Prepare b (a rough bulk update) as the default, as most games do. Exact catch-up (a) is affordable for short skips: about 4 ticks per game second (5zorro's figure; no tick rate is fixed yet), and 1,000 ticks take ~1.1-1.4 s per 4D world (measured: the 4D world step, handoff 2026-11-05). |
| H1-j | An unknown game version: the sim off with a message, or run with a warning? | b: a compatibility pass runs before the sim starts; on an unknown version the sim still runs, and the warning (what failed, where, why) goes to the game's log and chat. |
| H1-k | 4DModLoader's auto-updater: document it and record the loader version, or require a pinned loader? | a: document the loader's updater and record its version. |
| H1-l | The GPLv3 section 7 exception for closed games: add it now, or later? | a: add the exception (the core runs inside a closed game as a separate mod, never as part of its closed source), after an expert consult and a review list the cases where it applies and where not (relay item L1). |
| H1-m | How the Godot viewer talks to the Python sim: a pipe (Godot launches Python), or local TCP? | a (a pipe) if Godot 4 can pipe to a child program; to be checked when the viewer adapter starts. |
| H1-n | Away detection: an idle timer in the adapter, or the game's own away state where it has one? | A per-game setting with a default: the player is away when outside the game's render distance (from the engine if it can tell; else a distance from the player's speed, e.g. 5 minutes of sprinting). Beyond it NPCs pause aging, switch to rough updates, or pause, per game. Joins DESIGN 13's level-of-detail study. |

## 10. The first check (proposed, not run)

The expert's prediction, logged in `predictions.md` (item H1): a stub host in Python, outside
`sim/`, that is a perfect grid (every move reached, positions at cell centres, the torus kept)
reproduces `scripts/fingerprint.py`'s hashes unchanged under commit-then-correct, and changes
them under wait-for-report, because `resolve` runs gives, shares, matings and secret claims on
the cells after the moves within the same tick (code). Wrong if commit-then-correct changes
any hash (the interface drops something the rules read), or wait-for-report changes none. It
needs no Godot and takes minutes; if it holds, the stub becomes the conformance test every
later adapter must pass. It is not on the relay's item list. H1-a made commit timing a per-game setting (section 9), so the
check measures both settings.
