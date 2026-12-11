"""Wall sight (relay item WS; 5zorro on cards E1-a and SC1-a): axis rays, the sight model 5zorro decided on
2026-12-05 (card SC1-a, option a: "axis rays under the hood", N-dimensional), with no facing yet (a forager's
"almost 360 degree" cone). **The AI-LLM's design, vetoable** (docs/plan-wall-sense.md):

- one input per axis direction, in the order of `World.adjacent` (+1 then -1 along each axis in turn), 2 x dims;
- each ray steps out from the NPC's cell up to `Config.wall_sight` cells; the input is the wall's nearness,
  (range + 1 - k) / range for the first wall k cells away (1.0 next to it), 0.0 if no wall is in range;
- walls only (`Config.walls`): NPCs, creatures and food don't block a ray;
- last in the sense vector, so older brains widen at zero weight by appending (`Brain.widen`).

Both engines read one table of every cell's rays (`table`: the reference through `sense`, the array engine through
`sense_many`), so they match exactly. Off by default (`wall_sight` 0: no inputs).
"""
from __future__ import annotations

import numpy as np


def check_settings(cfg) -> None:
    """A snapshot's config is untrusted (docs/SAFETY.md section 4): a whole number, 0 (off) to size - 1 (a longer ray
    only crosses the world again)."""
    r = cfg.wall_sight
    if isinstance(r, bool) or not isinstance(r, (int, np.integer)) or not 0 <= r < cfg.size:
        raise ValueError(f"wall_sight must be a whole number of cells from 0 (off) to size - 1 ({cfg.size - 1}), "
                         f"got {r!r}")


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


def table(world, sight: int) -> np.ndarray:
    """Every cell's rays, (cells, 2 x dims) in flat cell order: built once a world, as walls never move (not saved; a
    loaded world rebuilds it). Both engines read it, so they match exactly."""
    if world._rays is None:                      # wall_sight is structural: one range a world
        cells = np.indices(world.shape).reshape(len(world.shape), -1).T
        world._rays = np.array([rays(world.wall, world.cfg.size, tuple(int(v) for v in c), sight) for c in cells])
    return world._rays


def sense(sim, npc) -> np.ndarray:
    pos = tuple(int(v) for v in npc.pos)
    return table(sim.world, int(sim.cfg.wall_sight))[int(np.ravel_multi_index(pos, sim.world.shape))]


def sense_many(world, sight: int, positions: np.ndarray) -> np.ndarray:
    """`sense` for many NPCs of one world: positions (n, dims) -> (n, 2 x dims)."""
    return table(world, sight)[world.flat(positions)]
