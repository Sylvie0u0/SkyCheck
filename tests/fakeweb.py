"""A fake web for tests and the offline demo: answers the URLs SkyCheck calls."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from skycheck.sources import HTTPError

CITIES = {"Harbor City": (40.7128, -74.0060), "Lisbon": (38.7223, -9.1393)}


class FakeWeb:
    def __init__(self, obs_age_min: float = 10, temp_c: float = 4.4, wind_chill: float = -0.6, us: bool = True,
                 model_temp: float = 6.2, model_feels: float = 1.0):
        self.obs_age_min, self.temp_c, self.wind_chill, self.us = obs_age_min, temp_c, wind_chill, us
        self.model_temp, self.model_feels = model_temp, model_feels
        self.calls = []

    def __call__(self, url, headers, timeout):
        self.calls.append(url)
        if "geocoding-api" in url:
            for name, (lat, lon) in CITIES.items():
                if "name=" + name.replace(" ", "+") in url:
                    return {"results": [{"name": name, "latitude": lat, "longitude": lon}]}
            return {}
        if "api.open-meteo.com" in url:
            return {"current": {"temperature_2m": self.model_temp, "apparent_temperature": self.model_feels,
                                "weather_code": 3, "wind_speed_10m": 24.0, "precipitation": 0},
                    "daily": {"temperature_2m_max": [6.8], "temperature_2m_min": [-1.9],
                              "precipitation_probability_max": [40]}}
        assert headers.get("User-Agent"), "NWS needs a User-Agent"
        if "/points/" in url:
            if not self.us:
                raise HTTPError(404, url)
            return {"properties": {"observationStations": "https://api.weather.gov/gridpoints/OKX/33,35/stations"}}
        if url.endswith("/stations"):
            return {"features": [{"properties": {"stationIdentifier": "KTEST"}}]}
        if url.endswith("/observations/latest"):
            at = datetime.now(timezone.utc) - timedelta(minutes=self.obs_age_min)
            return {"properties": {"timestamp": at.isoformat().replace("+00:00", "Z"),
                                   "temperature": {"value": self.temp_c}, "windChill": {"value": self.wind_chill},
                                   "heatIndex": {"value": None}, "windSpeed": {"value": 26.0}}}
        raise AssertionError(f"unexpected URL {url}")
