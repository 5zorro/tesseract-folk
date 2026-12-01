"""o5b_calibrate's hand-built sandboxer (scripts/o5b_calibrate.py, plan-occupations O5b): only
founders run it, and a founder it lets go gets the engine's `stay` queue back (review fixes F4/F5,
2026-11-29, and the precompact review, 2026-11-30)."""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import o5b_calibrate as o5b  # noqa: E402  (importing it patches Batch.decide_all: a no-op unless SCRIPTED)


def test_only_founders_every_share_th_are_scripted(monkeypatch):
    monkeypatch.setattr(o5b, "SCRIPTED", True)
    monkeypatch.setattr(o5b, "FOUNDERS", 30)
    assert o5b.scripted(0) and o5b.scripted(25)
    assert not o5b.scripted(3)
    assert not o5b.scripted(30) and not o5b.scripted(35)   # newborns and top-ups come after the founders
    monkeypatch.setattr(o5b, "SCRIPTED", False)
    assert not o5b.scripted(0)                             # clonal worlds never run the script


def test_release_refills_only_held_slots_with_stay(monkeypatch):
    P = SimpleNamespace(queue=np.full((3, 3), 7, dtype=np.int64))
    stay = np.array([0, 0, 0])
    monkeypatch.setattr(o5b, "HELD", {1})
    o5b.release(P, 1, stay)
    o5b.release(P, 2, stay)
    assert P.queue[1].tolist() == [0, 0, 0]                # was steered: back to the engine's stay queue
    assert P.queue[2].tolist() == [7, 7, 7]                # never steered: untouched
