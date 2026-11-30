"""The two free data sources, no API keys.

- **NWS** (api.weather.gov, US only): the latest *measured* observation from the nearest
  station, with the official wind chill / heat index as "feels like".
- **Open-Meteo**: geocoding, today's high / low / chance of rain, and a *modelled* "now"
  used when there is no recent station reading (outside the US, station offline, …).

Every function takes a `fetch(url, headers, timeout) -> dict` so tests run offline.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Callable, Dict, Optional, Tuple

Fetch = Callable[[str, Dict[str, str], float], dict]

GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
NWS = "https://api.weather.gov"


class HTTPError(Exception):
    def __init__(self, status: int, url: str) -> None:
        super().__init__(f"HTTP {status} for {url}")
        self.status = status


def http_json(url: str, headers: Dict[str, str], timeout: float) -> dict:
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:   # noqa: S310 (fixed https hosts)
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise HTTPError(e.code, url) from None


def _url(base: str, **params) -> str:
    return f"{base}?{urllib.parse.urlencode(params)}"


def geocode(city: str, fetch: Fetch, country: Optional[str] = None, timeout: float = 8) -> Optional[Tuple[float, float]]:
    """City name -> (lat, lon) via Open-Meteo, or None."""
    params = {"name": city, "count": 1, "language": "en", "format": "json"}
    if country:
        params["countryCode"] = country
    res = fetch(_url(GEOCODE, **params), {}, timeout).get("results") or []
    return (float(res[0]["latitude"]), float(res[0]["longitude"])) if res else None


def forecast(lat: float, lon: float, fetch: Fetch, timeout: float = 8) -> dict:
    """Open-Meteo current + today's daily values (metric)."""
    return fetch(_url(FORECAST, latitude=round(lat, 4), longitude=round(lon, 4), timezone="auto", forecast_days=1,
                      current="temperature_2m,apparent_temperature,weather_code,wind_speed_10m,precipitation",
                      daily="temperature_2m_max,temperature_2m_min,precipitation_probability_max"), {}, timeout)


def nws_station(lat: float, lon: float, fetch: Fetch, user_agent: str, timeout: float = 8) -> Optional[str]:
    """Nearest NWS observation station id for a US point (e.g. 'KJFK'), or None."""
    headers = {"User-Agent": user_agent, "Accept": "application/geo+json"}
    try:
        point = fetch(f"{NWS}/points/{lat:.4f},{lon:.4f}", headers, timeout)
    except HTTPError:
        return None                                    # 404 outside the US
    url = (point.get("properties") or {}).get("observationStations")
    if not url:
        return None
    feats = fetch(url, headers, timeout).get("features") or []
    return ((feats[0].get("properties") or {}).get("stationIdentifier")) if feats else None


def nws_latest(station: str, fetch: Fetch, user_agent: str, max_age_s: float = 2 * 3600,
               now: Optional[datetime] = None, timeout: float = 8) -> Optional[dict]:
    """Latest measured observation: {'temp_c', 'feels_c', 'wind_kmh', 'at', 'station'} or None if missing / too old."""
    headers = {"User-Agent": user_agent, "Accept": "application/geo+json"}
    try:
        p = fetch(f"{NWS}/stations/{station}/observations/latest", headers, timeout).get("properties") or {}
    except HTTPError:
        return None
    val = lambda k: (p.get(k) or {}).get("value")  # noqa: E731
    t = val("temperature")
    if t is None or not p.get("timestamp"):
        return None
    at = datetime.fromisoformat(str(p["timestamp"]).replace("Z", "+00:00"))
    if ((now or datetime.now(timezone.utc)) - at).total_seconds() > max_age_s:
        return None
    feels = val("windChill")
    if feels is None:
        feels = val("heatIndex")
    return {"temp_c": float(t), "feels_c": None if feels is None else float(feels),
            "wind_kmh": val("windSpeed"), "at": at, "station": station}
