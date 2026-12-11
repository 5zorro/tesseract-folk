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

## Step 3 as planned (the AI-LLM's design, vetoable; leg-20261211-070401)

Step 3 asks whether prayer pays against hunger: the plan's "nursery, shrines and secrets far apart". Two parts, each a transition point:

- **3a, the race at the world's own secret rate:** the step-2 group (`pr-step2-p4-2d`), the step-2 start group (`pr-step1-f5-2d`) and the forager hall, each in clonal worlds of the forager world with the default secret settings (`secret_interval` 50, `max_secrets` 5), 2 shrines, piety from 0, 1,200 ticks (past adult age, so breeding is on), 8 held-out scenarios: `pr_gym.py --world forager --dims 2 --step 2 --calibrate --ticks 1200 --secrets 5 --set n_shrines=2,secret_interval=50 --scenarios 8` with `--start` the group or `--entries 20` for the hall (`runs/relay-PR/commands.txt`; the group is the floor, the script the best case). Measured: guided claims, food eaten from claims, collapses per 1,000 NPC-ticks, and the price check (Spearman of claims against collapses across entries). The pass mark is set with the prediction (3a's: the step-2 group's collapses below the hall's; not met, `predictions.md` PR3-1).
- **3b, the nursery:** the step-2 group and, as the control, the hall, seeded into the same world (`scripts/pr_nursery.py`, which reruns the first scratch run exactly; 20,000 then 60,000 ticks): does prayer use (answered prayers per 1,000 by generation) survive selection, and at what cost in collapses.
- **Then** 4D after card PR-a, and the 3D check (R6) at the item's end.

## Status

| Step | State |
|---|---|
| 1 | in progress (relay item PR, leg-20261211-020236; b127ee3, 677afbf and the review fixes): 2D passed (held-out 5.10 at generation 153 with `--fresh-seeds`, confirmed 5.28 on 16 held-out scenarios, `snapshots/pr-step1-f5-2d`; RELATIONSHIPS "Prayer"). 4D not passed: best 0.70 after 60 generations at 150 secrets, 8 fresh scenarios, mutation scale 0.15 (`snapshots/pr-step1-d8s2-4d`); the fresh review's U1, U3, U4, U5, U9 tested; then (leg-20261211-040357) U6, U7, U11, the excess rerun with the fixed null, a near-only score and gain probes (PR1-46 to PR1-67): the 4D brains follow on one axis through a mixed channel (RELATIONSHIPS "Prayer"); the neuroevolution expert's last attempt, block mutation (`--blocks`), missed once fixed (best 1.16 at 150 secrets, `snapshots/pr-step1-km2-4d`; PR1-72 to PR1-74). 4D waiting on 5zorro (card PR-a); the 3D check (R6) |
| 2-3 | step 2 passed in 2D (leg-20261211-070401): 3.39 on 16 held-out scenarios (pass mark 3.3, half the script's 6.56), `snapshots/pr-step2-p4-2d`, after `--parts moves` and a population of 80 keeping 20 (RELATIONSHIPS "Prayer"; PR2-1 to PR2-28); collapses rose to ~3 per 1,000 and claims are barely eaten. 4D step 2 waits on 4D step 1 (card PR-a). Step 3a ran (leg-20261211-070401): prayer doesn't pay at the world's own secret rate; the step-2 group collapses 37x the hall over 1,200 ticks, the script 4x (RELATIONSHIPS "Prayer"; PR3-1, PR3-2). Slow thinking's checks ran (leg-20261211-090403): no policy pays in any setting tried; the cost is shrine stink and walks (RELATIONSHIPS "Prayer"; PR3-6 to PR3-27). Step 3b ran (leg-20261211-090403): prayer use is selected away slowly over 60,000 ticks (answered 2.11 to 0.32 per 1,000). The fresh list's checks ran with a claim-specific best case (leg-20261211-100402; the old eat rule carried most of the earlier cost): prayer pays a rare, hunger-gated pray-er (-7% to -11% collapses) and nobody when all pray; poorer foraging doesn't change that, more secrets bring shrine stink (RELATIONSHIPS "Prayer"; PR3-28 to PR3-41). Waiting on 5zorro (card PR-b: the secrets' economics, world rules; card PR-c: steps 1-2's pass marks, which the fix moved). 3b measured the foraging cost (collapses 6.55 to 0.41 against the hall's 0.42 to 0.17) but not whether claims feed the brains (step 1's group ate 6.5% of a claim's food within 10 ticks, step 2's 0.5%, the script ~30-50%): still open |
