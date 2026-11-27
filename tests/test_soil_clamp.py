"""A cell with slightly negative soil (float32 rounding) must not make food grow
out of nothing (gotchas, 2026-11-26: soil -14 in one tick, the density queue)."""
import numpy as np
import pytest

from sim import Config, Simulation
from sim.reference import ReferenceSimulation


@pytest.mark.parametrize("engine", [Simulation, ReferenceSimulation])
def test_negative_soil_grows_no_food(engine):
    sim = engine(Config(size=8, initial_npcs=0, min_population=0, seed=2, food_growth_rate=0.08,
                        soil_diffusion=0.0, poop_decompose_rate=0.0))
    w = sim.world
    cell = tuple(int(v) for v in np.argwhere(w.capacity.sum(axis=0) > 0.5)[0])
    w.food[(slice(None),) + cell] = 0.0
    w.soil[cell] = -1e-6
    sim.world_changed() if hasattr(sim, "world_changed") else None
    total = sim.total_mass()
    sim.step()
    assert float(w.soil[cell]) >= -1e-6 - 1e-12
    assert float(w.food[(slice(None),) + cell].sum()) <= 1e-9
    assert sim.total_mass() == pytest.approx(total, abs=1e-9)
