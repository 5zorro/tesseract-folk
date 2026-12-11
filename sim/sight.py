"""Wall sight (relay item WS; 5zorro on cards E1-a and SC1-a): axis rays, the sight model 5zorro decided on
2026-12-05 (card SC1-a, option a: "axis rays under the hood", N-dimensional), with no facing yet (a forager's
"almost 360 degree" cone). **The AI-LLM's design, vetoable** (docs/plan-wall-sense.md):

- one input per axis direction, in the order of `World.adjacent` (+1 then -1 along each axis in turn), 2 x dims;
- each ray steps out from the NPC's cell up to `Config.wall_sight` cells; the input is the wall's nearness,
  (range + 1 - k) / range for the first wall k cells away (1.0 next to it), 0.0 if no wall is in range;
- walls only (`Config.walls`): NPCs, creatures and food don't block a ray;
- last in the sense vector, so older brains widen at zero weight by appending (`Brain.widen`).

Both engines call `sense`, so they match exactly. Off by default (`wall_sight` 0: no inputs).
"""
from __future__ import annotations

import numpy as np


def check_settings(cfg) -> None:
    r = cfg.wall_sight
    if isinstance(r, bool) or int(r) != r or r < 0:
        raise ValueError(f"wall_sight must be a whole number of cells, 0 (off) or more, got {r!r}")


def inputs(cfg) -> int:
    """The sense's size: one ray per axis direction."""
    return 2 * cfg.dims if cfg.wall_sight else 0


def rays(wall: np.ndarray | None, size: int, pos: tuple, sight: int) -> np.ndarray:
    """Each ray's nearness to its first wall, in World.adjacent's order (+1 then -1 along each axis)."""
    dims = len(pos)
    out = np.zeros(2 * dims)
    if wall is None:
        return out
    for axis in range(dims):
        for j, sign in enumerate((1, -1)):
            p = list(pos)
            for k in range(1, sight + 1):
                p[axis] = (p[axis] + sign) % size
                if wall[tuple(p)]:
                    out[2 * axis + j] = (sight + 1 - k) / sight
                    break
    return out


def sense(sim, npc) -> np.ndarray:
    return rays(sim.world.wall, sim.cfg.size, tuple(int(v) for v in npc.pos), int(sim.cfg.wall_sight))
