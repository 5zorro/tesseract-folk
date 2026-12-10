# Plan: is 16 hidden units still enough? (draft)

5zorro asked (2026-12-09): "are senses + sensed memories x output options still appropriate for each
subnet brain size?" This plan is the test. When it is done, its result moves to the project's record of
measured relationships and this file is deleted (git keeps it).

## Why (measured 2026-12-09, from the saved halls; openitems "Brain size against today's inputs")

- Every net has `hidden_units` 16 (`sim/config.py`), chosen in M2 when the forager had ~47 inputs and
  one job (plan-m2 (archived; docs/RELATIONSHIPS.md), width sweep: 4-8 enough; 16 = 8 once mutations per child were
  held equal).
- Today's foragers, inputs-hidden-outputs: Z3 2D 99-16-17, G3 2D 110-16-18, Z5 4D 131-16-21. The
  hidden layer is narrower than the output layer.
- The reaction queue's one-hots are 45 of Z3's 99 inputs (3 pending actions x 15 actions).
- the memory plan's rule of thumb (`docs/plan-memory-reaction.md` before
  cf787da; RELATIONSHIPS "Archived plans"), hidden ~ sqrt(inputs x outputs), gives ~41 here; its
  "16 vs 32" ladder never ran.

## The question and the measuring stick

Does a wider hidden layer give a better hall in the same training, at the same mutations per child?
"Better" is what the Z loop already scores and reports: fed + collapses in the race (`--score
fed+collapses`), attendance, and founders' collapses per 1,000 founder-ticks at the hard end. Cost per
tick is measured too (a wider net is slower; 5zorro prefers measuring the leaner option to keeping a costly default).

## Steps

### BS1: grow a brain's hidden layer without changing what it does

- **Changes:** `Brain.grow_hidden(n, rng)` in `sim/brain.py`: adds hidden units with small random
  incoming weights (the scale `Brain.random` uses) and zero outgoing weights, so the outputs are
  unchanged until mutation moves them (Net2Net's idea: Chen et al. 2016). The same for the worker net
  when present; the memory net keeps `memory_net_hidden`. `o2_race.fit` and `nursery.seed_brains` call
  it when the world's `hidden_units` is above a pool brain's; a pool brain wider than the world is
  refused (shrinking can't keep the function).
- **Check:** tests: a grown brain's outputs equal the original's on random inputs (exactly); it saves
  and loads; mutation and crossover work at the new width; a wider pool brain is refused. No rule
  changes, so fingerprints are unchanged.
- **Why:** the comparison must start every width from the same brains (Z3's hall), so the only
  difference is room to grow.

### BS2: the width race

- **Run:** item E1's no-wall loop, the Z3 continuation (`runs/relay-E1/commands.txt`, "none"): 2D,
  zero food, 6 rounds, hunger 0.2 -> 0.35, mutations 120 -> 30 a child, `--score fed+collapses`,
  `--start snapshots/z3-best-2d`. Arms: `hidden_units` 16 (control: E1's own "none" run,
  rerun: E1's own "none" run, `snapshots/e1-none-2d`, can't serve, because it ran before
  `walk_around_walls` became the default on 2026-12-08; the rerun then reproduced it exactly, since walls are off: it could have served), 32 and 48
  (`--set hidden_units=...`, grown in BS1). Mutations stay per child (`mutations_per_birth`), so wider
  nets change each weight less often: that is part of what is measured.
- **4D (relay rule R6):** the same at 16 and 32 from Z5's 4D hall (`snapshots/z5-best-4d`), Z5's
  schedule; 48 only if 32 beats 16 in 2D.
- **Cost:** E1 measured ~3.5 h for two 2D loops side by side at `--jobs 8`; three 2D arms is about
  5 h at the same pace, and the 4D arms come on top; a wider net costs
  more per tick, so time one round of the 48 arm first and write it here.
- **Measure:** each arm's exported round-5 hall, raced on the same scenarios: fed, collapses, attendance
  (the loop's own report), and founders' collapses at hunger x0.6 and the hard end x0.35
  (`scripts/t1_walls.py`'s no-walls arm, as E1 measured, and `scripts/z_calibrate.py` as item Z did). Cost
  per tick per width (`scripts/fingerprint.py`-style timing, one world, 3 repeats).
- **Predictions (to write in the private predictions log before the run, one claim each, with Assumes
  lines):** (1) 32 beats 16 on the race score (fed + collapses) by at least 2 standard errors but less
  than 10%; (2) 48 is within 2 standard errors of 32. The AI-LLM's reason: within 6 rounds, the extra units start silent and 30 mutations a child spread over
  ~2x-3x the weights reach them slowly. Wrong if: (1) 32's lead over 16 is under 2 standard errors or over 10%; (2) 48 and 32 differ by more
  than 2 standard errors.

### BS3: from scratch (only if BS2 shows a difference)

- Random brains at 8, 16, 32 in the same world, nursery then the same loop: does the width matter
  without the warm start? This is the M2 test repeated at today's inputs. Skip it if BS2 is flat.

### BS4: record and delete

- Write the result as a relationship (width against fed and collapses, and cost per tick) with
  pointers to the run files, in the project's record of measured relationships. If a width wins,
  changing the `hidden_units` default is 5zorro's call (it changes every new world, but not the
  fingerprints' config unless 5zorro re-baselines). Then delete this file.

## Not in this test

- Subnets with only their own senses (a hunter or potty net fed only its inputs): a design change
  5zorro (2026-12-09): "it would be interesting after we have working brains to see what redesigning the
  subnets would do, but that is not my first step" (openitems "Brain size against today's inputs").
- Shrinking the reaction queue's one-hots.

## Status

| Step | State |
|---|---|
| BS1 | done (leg-20261210-010338): `Brain.grow_hidden`, called in `nursery.seed_brains` and `o2_race.fit`, keyed draw `keyed.GROW_HIDDEN`; `tests/test_grow_hidden.py`; full suite and fingerprints unchanged |
| BS2 | 2D done (leg-20261210-010338): 32 no better than 16 (RELATIONSHIPS "Brain"; commands `runs/relay-BS/commands.txt`). The measure changed: the founders' collapses above, averaged over a pool's entries with breeding on, gave either sign (clones, crowding), so the result is per distinct brain with breeding off, best chosen on 6 seeds and scored on 14 others (`scripts/bs_distinct.py`); at x0.35 both widths sit at the floor (0.03 and 0.02); cost per tick was not timed as planned: the loops' wall time a round (+5%) stands in; 4D 16 vs 32 and the 48 arm waiting on 5zorro (card BS-a) |
| BS3 | not started (only if BS2 shows a difference: none in 2D; 4D waits on card BS-a) |
| BS4 | not started |
