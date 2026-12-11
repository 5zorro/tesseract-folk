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

## Step 1 as built (the AI-LLM's design, vetoable: `scripts/pr_gym.py`'s docstring is its one home)

The halls' own world in clonal worlds, 240 ticks (nobody works), secrets near everyone (`max_secrets` 30, one a
tick), piety held at 1.0 before every tick (a gym scaffold, not a rule). The score is *guided claims*: a secret
claimed by an NPC that learned it from a prayer, per 1,000 NPC-ticks. Only the prayer weights mutate (the `pray`
and `worship` rows, the piety, smite, secret and shrine columns); `--parts moves` adds the move rows. The floor
is the hall as it is; the best case is the hall with a hand-built prayer part (`PrayerScript`). The pass mark is
half the script's held-out median, set before the run (`predictions.md`, item PR).

## Status

| Step | State |
|---|---|
| 1 | in progress (relay item PR, leg-20261211-010403): built and measured (RELATIONSHIPS "Prayer"); the Z halls don't walk, so step 1 moved to the M2 forager world and halls (`--world forager`, the AI-LLM's change, vetoable). 2D climbs slowly (3.14 of the pass mark 5.0 after 60 generations, `snapshots/pr-step1-f2-2d`); 4D stays near 0.15 (`pr-step1-f-4d`, `pr-step1-fm-4d`). Next: 2D more generations from `pr-step1-f2-2d`; 4D the proxy search, then a fresh subagent's assumption list (`predictions.md` item PR) |
| 2-3 | queued (relay item PR) |
