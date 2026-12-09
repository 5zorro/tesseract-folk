# Tesseract Folk: Design Document

A living society for a 4D voxel game, where every NPC has a tiny neural net
(like the norns in *Creatures*), ages, eats, poops, prays, trades, and gossips,
and where an economy emerges from a conserved flow of matter instead of
hand-tuned prices.

What is built, with its settings, modules and tests, is in `docs/ARCHITECTURE.md` (its one
home); this file keeps the design and its reasons. **[idea]** marks design that nothing in the
code implements yet.

---

## 1. Core pillars

1. **Every NPC has a tiny brain.** A small neural net (hundreds of weights, not
   millions) maps senses to actions. Behavior is learned and evolved, not scripted.
2. **Entropy drives everything.** Hunger, boredom, waste, and stink push NPCs to
   move, mix, and interact. Standing still is never a stable strategy.
3. **Mass is conserved.** Nothing is created or destroyed; it only changes form.
   Scarcity and trade come from that.
4. **Death is gradual.** Young NPCs can't die permanently; only elders can.
5. **The world runs without the player,** but time (aging) respects the player.

## 2. Prior art (for reference, not imitation)

- *Creatures* (norns): tiny neural brains, raising creatures.
- *The Bibites*: evolving neural-net creatures in a conserved energy/matter ecosystem.
- *Polyworld*, *Species: ALRE*: neural/genetic ecosystem sims.
- Steve Grand's *Grandroids / Frapton Gurney*: richer creature brains; a lesson in scope.
- *Dwarf Fortress*, *Kenshi*, *Shadows of Doubt*: persistent simulated NPCs (scripted).
- *X4: Foundations*: NPC-driven physical economy.
- *Shadow of Mordor* Nemesis system: enemies return after "death."
- *Black & White*, *Populous*: player as deity.
- *RimWorld*: pawns with needs, filth, moods, religion (Ideology DLC).

Closest current projects (checked 2026-11-02):
- **Skyrim AI-NPC mods: Mantella, CHIM (with MinAI), SkyrimNet.** Large AI models
  give NPCs conversation, memory and a few triggered actions (follow, attack).
  They're dialogue-first and nothing evolves. *Immersive Citizens* improves
  schedules with hand-made rules.
- **Project Sid** (Altera, 2024): up to 1,000 large-AI-model agents in Minecraft
  formed roles, an economy, taxes and a religion. That's research, with one
  costly model call per agent decision. Also Stanford's "Generative Agents" (2023).
- **4D Miner:** a modding framework exists (see §13), with block and item mods,
  but no NPC or society mods were found.

What's new here: learned brains across a whole society + aging-gated death +
an economy emerging from a thermodynamic resource loop.

## 3. NPC brains

- Feedforward net, one hidden layer (default 16 units, tanh), plus 2
  recurrent memory units fed back as inputs. ~900 weights in 2D, ~1,100 in 4D.
- Plain arrays, JSON-serializable, no ML framework, so a C++ port is trivial.
- Neuroevolution: children get crossed-over, mutated parent weights.
- **Mutation size** (2026-11-04): 30 mutated weights per child at any
  brain size, scaled 1/4x-4x by the lineage's collapse rate relative to the
  population's (5zorro's lineage-adaptive rule): struggling lineages explore more,
  thriving ones less. Measured in plan-m2 (archived at 75554f6; docs/RELATIONSHIPS.md, Archived plans), slices R1-R4.
- Hall of fame: if population falls below a minimum, spawn mutated
  copies of the best brains seen. **Track record**
  (`hall_of_fame_track_record`, 5zorro 2026-11-04): entries are judged by their own
  life and their copies' lives, so lucky single lives sink. Fitness = offspring and lifetime, minus collapses.
  Deliberately does *not* reward trading directly; trade should emerge.
- **[idea]** Lifetime learning (Hebbian or reward-modulated) on top of inherited weights.
- **Instinct vs. learning.** Some behaviors can run on hard-coded
  decision trees (genetic or scripted). Instincts cost less compute and less
  hunger, but only learning can discover hidden secrets. `ScriptedController`
  in `sim/controllers.py` is the starting point. A gene could set how much an
  NPC relies on instinct, making it an evolvable tradeoff.

### Senses (inputs)
Nutrients, health, age, body mass, bowel fullness, per-food satiation, food here,
food gradient per axis, stink here and gradient, nearby NPC count, inventory,
piety, smite, known-secret direction, nearest-shrine direction, moved-last-tick,
memory, bias, and food scent per type (level here and which way it's stronger).
Input size scales with dimensions automatically.

- **Food scent** (`Config.food_scent`): each food type has a smell that
  spreads farther than stink, so an NPC short on a nutrient can follow the smell
  of the food that has it. The brain gets raw scents; linking them to its own
  deficits is left to evolution.
- **Meal scent** (`Config.scent_min_food`): only food
  beyond a set amount smells, so crumbs are silent. Tested alone in M2 slice 3f
  with no effect; meant to pair with brain-chosen eating.
- **Two eat actions** (5zorro, 2026-11-04;
  `Config.two_eat_actions`): `eat_most` (biggest bite) and `eat_need` (best for
  deficits), so the brain, not an instinct, chooses.

### Actions (outputs)
Move ± along each axis (4 in 2D, 8 in 4D), stay, eat, pick up, give, poop,
mate, pray, worship, share (a secret).

## 4. Aging, time, and death

- **Activity-gated aging.** Age only advances while the player is
  active (not AFK), or when the player deliberately **turns the clock**
  (fast-forward). Gives the player a godlike "skip a generation" power.
- **Open question as a config flag:** `freeze_all_when_afk`. False means
  only aging pauses (NPCs keep living daily life); true freezes everything.
- **Young NPCs collapse instead of dying.** They drop what they carry,
  wake up elsewhere, and suffer an age penalty. Bad brains age out fast; that is
  the selection pressure.
- **Elders die permanently.** Health declines past `old_age`. The body
  becomes poop (stinks, then fertilizes), returning its mass to the loop.
- **Occupations (docs/plan-occupations.md, O1).**
  `n_posts` posts per world with shifts on a `day_length` clock; adults take
  free posts. Volunteer first, script as the fallback (5zorro, 2026-11-03):
  a worker not at its post when the shift starts, or who leaves it, is
  walked there by code (`sim/work.py`) and arrives frazzled (hungrier,
  noisier choices); a clean shift earns a small wage taken from the soil.
  Rule 6 holds: the script only guarantees the post is filled. O1 found
  evolution doesn't learn punctuality under these costs.
- **Work feeds them (plan-occupations O2, 5zorro
  2026-11-18/19).** Work is how they forage: food is the only reward, no
  task score. Shared workplaces (`workers_per_post` 0), the walk only for
  the first `forced_share` of a shift, the wage graded by ticks at the post
  and eaten as meals spread over the shift (`wage_rule` "meal",
  `meal_breaks`; one lump is mostly wasted by satiation), workplaces on a
  ring for 4D density, and outhouses (`outhouses`): workers are walked
  there just in time to poop, outhouse poop emits no stink and stink there
  doesn't hurt the NPC pooping, on that tick only (no camping there). Standing at the post on shift isn't idling. Ladders take
  the support off rung by rung (forced half, then all optional, then no
  walk, then optional outhouse visits).
- **[decided] Hunger is fixed; seasons differ by rewards (5zorro,
  2026-11-19).** Hunger is an arbitrary unit (each dimension keeps its M2
  `nutrient_decay`); distance to food, shortfall and need scale with it.
  Long term there are seasons: forage only (managers select foragers),
  work with little forage, and hunting with neither. They are made equally
  hard by calibrating each season's rewards (wild food, wage, later prey)
  until a fixed reference population (the naive M2 pools) shows the same
  **starving share** (ticks with the lowest nutrient under
  `starving_threshold`) and the same **fed to mate** (adults at
  `reproduce_min_mass`): two measures, because rewards saturate the first
  and 4D answers through the second (5zorro, 2026-11-19). Reward knobs don't
  scale 1:1 with hunger (plan-occupations O2 "Equivalence"), so they are
  calibrated by measurement, not divided. Each new stimulus (hunters,
  barterers) gets a hunger ladder first as a smell test: where selection
  starts pressuring and where rewards get traction.
- **[decided] Relationships first; a world is a set of flags (5zorro,
  2026-11-19).** Brains will be used in worlds whose physics differ, so no
  single world setup is the target. The aim is relationships (reward knobs
  to starving share and fed to mate, where selection switches on) good
  enough that a new world needs a flag change and a ~20-minute calibration
  run to train good brains. Calibration runs look for patterns, not only a
  setting.

## 5. Entropy and the economy

- **Hunger with nutrients.** Each food type is rich in one nutrient.
  NPCs track deficits, so they need a balanced diet, which pulls goods across regions.
- **Same-food penalty.** Satiation per food type reduces how much
  nutrition repeat meals give. For foragers only in spirit: 5zorro
  (2026-11-20), "occupations generally should not be rewarding 'requiring
  long distance travel'"; instead (5zorro's idea, built 2026-11-20, off by
  default) the wage can go into the backpack (`wage_rule` "pack": the foods
  rich in the two lowest nutrients) and one output, `eat_pack`, eats from it
  even on a cell with food.
- **Idle penalty.** Doing nothing beyond a grace period makes hunger rise
  faster. Moving, or an action that changes something (eating, giving, a birth…),
  counts as busy (`busy_resets_idle`, 5zorro 2026-11-02).
- **Food zones.** Each food type grows only in its own patches (no thin
  layer everywhere since 2026-11-02), and food scent leads NPCs to them. The
  world keeps a zone map (patch cores) so travel between zones can be measured
  (M2). In 4D at size 10, use `food_patch_radius=2.0`, or patches cover everything.
  Patches are Gaussians, so their thin edges grow crumbs almost everywhere; in
  higher dimensions most of a patch is edge (M2 slice 3f). `food_layout=shared`
  (a measurement control) grows every food in the same patches.
- **[idea] Biomes:** named, separated zones (food 1 in "mountains", food 2 on
  "beaches"), readable to players and matching 4D Miner's own biomes.
- **Poop and stink.** Digestion fills the bowel; pooping (or an
  "accident") drops waste that emits stink. Stink diffuses, fades, and hurts above
  a threshold, so NPCs learn to move away from it.
- **Poop becomes fertilizer.** Poop decomposes into soil, and food grows
  from soil. Farming near the smell is a real tradeoff.
- **Give action** as the seed of trade. **[idea]** Explicit exchange,
  reciprocity memory, and prices emerging from scarcity.

## 6. Conservation of mass

- Total mass across soil, food, poop, secret caches, and NPC
  bodies, bowels, and inventories is constant. Tests enforce this.
- **[idea] Renewable vs. finite items.** Items are either renewable (generated)
  or finite.
- **[idea] Real estate remembers.** When a finite resource is consumed, its block
  of land remembers what was there and converts nearby renewable block(s) into the
  resources needed to eventually produce that finite resource again. Finite things
  become slow, location-bound cycles instead of permanent losses.

## 7. The deity, prayer, and secrets

- **Secrets** are hidden food caches pulled from the soil. They **go
  stale**: unclaimed secrets dissolve back into soil after a while.
- **Prayer** reveals the nearest secret's direction to the NPC. It
  requires both **piety** (above a threshold) and a low **"not smited" score**
  (smite below a threshold), plus a cooldown.
- **Smiting.** Praying while unqualified (including spamming) raises the
  smite score; crossing the threshold damages health. Smite decays over time.
  **Off by default for now** (`Config.smiting = False`, since 2026-11-02): with
  random brains it caused ~70% of collapses and hid the hunger problem. It comes
  back once a snapshot survives on hunger alone.
- **Worship** at shrines raises piety (costs time and travel).
- **Share** passes a known secret to nearby NPCs, so information spreads
  and can become an economic good.
- **[idea]** Sacrifices (offering food for piety), lying about secrets,
  information brokers emerging, deity "moods."
- **[idea]** The smite trigger is effectively the society's moral code. Choose it
  deliberately.

## 8. LLM-powered NPCs and deity (bring your own API key)

Safety rules for everything in this section (no tools beyond in-game actions,
validated replies, key handling, spending caps): `docs/SAFETY.md` §5.

- `LLMController` stub and `describe_observation()` in
  `sim/controllers.py`; `sim.overrides[npc_id]` lets any controller drive one NPC.
- The LLM pawn gets the same senses and actions as everyone else (fair
  comparison with tiny brains), replies with one action as JSON.
- Call the API at decision points and cache a plan; don't call every tick.
- Key lives in an environment variable or local config; never in snapshots.
- In C++, make HTTP calls on a background thread.
- **[idea]** A LLM-powered deity that answers prayers in character, hints at
  secrets, and decides smitings. Speaks rarely, so cost stays low.

## 9. Emergent communication and the universal translator

- **[idea]** NPCs develop their own signaling ("AI speak"), e.g. a small set of
  output channels others can sense, shaped by evolution.
- **[idea]** A **universal translator** maps learned signals to English (or any
  language) for the player, e.g. by correlating signals with the sender's state
  and subsequent actions, optionally phrased by an LLM.
- **[idea]** Translator patches for comedy: **"sales floor jargon"** and
  **"passive aggressive."**

## 10. The 4D body

- **[idea]** Six eyes and six arms: 2 facing the front dimension, 2 facing the
  back dimension, and 2 half-and-half so only the hands are visible from the front.
- **[idea]** The two front-facing hands are always doing sign language (a natural
  visual output for emergent communication).
- **[idea]** Rhino-shaped head with horns in the back dimension.

## 11. Sound

- **[idea]** Voice timbre varies with the dimensional direction it comes from.
- **[idea]** Generated with xVASynth, or by layering default sound assets.
  Caution: xVASynth imitates real voice actors, who have objected to AI copies
  of their voices. Don't clone a real voice without consent (`docs/SAFETY.md` §7).

## 12. Baseline snapshot

Infinitely configurable worlds tend to end up samey and are expensive to
re-derive. So:

- Run the world without players until the population stabilizes
  (`run_headless.py --until-stable --save snapshots/baseline`).
- Save it as a snapshot; new players boot from that snapshot.
  Snapshots resume deterministically.
- **Nursery** (`sim/nursery.py`): brains evolve offline under harsh rules
  (deaths drive selection), then fresh worlds under the gentle play rules start
  from the best of them (`run_headless.py --brains-from`). Pretrained brains
  generalize to new maps, collapse ~28% less, and raise births ~7× (M1 plan,
  slice 4b). The shipped baseline should come from the nursery.
  Decided (5zorro, 2026-11-02): play-world hunger stays easy (`nutrient_decay` 0.003) and
  young NPCs can't die in play (pillar 4); harshness, like food scarcity, belongs in the
  nursery, where evolution's deaths happen.
- **[idea]** Keep play worlds from drifting: in gentle worlds, generations
  slowly lose the nursery's advantage. Re-seed periodically, mutate less in
  play, or keep mild selection.

## 13. Porting: any game, then 4D Miner

**Architecture (5zorro, 2026-12-04) [decided, not built; the host interface draft is
`docs/host-interface.md`].** The goal is a mod for most games, not only 4D Miner.
- **One native core, thin adapters per game.** The rules are ported once to a small native
  library with a plain C interface, so almost any engine can call it (4D Miner's mod loader,
  Godot's GDExtension, Skyrim's SKSE, Unity and Unreal plugins; Java games need a JNI bridge).
  Each game gets a thin adapter. Rejected: Python as a shipped sidecar (players would need Python;
  no consoles or web), rewriting the rules in each game's scripting language (many copies of every
  rule), and shipping brains only (the society's needs, poop, prayer and mass would stay behind).
- **Split ownership.** The game owns terrain, physics, the player and where NPC bodies are; the
  sim owns needs, brains and its own fields (food, poop, stink, secrets, the place ledger). Each
  tick the game answers the sim's sense queries ("what is near this NPC"), the sim returns
  decisions ("move this way", "eat", "work") and events (collapses, barks), and the game carries
  them out with its own movement and pathfinding.
- **The host interface comes first, before any code:** what a game must provide (neighbour and
  grid queries, positions, the tick), what the core returns, and who owns each piece of data.
  Draft: `docs/host-interface.md` (2026-12-05; its open choices wait on 5zorro).
- **The Godot viewer is the first adapter** behind that interface, not a stopgap: first with the
  Python sim as a separate process (fast to change), then with the native core swapped in behind
  the same interface. Godot 4, standard build (GDScript; the widest export platforms).
- **Fixed sim tick, separate from frames.** The sim always steps at its own tick, so the keyed
  draws stay deterministic (rule 7); the game smooths motion between ticks. Some games run logic
  per frame and some per tick, so the adapter layer converts (5zorro).
- **Multiplayer: the server runs the sim; clients only draw it.** Keyed draws already make every
  run repeatable.
- **Level of detail** (full brains near the player, cheaper updates far away; brains were 22% of
  tick time, measured 2026-11-29 by the AI-LLM: `decide_all` 0.98 s of 4.46 s, 2D, 120 NPCs, 600 ticks): the rule of thumb, studied when we get there (5zorro).
- **Language (5zorro, 2026-12-04):** C++ inside, a plain C interface outside (the C interface is
  what gives the reach). Guards that matter more than the language: every array allocated once
  when a world is created, never per tick; tests run with AddressSanitizer and
  UndefinedBehaviorSanitizer; the snapshot and brain loaders fuzzed (players can swap those files,
  rule 8); the Python sim kept as the oracle every result is checked against. Expert personas for
  C/C++ memory safety and for game modding (5zorro).
- **Precision (5zorro, 2026-12-04):** mass in integer units (fixed point) in the native core, so
  rule 1 holds exactly at any width on any machine (measured: float32 with exact transfers still
  drifts ~5e-5 of all mass per 100,000 ticks, plan-gpu-backend (archived at 75554f6; docs/RELATIONSHIPS.md, Archived plans)); float64 for everything
  else, matching the Python oracle; float32 brains only as an optional speed mode, measured first
  (float32 gave the same verdicts in all 6 rows of the M2 re-check). No promise of bit-identical
  results across platforms: with the server running the sim, only one machine's numbers count
  (compilers fuse multiply-adds and C libraries' `tanh` differ in the last bit; replays across
  machines would need the core's own math routines).

**4D Miner specifics:**

- 4D Miner has an unofficial community modding framework: **4DModLoader** with
  C++ headers (`4dm.h`), from the 4D-Modding GitHub organization.
- The prototype is N-dimensional, so 4D rules can be tested in Python first
  (`--dims 4`).
- **Two kinds of movers** (5zorro, 2026-11-04): land walkers can't fly, so they
  live on 3D surfaces (`--dims 3`); 4D fish and birds move freely in 4D. Both
  have to work, so M2 is judged in 3D and in 4D.
- **Why most work runs in 2D and 4D, and the final runs** (5zorro, 2026-11-29):
  2D is closest to a game like Skyrim (walkers on a surface) and the easiest to
  debug; 4D is the hardest brain and the hardest to debug. So the work is built
  on 2D and 4D to uncover the relationships underneath, and kept general enough
  for a mod in most games. A brain's count is one less than its game's for walkers
  and the same for swimmers and flyers: in a 3D game (Skyrim-like) walkers have 2D
  brains and fish 3D; in 4D Miner walkers have 3D brains (the bullet above) and
  fish and birds 4D. Then the final runs: 2D brains, to see whether it all comes
  together; 3D brains (fish people in a 3D game, and 4D Miner's land walkers, the
  NPCs players deal with most); and 4D brains for 4D Miner's flyers and swimmers
  (the bird model, whose relationships were found first).
- Port order: brain forward pass and JSON loading, then world fields, then NPC
  loop, then rendering and the 4D body.
- Risks: the framework is reverse-engineered (game updates can break mods),
  4D pathfinding and rendering are hard, and almost all NPC systems are new.

## 14. Open questions

- Should hunger and poop also pause while the player is AFK?
- What exactly triggers smiting (the society's moral code)?
- How should trade be represented beyond gifts: barter, reciprocity, currency?
- How much should NPCs rely on instinct vs. learning by default?
- What signals make up "AI speak," and how does the translator learn them?
