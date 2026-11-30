"""The result, and the one line a chat model gets."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Optional

__all__ = ["Weather", "WMO", "c_to_f"]

# WMO weather interpretation codes used by Open-Meteo
WMO: Dict[int, Dict[str, str]] = {}
for codes, en, zh in [
    ((0,), "clear", "晴"), ((1,), "mostly clear", "大致晴"), ((2,), "partly cloudy", "多云"), ((3,), "overcast", "阴"),
    ((45, 48), "fog", "有雾"), ((51, 53, 55), "drizzle", "毛毛雨"), ((56, 57), "freezing drizzle", "冻毛毛雨"),
    ((61,), "light rain", "小雨"), ((63,), "rain", "中雨"), ((65,), "heavy rain", "大雨"), ((66, 67), "freezing rain", "冻雨"),
    ((71,), "light snow", "小雪"), ((73,), "snow", "中雪"), ((75,), "heavy snow", "大雪"), ((77,), "snow grains", "米雪"),
    ((80, 81), "showers", "阵雨"), ((82,), "heavy showers", "大阵雨"), ((85,), "snow showers", "阵雪"),
    ((86,), "heavy snow showers", "大阵雪"), ((95,), "thunderstorm", "雷雨"), ((96, 99), "thunderstorm with hail", "雷雨带冰雹"),
]:
    for c in codes:
        WMO[c] = {"en": en, "zh": zh}


def c_to_f(c: float) -> float:
    return c * 9 / 5 + 32


@dataclass(frozen=True)
class Weather:
    place: str
    temp_c: Optional[float]
    feels_c: Optional[float]
    observed: bool                     # True = measured at a station, False = model estimate
    at: datetime                       # when the "now" values are from
    sky: Optional[int] = None          # WMO code
    wind_kmh: Optional[float] = None
    high_c: Optional[float] = None
    low_c: Optional[float] = None
    rain_pct: Optional[int] = None
    station: Optional[str] = None

    def line(self, lang: str = "en", unit: str = "C", tz=None, for_model: bool = True) -> str:
        """`[Weather] Harbor City now 4°C (feels like -1°C), overcast; today -2–6°C, 40% chance of rain (station reading at 08:47).`"""
        zh, f = lang == "zh", unit.upper() == "F"
        deg = lambda c: f"{round(c_to_f(c) if f else c)}°{'F' if f else 'C'}"  # noqa: E731
        when = self.at.astimezone(tz) if tz else self.at.astimezone()
        head = f"{self.place} 现在 " if zh else f"{self.place} now "
        main = head + deg(self.temp_c) if self.temp_c is not None else self.place
        # Only mention "feels like" when it really differs (2 °C ≈ 4 °F)
        if self.feels_c is not None and self.temp_c is not None and abs(self.feels_c - self.temp_c) >= 2:
            main += f"（体感 {deg(self.feels_c)}）" if zh else f" (feels like {deg(self.feels_c)})"
        parts = [main]
        if self.sky is not None and self.sky in WMO:
            parts.append(WMO[self.sky]["zh" if zh else "en"])
        if self.wind_kmh is not None and self.wind_kmh >= 20:
            w = f"{round(self.wind_kmh / 1.609)} mph" if f else f"{round(self.wind_kmh)} km/h"
            parts.append(f"风挺大（{w}）" if zh else f"windy ({w})")
        tail = []
        if self.high_c is not None and self.low_c is not None:
            span = f"{deg(self.low_c)[:-2]}–{deg(self.high_c)}"
            tail.append(f"今天 {span}" if zh else f"today {span}")
        if self.rain_pct:
            tail.append(f"降水概率 {self.rain_pct}%" if zh else f"{self.rain_pct}% chance of rain")
        src = (f"{when:%H:%M} 气象站实测" if self.observed else f"{when:%H:%M} 模型估算") if zh else \
              (f"station reading at {when:%H:%M}" if self.observed else f"model estimate at {when:%H:%M}")
        sep, end = ("，", "；") if zh else (", ", "; ")
        text = sep.join(parts) + (end + sep.join(tail) if tail else "")
        text = (f"【天气】{text}（{src}）。" if zh else f"[Weather] {text} ({src}).")
        if for_model:
            text += ("（她问起或者和穿衣出门有关时再提，不用每次都说；和她手机上看到的不一样时以她说的为准）" if zh else
                     " (Mention it only when the user asks or it matters for going out; if their phone says otherwise, trust them.)")
        return text
