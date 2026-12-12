# Handoff: Tesseract Folk

Read this first instead of searching around. Read `gotchas.md` before measuring anything.
Stray ideas go in `openitems.md` (5zorro's private brainstorming: gitignored, local only),
not into a plan. This file holds the current focus and where to look; it keeps no history
(git does) and no status of its own (each fact has one home, below).

## What it is
An artificial-life society in Python: tiny neural-net NPCs (Creatures-style), aging, hunger
with nutrients, poop → stink → fertilizer, prayer and stale secrets, all on a conserved-mass
loop. It runs in N dimensions (2D now, 4D later) and is meant to be ported to a C++ mod for
4D Miner. Public on GitHub as 5zorro/tesseract-folk (branch `main`, AGPL-3.0-or-later);
5zorro pushes, agents commit locally only.

## Where each kind of fact lives
| Fact | Its one home |
|---|---|
| What is built, its settings, modules and tests | `docs/ARCHITECTURE.md` |
| What was measured (relationships, with pointers to the evidence) | `docs/RELATIONSHIPS.md` (its "Archived plans" opens deleted plans from git) |
| The design and its reasons | `docs/DESIGN.md` |
| Milestones | `docs/ROADMAP.md` |
| Where a step of work stands | the Status table at the end of its plan, `docs/plan-*.md` |
| What waits on 5zorro | the open cards in `relay/shelf.md` (private) |
| What the relay runs, in which order, and whether it runs | `relay/goal.md` (private): Status line and Items |
| Ideas not yet planned, review debt | `openitems.md` (private) |
| Surprising behaviour of the tools and the sim | `gotchas.md` |
| Rules for changing the code | `AGENT_CONVENTIONS.md` |

The plans in progress: `docs/plan-occupations.md`, `docs/plan-memory-reaction.md`,
`docs/plan-sidescroller.md`, `docs/plan-hunting.md`, `docs/plan-brain-size.md`. Finished
plans are deleted; their lasting results are in ARCHITECTURE and RELATIONSHIPS.

## Pick up here (2026-12-09)
- **The docs were reorganised** (5zorro's system: an open-items list, plans that are deleted
  when done, and only the working products kept). Plans m1, m2, m3 and the GPU plan were
  deleted; the occupations and memory plans were cut to their open work; this handoff was cut
  to the current state. Every older pointer still opens through RELATIONSHIPS "Archived
  plans".
- **The relay is DONE** (2026-12-11, leg-20261211-210407: every item done, skipped, parked or waiting on a Shelf card; 5zorro disables the hourly task; `relay/goal.md`). Before that RUNNING (5zorro restarted it 2026-12-09). 5zorro queued six items on 2026-12-09 (the order: the
  "Order:" line above the relay's Items table). Legs now follow the carry-on rules R1-R7 (card RL-a, 5zorro
  2026-12-09: build what 5zorro endorsed, off by default, instead of carding it; no item ends
  at a step 0; 2D and 4D). Planned but unbuilt nets and gyms: ARCHITECTURE "Planned subnets".
- **5zorro's essay** `docs/ETHICS.md` is private (gitignored, 2026-12-11) and theirs alone:
  5zorro posted it elsewhere; don't edit it or link to it from public files.
- **Waiting on 5zorro:** the open Shelf cards.
- **Status words**, the same in every plan and the relay: not started; queued (the relay
  writes `todo`: a leg takes the first one); in progress; waiting on 5zorro (card X); done
  (nothing waiting); parked (5zorro's call); skipped (its condition doesn't hold); superseded
  by X. A step is "done" only when no card waits on it.
- Snapshots (`snapshots/`) are local only and gitignored; a plan names the ones it uses.
  Retrain nurseries with the commands in `scripts/run_headless.py`'s docstring.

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
