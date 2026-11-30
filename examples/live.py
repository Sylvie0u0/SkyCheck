"""Real network.  python examples/live.py "New York"   (station readings only exist in the US)"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from skycheck import SkyCheck  # noqa: E402

city = sys.argv[1] if len(sys.argv) > 1 else "New York"
# Put your own app name and contact here (api.weather.gov asks for one).
sky = SkyCheck("skycheck-example (https://github.com/Sylvie0u0/SkyCheck)", log=print)
w = sky.get(city)
print(w.line(for_model=False) if w else f"No weather for {city}.")
