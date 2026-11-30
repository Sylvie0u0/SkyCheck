from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import pytest

from fakeweb import FakeWeb
from skycheck import SkyCheck, Weather, city_for

UA = "skycheck-tests (test@example.com)"


def make(web=None, **kw):
    web = web or FakeWeb()
    return SkyCheck(UA, fetch=web, **kw), web


def test_station_reading_wins_over_the_model():
    sky, _ = make()
    w = sky.get("Harbor City")
    assert w.observed and w.station == "KTEST"
    assert (w.temp_c, w.feels_c) == (4.4, -0.6)           # measured, official wind chill
    assert (w.low_c, w.high_c, w.rain_pct, w.sky) == (-1.9, 6.8, 40, 3)


def test_old_station_reading_falls_back_to_model():
    sky, _ = make(FakeWeb(obs_age_min=180))
    w = sky.get("Harbor City")
    assert not w.observed and w.temp_c == 6.2 and w.feels_c == 1.0


def test_outside_the_us_uses_the_model():
    sky, web = make(FakeWeb(us=False))
    w = sky.get("Lisbon")
    assert not w.observed and w.temp_c == 6.2
    assert not any("observations" in u for u in web.calls)


def test_unknown_city_and_network_errors_are_none():
    sky, _ = make()
    assert sky.get("Atlantis") is None

    def broken(url, headers, timeout):
        raise OSError("offline")
    assert SkyCheck(UA, fetch=broken).get("Harbor City") is None


def test_lines_en_zh_and_fahrenheit():
    sky, _ = make()
    w = sky.get("Harbor City")
    tz = timezone(timedelta(hours=-5))
    en = w.line(tz=tz, for_model=False)
    assert en.startswith("[Weather] Harbor City now 4°C (feels like -1°C), overcast, windy (26 km/h); today -2–7°C, 40% chance of rain (station reading at ")
    zh = w.line("zh", tz=tz)
    assert zh.startswith("【天气】Harbor City 现在 4°C（体感 -1°C），阴，风挺大（26 km/h）；今天 -2–7°C，降水概率 40%（") and "气象站实测" in zh
    assert "以她说的为准" in zh
    f = w.line(unit="F", for_model=False)
    assert "now 40°F (feels like 31°F)" in f and "windy (16 mph)" in f and "today 29–44°F" in f


def test_feels_like_only_when_it_differs():
    w = Weather("X", 10.0, 11.0, True, datetime.now(timezone.utc))
    assert "feels" not in w.line(for_model=False)


def test_coords_and_stations_are_cached():
    sky, web = make()
    sky.get("Harbor City")
    n = len(web.calls)
    sky.get("Harbor City")
    assert sum("geocoding" in u for u in web.calls) == 1
    assert sum(u.endswith("/stations") for u in web.calls) == 1
    assert len(web.calls) == n + 2                          # forecast + latest observation only


def test_line_is_non_blocking_and_respects_ttl_and_max_age():
    clock = [1000.0]
    sky, web = make(clock=lambda: clock[0], ttl=20 * 60, max_age=45 * 60)
    assert sky.line("Harbor City") is None                   # first call: starts the fetch
    for _ in range(100):
        if sky.cached("Harbor City"):
            break
        time.sleep(0.01)
    assert sky.line("Harbor City").startswith("[Weather] Harbor City")
    n = len(web.calls)
    clock[0] += 10 * 60                                      # fresh: no new request
    sky.line("Harbor City")
    time.sleep(0.05)
    assert len(web.calls) == n
    clock[0] += 50 * 60                                      # too old to show, refresh starts
    assert sky.cached("Harbor City") is None


def test_user_agent_required():
    with pytest.raises(ValueError):
        SkyCheck("")


class Book:
    """Stands in for whereabouts.RouteBook (only match / area_of are used)."""
    def match(self, s):
        return {"dorm": "Maple Hall", "the library": "Library"}.get(s)

    def area_of(self, s):
        return {"dorm": "Campus", "the library": "Campus", "pier 9": "Harbor City"}.get(s)


def test_city_for():
    book = Book()
    assert city_for("dorm", book, {"Campus": "Seattle"}) == "Seattle"
    assert city_for("pier 9", book) == "Harbor City"                # unmapped area: used as is
    assert city_for("Lisbon", book, cities=["Lisbon"]) == "Lisbon"
    assert city_for("nowhere", book) is None
    assert city_for(None) is None
