"""The N-dimensional world.

Every field is a NumPy array of shape (size,) * dims, so the same code runs
in 2D for the prototype and 4D for 4D Miner. The world wraps around on every
axis (a torus), which avoids edge cases at the borders.

Mass is conserved across soil, food, and poop (plus whatever NPCs and the
deity are holding; see Simulation.total_mass). Stink and food scent are
signals, not mass.
"""
from __future__ import annotations

import numpy as np

from .config import Config

Pos = tuple[int, ...]


def wrapped_delta(a: Pos, b: Pos, size: int) -> np.ndarray:
    """Shortest vector from a to b on a wrapping world."""
    d = np.asarray(b) - np.asarray(a)
    return (d + size // 2) % size - size // 2


WALL_PATTERNS = ("", "border", "rooms")


# World.path_steps keeps at most this many distance maps. A cache bound, not a rule (a map is rebuilt the same
# when needed again, so results don't depend on it): with Config.post_moves every moved post and outhouse is a
# new target, and an unbounded cache grew without end (a 4D size-16 map is 256 KiB; precompact review 2026-12-08).
MAX_PATH_MAPS = 64


def wall_mask(cfg: Config) -> np.ndarray | None:
    """Config.walls as a boolean array over the cells (None without walls). A fixed pattern:
    no random draws, so every engine and every world with the same settings gets the same."""
    if cfg.walls not in WALL_PATTERNS:
        raise ValueError(f"walls must be one of {WALL_PATTERNS}, got {cfg.walls!r}")
    if not (isinstance(cfg.wall_door_width, (int, np.integer)) and cfg.wall_door_width >= 1):
        raise ValueError(f"wall_door_width must be a whole number, 1 or more, got {cfg.wall_door_width!r}")
    if not cfg.walls:
        return None
    idx = np.indices((cfg.size,) * cfg.dims)
    wall = (idx == 0).any(axis=0)
    if cfg.walls == "rooms":
        cross = idx[0] == cfg.size // 2
        if cfg.dims > 1:
            first = cfg.size // 4 - (cfg.wall_door_width - 1) // 2      # centred on size // 4 (an even
            last = first + cfg.wall_door_width - 1                         # width's extra cell on the + side)
            if first < 1 or last > cfg.size - 2:     # the door stays inside the border and leaves wall
                raise ValueError(f"wall_door_width {cfg.wall_door_width} is too wide for size {cfg.size}: "
                                 f"the door must fit between the border and the far wall")
            cross &= ~((idx[1] >= first) & (idx[1] < first + cfg.wall_door_width))
        wall |= cross
    if wall.all():
        raise ValueError("walls fill the whole world")
    return wall


def diffuse_mass(field: np.ndarray, rate, dims: int, first_axis: int, open_: np.ndarray | None = None) -> None:
    """Spread a mass field to its neighbors in place, conserving mass.

    Each neighbor pair along each axis exchanges rate / (2 * dims) of their
    difference, the same first-order mix with the neighbor mean as stink's
    `x += rate * (mean - x)`. The pairs are taken in three disjoint passes per
    axis (even-left pairs, odd-left pairs, then the wrap pair), so each pass is
    a set of separate transfers, and each uses the exact-transfer pattern: the
    right cell takes the flux, the left cell gives exactly what the right cell
    gained after rounding. `rate` is a number, or (World vs Batch) an array
    that broadcasts over the leading axes. Both engines call this, so they
    do the same operations in the same order. `open_` (walls, Config.walls): a
    boolean array over the cells; a pair with a wall in it exchanges nothing.
    """
    k = rate / (2 * dims)
    for axis in range(first_axis, first_axis + dims):
        size = field.shape[axis]
        if size < 2:
            continue
        for left, right in ((slice(0, size - 1, 2), slice(1, size, 2)),
                            (slice(1, size - 1, 2), slice(2, size, 2)),
                            (slice(size - 1, size), slice(0, 1))):
            li, ri = [slice(None)] * field.ndim, [slice(None)] * field.ndim
            li[axis], ri[axis] = left, right
            li, ri = tuple(li), tuple(ri)
            a, b = field[li], field[ri]            # views; the two never overlap
            if a.size == 0:
                continue
            before = b.copy()
            if open_ is None:
                b += k * (a - b)
            else:
                ls, rs = [slice(None)] * dims, [slice(None)] * dims
                ls[axis - first_axis], rs[axis - first_axis] = left, right
                b += k * (a - b) * (open_[tuple(ls)] & open_[tuple(rs)])
            a -= b - before


class World:
    def __init__(self, cfg: Config, rng: np.random.Generator):
        self.cfg = cfg
        cfg.check_sizes()                                  # before anything is allocated
        self.shape = (cfg.size,) * cfg.dims
        self.wall = wall_mask(cfg)                         # Config.walls; None without walls
        # Per cell, the share of its neighbours that are walls: fields reflect there.
        self.wall_share = (None if self.wall is None else
                           self._neighbor_mean(self.wall.astype(float)))
        self.open = None if self.wall is None else ~self.wall
        self._paths: dict[Pos, np.ndarray] = {}            # path_steps' cache (walls don't move; not saved)
        self._rays: np.ndarray | None = None               # sight.table's cache (Config.wall_sight; the same)
        self.soil = np.full(self.shape, cfg.initial_soil_per_cell, dtype=float)
        self.patch_centers: list[list[Pos]] = []          # per food type
        self.zones = np.empty(0)                           # set by _make_capacity
        self.capacity = self._make_capacity(rng)          # (types, *shape)
        self.food = self.capacity * cfg.initial_food_fraction
        if self.wall is not None:                          # walls hold nothing (before mass is counted)
            self.soil[self.wall] = 0.0
            self.capacity[:, self.wall] = 0.0
            self.food[:, self.wall] = 0.0
        self.poop = np.zeros(self.shape)
        self.stink = np.zeros(self.shape)
        self.quiet = None                                  # cells whose poop emits no stink (outhouses)
        self.scent = np.zeros_like(self.food)              # (types, *shape)
        self.pheromone = np.zeros(self.soil.shape)         # mating calls (Config.mate_sense)
        self.profiles = self._make_profiles()              # (types, nutrients)
        self.rich = np.argmax(self.profiles, axis=1)       # each food type's rich nutrient
        self.need_distance = self._make_need_distance()    # (nutrients, *shape)
        # Per-cell lookups, filled on first use (speed only; same values).
        self._adjacent: dict[Pos, tuple] = {}
        self._flat_neighbors: dict[Pos, np.ndarray] = {}
        self._serves, self._serves_zones = np.empty(0), None
        self.shrines: list[Pos] = [self.random_cell(rng) for _ in range(cfg.n_shrines)]

    # ----------------------------------------------------------------- setup
    def _make_capacity(self, rng: np.random.Generator) -> np.ndarray:
        """Each food type grows best in its own patches, so NPCs must travel.

        Also records the patch centers and the zone map (M2): zones[t][cell] is
        the index of the nearest type-t patch if the cell is in that patch's
        core (capacity at least `zone_core` of `food_capacity`), else -1.

        With `food_layout="shared"` (M2's control) every type grows in type 0's
        patches, scaled so each type keeps its total capacity: same food, but a
        balanced diet needs no travel. The rng draws are the same either way.
        """
        cfg = self.cfg
        if not (np.isfinite(cfg.scent_min_food) and cfg.scent_min_food >= 0):
            raise ValueError(f"scent_min_food must be a number >= 0, got {cfg.scent_min_food!r}")
        if not (np.isfinite(cfg.scent_floor) and cfg.scent_floor >= 0):
            raise ValueError(f"scent_floor must be a number >= 0, got {cfg.scent_floor!r}")
        for name in ("scent_diffusion", "stink_diffusion", "pheromone_diffusion",
                     "poop_diffusion", "soil_diffusion"):
            value = getattr(cfg, name)
            if not (np.isfinite(value) and 0 <= value <= 1):   # a mix with the neighbor mean
                raise ValueError(f"{name} must be within 0-1, got {value!r}")
        for name in ("scent_decay", "stink_decay", "pheromone_decay"):
            value = getattr(cfg, name)
            if not (np.isfinite(value) and 0 <= value <= 1):   # a fraction lost per tick
                raise ValueError(f"{name} must be within 0-1, got {value!r}")
        for name in ("scent_half", "pheromone_half"):          # s / (s + half): 0 gives 0/0
            value = getattr(cfg, name)
            if not (np.isfinite(value) and value > 0):
                raise ValueError(f"{name} must be a number > 0, got {value!r}")
        if not (np.isfinite(cfg.pheromone_emission) and cfg.pheromone_emission >= 0):
            raise ValueError(f"pheromone_emission must be a number >= 0, got {cfg.pheromone_emission!r}")
        if cfg.food_layout not in ("separate", "shared"):
            raise ValueError(f"food_layout must be 'separate' or 'shared', got {cfg.food_layout!r}")
        idx = np.indices(self.shape)
        caps, nearests, all_centers = [], [], []
        for _ in range(cfg.n_food_types):
            field = np.zeros(self.shape)
            centers, dists = [], []
            for _ in range(cfg.food_patches_per_type):
                center = rng.integers(0, cfg.size, cfg.dims)
                dist2 = np.zeros(self.shape)
                for axis in range(cfg.dims):
                    d = (idx[axis] - center[axis] + cfg.size // 2) % cfg.size - cfg.size // 2
                    dist2 += d.astype(float) ** 2
                field += np.exp(-dist2 / (2 * cfg.food_patch_radius ** 2))
                centers.append(tuple(int(c) for c in center))
                dists.append(dist2)
            field /= field.max()
            base = cfg.food_baseline_fraction
            caps.append((base + (1 - base) * field) * cfg.food_capacity)
            nearests.append(np.argmin(np.stack(dists), axis=0))
            all_centers.append(centers)
        shapes = caps                                      # zones follow the unscaled patches
        if cfg.food_layout == "shared":
            shapes = [caps[0]] * cfg.n_food_types
            caps = [caps[0] * (cap.sum() / caps[0].sum()) for cap in caps]
            nearests = [nearests[0]] * cfg.n_food_types
            all_centers = [list(all_centers[0]) for _ in range(cfg.n_food_types)]
        self.patch_centers = all_centers
        core = cfg.zone_core * cfg.food_capacity
        self.zones = np.stack([np.where(shape >= core, near, -1)
                               for shape, near in zip(shapes, nearests)])   # (types, *shape), int
        return np.stack(caps)

    def _make_profiles(self) -> np.ndarray:
        """Food type t is rich in nutrient t (mod n_nutrients), poor in the rest."""
        t, n = self.cfg.n_food_types, self.cfg.n_nutrients
        prof = np.full((t, n), 0.1)
        for i in range(t):
            prof[i, i % n] = 0.9
        return prof

    def _make_need_distance(self) -> np.ndarray:
        """Per nutrient: each cell's distance to the nearest patch center of a food
        rich in it (inf if no food is). Measurement only (M2's move-based metric)."""
        cfg = self.cfg
        idx = np.indices(self.shape)
        rich = self.rich
        out = np.full((cfg.n_nutrients,) + self.shape, np.inf)
        for t, centers in enumerate(self.patch_centers):
            for center in centers:
                dist2 = np.zeros(self.shape)
                for axis in range(cfg.dims):
                    d = (idx[axis] - center[axis] + cfg.size // 2) % cfg.size - cfg.size // 2
                    dist2 += d.astype(float) ** 2
                out[rich[t]] = np.minimum(out[rich[t]], np.sqrt(dist2))
        return out

    # ------------------------------------------------------------- per tick
    def step(self) -> None:
        cfg = self.cfg

        # Food grows toward its capacity, pulling mass out of the soil.
        room = np.clip(self.capacity - self.food, 0.0, None)
        # Soil clamped at 0 here: float32 rounding in the exact transfer below can leave a
        # cell a hair negative, and a negative soil turned factor and scale into a huge
        # positive growth (gotchas, 2026-11-26: soil -14 in one tick).
        avail = np.maximum(self.soil, 0.0)
        soil_factor = avail / (avail + cfg.soil_half_saturation)
        growth = cfg.food_growth_rate * room * soil_factor[None]
        total = growth.sum(axis=0)
        scale = np.minimum(1.0, avail / np.maximum(total, 1e-12))
        growth *= scale[None]
        # Exact transfers: the giver loses what the receiver actually gained after
        # rounding (a small step into a big pool can round away; plan-gpu-backend (archived; docs/RELATIONSHIPS.md)).
        before = self.food.copy()
        self.food += growth
        self.soil -= (self.food - before).sum(axis=0)

        # Poop slowly becomes soil again (fertilizer) and emits stink.
        decomposed = self.poop * cfg.poop_decompose_rate
        before = self.soil.copy()
        self.soil += decomposed
        self.poop -= self.soil - before
        if self.quiet is None:
            self.stink += self.poop * cfg.stink_emission
        else:                                              # outhouses emit nothing
            emitted = self.poop * cfg.stink_emission
            emitted[self.quiet] = 0.0
            self.stink += emitted

        # Poop and soil spread to neighbors (mass: exact pairwise transfers).
        if cfg.poop_diffusion:
            diffuse_mass(self.poop, cfg.poop_diffusion, cfg.dims, 0, self.open)
        if cfg.soil_diffusion:
            diffuse_mass(self.soil, cfg.soil_diffusion, cfg.dims, 0, self.open)

        # Stink spreads to neighbors and fades.
        self.stink += cfg.stink_diffusion * (self._spread_mean(self.stink) - self.stink)
        self.stink *= 1.0 - cfg.stink_decay

        # Food smells, in proportion to how much is there; the smell spreads the
        # same way but fades slower, so it reaches farther.
        if cfg.food_scent:
            # Only food beyond `scent_min_food` smells (the "meal scent"), so
            # crumbs don't pull NPCs toward them.
            self.scent += np.maximum(self.food - cfg.scent_min_food, 0.0) * cfg.scent_emission
            self.scent += cfg.scent_diffusion * (self._spread_mean(self.scent, first_axis=1)
                                                 - self.scent)
            self.scent *= 1.0 - cfg.scent_decay

        # Mating calls spread and fade like stink (callers add them before this).
        if cfg.mate_sense:
            self.pheromone += cfg.pheromone_diffusion * (self._spread_mean(self.pheromone)
                                                         - self.pheromone)
            self.pheromone *= 1.0 - cfg.pheromone_decay
        if self.wall is not None:                          # walls hold no smell
            self.stink[self.wall] = 0.0
            self.scent[:, self.wall] = 0.0
            self.pheromone[self.wall] = 0.0

    def _spread_mean(self, field: np.ndarray, first_axis: int = 0) -> np.ndarray:
        """The neighbour mean a field spreads toward; with walls, a wall neighbour counts as
        the cell's own value (the field reflects: nothing crosses a wall)."""
        mean = self._neighbor_mean(field, first_axis)
        return mean if self.wall is None else mean + field * self.wall_share

    def _neighbor_mean(self, field: np.ndarray, first_axis: int = 0) -> np.ndarray:
        """Mean of each cell's 2 * dims neighbors (fields may have leading non-space axes)."""
        dims = self.cfg.dims
        return sum(
            np.roll(field, shift, axis=first_axis + axis)
            for axis in range(dims)
            for shift in (1, -1)
        ) / (2 * dims)

    # -------------------------------------------------------------- helpers
    def random_cell(self, rng: np.random.Generator) -> Pos:
        """A random cell; with walls, one that lands on a wall moves to the next open cell
        in flat order (the same draws either way, so the keyed streams don't shift)."""
        pos = tuple(int(v) for v in rng.integers(0, self.cfg.size, self.cfg.dims))
        return pos if self.wall is None or not self.wall[pos] else self.open_cell(pos)

    def path_steps(self, target) -> np.ndarray:
        """Steps from every cell to `target` through open cells (wrapping where no wall stops it;
        -1 on walls and where the target can't be reached). Needs walls. Walls don't move, so each
        target's map is built once and cached, at most MAX_PATH_MAPS of them (Config.walk_around_walls;
        sim/work.py walk_action). Measured: 2.8 ms a map in 2D at size 32, 10.5 ms in 4D at size 16."""
        if self.wall is None:
            raise ValueError("path_steps needs walls (Config.walls)")
        target = tuple(int(v) for v in target)
        if target not in self._paths:
            if len(self._paths) >= MAX_PATH_MAPS:
                self._paths.clear()
            steps = np.full(self.shape, -1, dtype=np.int32)
            steps[target] = 0
            front = np.zeros(self.shape, dtype=bool)
            front[target] = True
            d = 0
            while front.any():                         # breadth first, one ring of cells at a time
                d += 1
                ring = np.zeros(self.shape, dtype=bool)
                for axis in range(self.cfg.dims):
                    for shift in (1, -1):
                        ring |= np.roll(front, shift, axis=axis)
                front = ring & self.open & (steps < 0)
                steps[front] = d
            self._paths[target] = steps
        return self._paths[target]

    def open_cell(self, pos: Pos) -> Pos:
        """`pos`, or the next cell after it in flat order (wrapping) that isn't a wall."""
        flat_wall = self.wall.reshape(-1)
        start = int(np.ravel_multi_index(pos, self.shape))
        order = np.roll(np.arange(flat_wall.size), -start)
        k = int(order[np.argmax(~flat_wall[order])])
        return tuple(int(v) for v in np.unravel_index(k, self.shape))

    def check_cell(self, pos) -> Pos:
        """`pos` as a tuple of ints, or ValueError if it isn't a cell of this world."""
        pos = tuple(int(c) for c in pos)
        if len(pos) != self.cfg.dims or not all(0 <= c < self.cfg.size for c in pos):
            raise ValueError(f"{pos} isn't a cell of this {self.cfg.dims}D world")
        return pos

    def blocked(self, pos: Pos) -> bool:
        """Whether a move into `pos` is refused (a wall)."""
        return self.wall is not None and bool(self.wall[pos])

    def neighbor(self, pos: Pos, axis: int, sign: int) -> Pos:
        p = list(pos)
        p[axis] = (p[axis] + sign) % self.cfg.size
        return tuple(p)

    def adjacent(self, pos: Pos) -> list[Pos]:
        """The 2 * dims cells one step away: +1 then -1 along each axis in turn."""
        cells = self._adjacent.get(pos)
        if cells is None:
            cells = self._adjacent[pos] = tuple(
                self.neighbor(pos, a, s) for a in range(self.cfg.dims) for s in (1, -1))
        return list(cells)

    def flat_neighbors(self, pos: Pos) -> np.ndarray:
        """adjacent(pos) as flat indices into a field's spatial axes, so one
        fancy-index reads every neighbor at once (sense() uses it)."""
        flat = self._flat_neighbors.get(pos)
        if flat is None:
            flat = self._flat_neighbors[pos] = np.ravel_multi_index(
                tuple(np.array(self.adjacent(pos)).T), self.shape)
        return flat

    def neighbor_table(self) -> np.ndarray:
        """flat_neighbors for every cell at once: (cells, 2 * dims), in the order
        of adjacent() (+1 then -1 along each axis). For the array engine."""
        dims, size = self.cfg.dims, self.cfg.size
        idx = np.indices(self.shape).reshape(dims, -1)
        cols = []
        for axis in range(dims):
            for sign in (1, -1):
                moved = idx.copy()
                moved[axis] = (moved[axis] + sign) % size
                cols.append(np.ravel_multi_index(tuple(moved), self.shape))
        return np.stack(cols, axis=1)

    def flat(self, positions: np.ndarray) -> np.ndarray:
        """Flat cell indices of an (n, dims) array of positions."""
        return np.ravel_multi_index(tuple(positions.T), self.shape)

    def food_at(self, pos: Pos) -> np.ndarray:
        """A view of every food type at one cell (writes go through)."""
        return self.food[(slice(None),) + pos]

    def zone_at(self, food_type: int, pos: Pos) -> int:
        """Index of the type-`food_type` patch whose core holds `pos`, or -1."""
        return int(self.zones[(food_type,) + pos])

    def serves(self, pos: Pos) -> np.ndarray:
        """Per nutrient: is `pos` inside the zone of a food type rich in it?"""
        return self.serves_table()[(slice(None),) + pos].copy()

    def serves_table(self) -> np.ndarray:
        """serves() for every cell: (nutrients, *shape). Built once; rebuilt if
        the zones are replaced (snapshots do that)."""
        if self._serves_zones is not self.zones:
            in_zone = self.zones >= 0
            self._serves = np.stack([in_zone[self.rich == k].any(axis=0)
                                     for k in range(self.cfg.n_nutrients)])
            self._serves_zones = self.zones
        return self._serves

    def scent_at(self, pos: Pos) -> np.ndarray:
        """The scent of every food type at one cell."""
        return self.scent[(slice(None),) + pos]

    def mass(self) -> float:
        """Summed in float64 whatever the arrays' width (float32 sums lose digits)."""
        return float(self.soil.sum(dtype=np.float64) + self.food.sum(dtype=np.float64)
                     + self.poop.sum(dtype=np.float64))

    def take_from_soil(self, amount: float) -> float:
        """Pull about `amount` evenly out of the soil (used to spawn new NPCs).
        Returns exactly what left the soil (0.0 if there isn't enough), so the
        newcomer's body can be that much."""
        total = self.soil.sum()
        if total < amount:
            return 0.0
        before = self.soil.copy()
        self.soil -= amount * self.soil / total
        return float((before - self.soil).sum(dtype=np.float64))
