"""SkyCheck — the weather where the user is, measured when possible.

Station observations from the US National Weather Service first (real thermometer, official
wind chill / heat index), Open-Meteo's model as the fallback and for today's high / low / rain.
No API keys, standard library only, Python 3.9+. Works with Whereabouts for "where is the user".
"""
from __future__ import annotations

from .checker import SkyCheck, city_for
from .report import WMO, Weather, c_to_f

__version__ = "0.1.0"
__all__ = ["SkyCheck", "city_for", "Weather", "WMO", "c_to_f"]
