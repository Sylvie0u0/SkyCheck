"""SkyCheck + Whereabouts: from "where the user is" to "the weather there".

    pip install git+https://github.com/Sylvie0u0/Whereabouts
    python examples/with_whereabouts.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT.parent / "Whereabouts")]

try:
    from whereabouts import RouteBook, Tracker
except ImportError:
    sys.exit("Install Whereabouts first: pip install git+https://github.com/Sylvie0u0/Whereabouts")

from fakeweb import FakeWeb  # noqa: E402  (swap for the real network: drop fetch=…)
from skycheck import SkyCheck, city_for  # noqa: E402

book = RouteBook("""
Maple Hall -> Library = 12 min walk
area: Campus = Maple Hall, Library, campus
area: Harbor City = Pier 9, downtown
""")
AREA_CITY = {"Campus": "Harbor City"}          # which real city each area is in

tracker = Tracker(book)
tracker.apply_marker("Library | studying | 2h")
st = tracker.current()

sky = SkyCheck("skycheck-demo (you@example.com)", fetch=FakeWeb())
city = city_for(st.destination or st.place, book, AREA_CITY)
sky.line(city)                                 # first turn: starts the lookup, returns None
time.sleep(0.2)
print(tracker.context_block())
print(sky.line(city))                          # next turn: the cached line
