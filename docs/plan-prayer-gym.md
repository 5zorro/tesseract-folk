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

## Status

| Step | State |
|---|---|
| 1-3 | queued (relay item PR) |
