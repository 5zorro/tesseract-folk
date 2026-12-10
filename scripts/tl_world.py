"""The three-task world's rules, the one home of them (relay items O5s step 3 and TL; docs/plan-occupations.md
"O5s step 4"). A module with no side effects, so the task gym can build the world without importing
`o5s_test.py`, which patches `Batch.decide_all` and `sandbox.act` for its scripted arm.

- WORLD_SET: G2a's effort-0.5 world (zero food, two posts, five meal breaks, `sandbox_wage` 0.4,
  `sandbox_effort` 0.5) with the three task kinds on (per-NPC countdowns, the filler, the count-up).
- TL_SET: item LW's loiter rules and 4-tick countdowns, added after WORLD_SET to make the TL world.
"""
from __future__ import annotations

import argparse

import z_calibrate

WORLD_SET = ("wage_rule=pack,eat_pack_action=true,forced_share=0,initial_food_fraction=0,carry_body_ratio=1,"
             "post_pain=0.01,unemployment_dole=true,sandbox=true,sandbox_wage=0.4,sandbox_effort=0.5,"
             "sandbox_per_npc=true,sandbox_filler=true,sandbox_countup=true")
TL_SET = ("sandbox_task_ticks=4,walk_to_shift=false,sandbox_margin=1,post_moves=true,post_far_pain=0.02,"
          "post_far_distance=8")


def world_set(extra: str) -> str:
    """WORLD_SET with `extra`'s rules after it (a later key wins: `parse_overrides` reads left to right)."""
    return f"{WORLD_SET},{extra}" if extra else WORLD_SET


def world(scale: float, dims: int = 2, wage: float = 1.0, extra: str = "") -> dict:
    """The rules at hunger x`scale`, built as the race loop builds its worlds (`z_calibrate.world`)."""
    ns = argparse.Namespace(food=0.0, posts=2, wage=wage, meal_breaks=5, set=world_set(extra))
    return z_calibrate.world(dims, ns, scale)
