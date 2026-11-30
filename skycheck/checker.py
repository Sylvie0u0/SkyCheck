"""SkyCheck: "what's the weather where the user is", cached and safe to call on every chat turn.

- `get(city)` fetches now (blocking) and caches for `ttl` (default 20 min).
- `line(city)` never blocks: it returns the cached line if it is younger than `max_age`
  (default 45 min) and refreshes in a background thread when it is older than `ttl`.
  The first call for a city returns None and starts the fetch — fine for a chat reply.
- `city_for(place, book)` turns a free-text place ("the library", "dorm") into a city via a
  Whereabouts `RouteBook` (any object with `match()` and `area_of()` works), so only a
  city-level name is ever sent to the weather services.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from typing import Callable, Dict, Iterable, Optional, Tuple

from . import sources
from .report import Weather

__all__ = ["SkyCheck", "city_for"]


def city_for(place: Optional[str], book=None, area_city: Optional[Dict[str, str]] = None,
             cities: Iterable[str] = ()) -> Optional[str]:
    """Free-text place -> a city to look up.

    1. a place listed in `cities` is used as is ("Harbor City");
    2. otherwise its area from the route book, mapped through `area_city`
       ({"Campus": "Seattle"}); an unmapped area name is used as the city.
    """
    if not place:
        return None
    known = (book.match(place) if book is not None else None) or place.strip()
    if known in set(cities):
        return known
    area = book.area_of(place) if book is not None else None
    if area:
        return (area_city or {}).get(area, area)
    return None


class SkyCheck:
    def __init__(self, user_agent: str, lang: str = "en", unit: str = "C", country: Optional[str] = None,
                 ttl: float = 20 * 60, max_age: float = 45 * 60, observation_max_age: float = 2 * 3600,
                 fetch: Optional[sources.Fetch] = None, clock: Callable[[], float] = time.time,
                 log: Optional[Callable[[str], None]] = None) -> None:
        if not user_agent:
            raise ValueError("api.weather.gov asks for a User-Agent that identifies your app, e.g. 'my-app (me@example.com)'")
        self.user_agent, self.lang, self.unit, self.country = user_agent, lang, unit, country
        self.ttl, self.max_age, self.obs_max_age = ttl, max_age, observation_max_age
        self.fetch = fetch or sources.http_json
        self.clock = clock
        self.log = log or (lambda s: None)
        self._coords: Dict[str, Optional[Tuple[float, float]]] = {}
        self._stations: Dict[Tuple[float, float], Optional[str]] = {}
        self._cache: Dict[str, Tuple[float, Weather]] = {}
        self._busy: set = set()
        self._lock = threading.Lock()

    # ---------- blocking ----------
    def coords(self, city: str) -> Optional[Tuple[float, float]]:
        if city not in self._coords:
            self._coords[city] = sources.geocode(city, self.fetch, self.country)
        return self._coords[city]

    def get(self, city: str, coords: Optional[Tuple[float, float]] = None) -> Optional[Weather]:
        """Fetch now. Station reading first (US), model estimate otherwise. None if nothing worked."""
        try:
            ll = coords or self.coords(city)
            if not ll:
                return None
            fc = sources.forecast(ll[0], ll[1], self.fetch)
            obs = self._observation(ll)
            w = self._build(city, fc, obs)
            with self._lock:
                self._cache[city] = (self.clock(), w)
            self.log(w.line(self.lang, self.unit, for_model=False))
            return w
        except Exception as e:  # noqa: BLE001  weather is a nice-to-have; never break the chat
            self.log(f"weather lookup failed for {city}: {e}")
            return None

    def _observation(self, ll: Tuple[float, float]) -> Optional[dict]:
        try:
            if ll not in self._stations:
                self._stations[ll] = sources.nws_station(ll[0], ll[1], self.fetch, self.user_agent)
            sid = self._stations[ll]
            return sources.nws_latest(sid, self.fetch, self.user_agent, self.obs_max_age) if sid else None
        except Exception as e:  # noqa: BLE001
            self.log(f"no station reading, using the model estimate: {e}")
            return None

    @staticmethod
    def _build(city: str, fc: dict, obs: Optional[dict]) -> Weather:
        cur, day = fc.get("current") or {}, fc.get("daily") or {}
        first = lambda k: (day.get(k) or [None])[0]  # noqa: E731
        if obs:
            temp, feels, at, wind = obs["temp_c"], obs.get("feels_c"), obs["at"], obs.get("wind_kmh")
        else:
            temp, feels, at = cur.get("temperature_2m"), cur.get("apparent_temperature"), datetime.now(timezone.utc)
            wind = None
        if wind is None:
            wind = cur.get("wind_speed_10m")
        code = cur.get("weather_code")
        return Weather(place=city, temp_c=temp, feels_c=feels, observed=bool(obs), at=at,
                       sky=int(code) if code is not None else None, wind_kmh=wind,
                       high_c=first("temperature_2m_max"), low_c=first("temperature_2m_min"),
                       rain_pct=first("precipitation_probability_max"), station=obs.get("station") if obs else None)

    # ---------- non-blocking, for every chat turn ----------
    def cached(self, city: str) -> Optional[Weather]:
        hit = self._cache.get(city)
        return hit[1] if hit and self.clock() - hit[0] < self.max_age else None

    def refresh_in_background(self, city: str) -> None:
        with self._lock:
            hit = self._cache.get(city)
            if city in self._busy or (hit and self.clock() - hit[0] < self.ttl):
                return
            self._busy.add(city)

        def run() -> None:
            try:
                self.get(city)
            finally:
                with self._lock:
                    self._busy.discard(city)

        threading.Thread(target=run, name=f"skycheck-{city}", daemon=True).start()

    def line(self, city: Optional[str], tz=None) -> Optional[str]:
        """The line for the system prompt, or None (unknown city / nothing fresh yet)."""
        if not city:
            return None
        w = self.cached(city)                 # read first, so this call never waits on the refresh
        self.refresh_in_background(city)
        return w.line(self.lang, self.unit, tz=tz) if w else None
