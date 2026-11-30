"""No network: run SkyCheck against the fake web used by the tests.  python examples/demo_offline.py"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from fakeweb import FakeWeb  # noqa: E402
from skycheck import SkyCheck  # noqa: E402

sky = SkyCheck("skycheck-demo (you@example.com)", fetch=FakeWeb())
w = sky.get("Harbor City")
print(w.line(for_model=False))
print(w.line("zh"))
print(w.line(unit="F", for_model=False))

stale = SkyCheck("skycheck-demo", fetch=FakeWeb(obs_age_min=300)).get("Harbor City")
print(stale.line(for_model=False))          # station reading too old -> model estimate
