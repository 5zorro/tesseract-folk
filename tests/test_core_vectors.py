"""The Python side of the native core's checks (core/README.md, "Parity").

The C++ tests run in WSL (core/run_tests.sh); these keep the oracle's vector
writer honest from the normal test run: it runs, its plain loop agrees with
NumPy within rounding, and every case marked "the core is stricter" really is
one Python accepts.
"""
import importlib.util
import json
import math
import struct
from pathlib import Path

import numpy as np

from sim.brain import Brain

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("make_vectors", ROOT / "core" / "tools" / "make_vectors.py")
make_vectors = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_vectors)


def unbits(h: str) -> float:
    return struct.unpack("<d", struct.pack("<Q", int(h, 16)))[0]


def test_bits_round_trip():
    for x in (0.0, -0.0, 0.1, -2.5e-3, 5e-324, 1.7976931348623157e308):
        assert make_vectors.bits(x) == make_vectors.bits(unbits(make_vectors.bits(x)))
        assert math.copysign(1.0, unbits(make_vectors.bits(x))) == math.copysign(1.0, x)


def test_plain_loop_matches_numpy_within_rounding():
    rng = np.random.default_rng(1)
    for shape in ((20, 8, 6), (12, 0, 5)):
        brain = Brain.random(*shape, rng)
        x = rng.normal(0.0, 1.0, shape[0]).tolist()
        hidden = [math.tanh(p) for p in make_vectors.plain_pre(brain, x)] if brain.n_hidden else x
        plain = make_vectors.plain_out(brain, hidden)
        assert np.allclose(plain, brain.forward(np.asarray(x)), rtol=0, atol=1e-12)


def test_stricter_cases_are_accepted_by_python_and_the_rest_agree():
    for name, raw, why in make_vectors.loader_cases(np.random.default_rng(2)):
        accepted = make_vectors.python_accepts(raw)
        if why:
            assert accepted, f"{name}: marked stricter than Python, but Python rejects it"
        assert accepted == name.startswith("valid") or bool(why), f"{name}: Python's verdict changed"


def test_writer_runs_and_lists_every_section(tmp_path, monkeypatch):
    monkeypatch.setattr("sys.argv", ["make_vectors.py", "--out", str(tmp_path / "v")])
    make_vectors.main()
    lines = (tmp_path / "v" / "cases.txt").read_text().splitlines()
    kinds = {line.split(" ", 1)[0] for line in lines}
    assert {"edge", "case", "net", "weights", "input", "plain", "numpy", "loader"} <= kinds
    first = next(line for line in lines if line.startswith("case "))
    brain_file = tmp_path / "v" / first.split()[2]
    Brain.from_dict(json.loads(brain_file.read_text()))   # loads in Python too
