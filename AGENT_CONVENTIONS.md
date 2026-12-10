# Agent conventions

Working rules for anyone changing this repo, human or coding agent.

Read `handoff.md` first instead of searching around, and `gotchas.md` before
measuring anything. Stray ideas go in a private notes file, not into the current
plan. Feature plans live in `docs/plan-*.md`; each ends with a Status table, the one home of where
its steps stand, and is deleted when finished. What is built is in `docs/ARCHITECTURE.md`,
what was measured in `docs/RELATIONSHIPS.md`; `handoff.md` says where every other kind of
fact lives.

- The maintainer (5zorro) does all git pushes. Agents may commit locally.
- No Co-Authored-By or other AI attribution lines in commits or PRs. In public
  files, call the assistant "the AI-LLM", never a product or model name.

## What this is
A Python prototype of an artificial-life society (tiny neural-net NPCs,
aging, hunger, poop/stink/fertilizer, prayer and stale secrets, conserved
mass). It will later be ported to a C++ mod for the 4D voxel game 4D Miner
(via the community 4DModLoader / 4dm.h framework). Read `docs/DESIGN.md`
for the full design and `docs/ROADMAP.md` for milestones.

## Commands
- Tests: `python -m pytest`
- Native core (C++, built in WSL Ubuntu): `python core/tools/make_vectors.py`, then
  `wsl.exe -d Ubuntu -- bash core/run_tests.sh` from the repo root (`core/README.md`).
- Headless run: `python scripts/run_headless.py --ticks 3000`
- Until stable + save baseline: `python scripts/run_headless.py --until-stable --max-ticks 20000 --save snapshots/baseline`
  (honestly fails until M3; the default `--max-ticks` of 100,000 takes ~5 minutes to say so)
- Viewer (2D, and 4D as a projection or slice): `python scripts/view.py --help` (the measured
  worlds: `--world zero-food|sandbox --pool snapshots/...`). On Windows, `view-2d.bat` asks for each
  setting (Enter keeps the default) and opens the 2D view.
- Compare configs over seeds: `python scripts/sweep.py --seeds 5 --ticks 10000 --variant metabolism_rate=0.008`
  (uses every CPU core; `--jobs N` to limit). Tuning claims come from here, not single runs.
- Nursery: `python scripts/run_headless.py --set collapse_age_penalty=600 --ticks 20000 --save snapshots/nursery-1`,
  then start fresh worlds from it with `--brains-from snapshots/nursery-1` (or sweep with
  `--variant brains_from=snapshots/nursery-1`). Full chain in `run_headless.py`'s docstring.
- Dimensions ladder: `python scripts/ladder.py --help` (train nurseries and score them in 1D-4D).

## Rules that keep the C++ port easy
1. **Mass conservation is an invariant.** Soil + food + poop + secret caches +
   NPC body/bowel/inventory + creature bodies (`sim/creatures.py`) must stay constant. Any new mechanic that moves
   matter must move it between these pools, never create or delete it. The
   tests check this; keep them passing. Where a small amount moves into a big
   pool, make it an exact transfer: add to the receiver, then take from the
   giver what the receiver actually gained (rounding can swallow the step;
   in float32 that leaked ~2e-4 of all mass per 100,000 ticks).
2. **Stay N-dimensional.** Never hard-code 2D. Use `cfg.dims`, `world.neighbor`,
   `world.adjacent`, `wrapped_delta`. New features should be tested at dims=4.
3. **No ML frameworks.** Brains are plain NumPy arrays with a simple forward
   pass and JSON serialization. No PyTorch/TensorFlow.
4. **`sim/` never imports rendering code.** Viewers live in `scripts/`.
5. **Tunables go in `sim/config.py`,** not as magic numbers.
6. **Don't script the emergent behaviors.** Don't add fitness rewards for
   trading, sharing, etc. The point is to see whether they emerge.
   **Skill gyms are the exception (5zorro, 2026-12-09):** a gym may select on a
   skill an NPC needs for itself (burying poop, striking and eating prey, praying
   to find a secret), as the foragers are selected on eating. What happens
   between NPCs (trading, sharing, fleeing or banding together) stays unscored.
7. **Determinism:** every draw after the world is built is keyed on (seed, tick,
   id, purpose) through `sim/keyed.py`, never a shared stream, and no result may
   depend on the order of `sim.npcs` (`tests/test_tick_rules.py`). A speed change
   must leave `scripts/fingerprint.py`'s hashes unchanged, except a re-baseline
   5zorro approved, recorded in the plan with the old and new hashes.
   **Two engines:** `sim/simulation.py` (arrays, what everything runs) and
   `sim/reference.py` (the same rules one NPC at a time: the spec and the test
   oracle). A rule change goes into both; `tests/test_engines.py` compares them
   exactly.
8. **Safety:** `sim/` has no outside I/O (no network, processes, pickle, eval);
   `tests/test_safety.py` enforces it. Integrations (e.g. the AI-model pawn) live
   outside `sim/`. Read `docs/SAFETY.md` before adding I/O, an AI-model
   integration, a file format, or a release pipeline.

## Current state
See `handoff.md` "Pick up here" and each plan's Status table.
