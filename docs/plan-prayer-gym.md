# Plan: the prayer gym (draft)

5zorro (2026-12-09): "if we want to have "religion" or other kind of selection bias driver, then i think we
will have to have a "prayer to secret" gym. This would mean that each net that is trained to be religious
would have another axis of survival, but it also means that certain emergent pious barks would be natural,
so i think it may be worth it. I want this tested to the point of working on foragers before i evaluate
usage on all the other nets." A skill gym (AGENT_CONVENTIONS rule 6). Deleted when done; its result moves to
`docs/RELATIONSHIPS.md`.

## What exists (built, on by default: ARCHITECTURE layer 4, DESIGN section 7)

Worship at a shrine raises piety; prayer with piety above the threshold (and a cooldown) shows the direction
of the nearest secret, a food cache pulled from the soil that goes stale; walking there claims it. Smiting
(punishment for praying unqualified) is off and stays off unless 5zorro turns it on.

## Steps (the AI-LLM's proposal, vetoable; relay rule R3)

1. **Pray, then claim:** foragers with piety already above the threshold, secrets nearby. Keep the brains
   that pray and then reach and eat the secret.
2. **Worship first:** piety starts low. Keep the brains that worship, then pray and claim.
3. **Nursery:** shrines and secrets far apart, where it must pay against hunger.

- **Pass mark between steps (set with the prediction, before the run):** the kept group's middle brain
  claims at least one secret per N ticks.
- **Floor and best case:** untrained foragers (the start hall) and a hand-built script (worship when piety is
  low, pray when allowed, walk to the secret).
- **Dimensions (relay rule R6):** 2D from Z3's hall, then 4D from Z5's.
- **Then:** 5zorro evaluates whether other nets get it.
- **Transition points** (marked by leg-20261211-010403, relay item PR): each step's gym run recorded in
  `docs/RELATIONSHIPS.md` "Prayer" and its Status row below; step 3's nursery done in 2D and 4D (R6) with a 3D check.

## Step 1 as built (the AI-LLM's design, vetoable)

The design's one home is `scripts/pr_gym.py`'s docstring (world, scaffold, score, weights, calibration). Step 1 began in
the Z halls' posts world and moved to the M2 forager world and halls (`--world forager`) once the Z halls proved not
to walk (`predictions.md` item PR, PR1-12 to PR1-14). Pass marks, each set before its run: posts world half the
script's held-out median (2D 6, 4D 7); forager world 4D half the script's (10), 2D the script's full median (5.0),
because the 2D forager hall's own prayer spam holds the script down (gotchas "Every prayer restarts the prayer
cooldown"), so half of it (2.45) would pass brains that follow less well than the script.

## Status

| Step | State |
|---|---|
| 1 | in progress (relay item PR, leg-20261211-010403): built and measured (RELATIONSHIPS "Prayer"); the Z halls don't walk, so step 1 moved to the M2 forager world and halls (`--world forager`, the AI-LLM's change, vetoable). 2D climbs slowly (4.29 of the pass mark 5.0 after 100 generations, `snapshots/pr-step1-f3-2d`); 4D stays near 0.15 (`pr-step1-f-4d`, `pr-step1-fm-4d`). Next: 2D more generations from `pr-step1-f3-2d`; 4D the proxy search, then a fresh subagent's assumption list (`predictions.md` item PR) |
| 2-3 | queued (relay item PR) |
