# SkyCheck

[![tests](https://github.com/Sylvie0u0/SkyCheck/actions/workflows/tests.yml/badge.svg)](https://github.com/Sylvie0u0/SkyCheck/actions/workflows/tests.yml)
![python](https://img.shields.io/badge/python-3.9%2B-blue)
![deps](https://img.shields.io/badge/dependencies-none-brightgreen)

**English** · [中文](#中文)

The weather where the user is — **measured when possible** — as one line for a chat model's system prompt.

```text
[Weather] Harbor City now 4°C (feels like -1°C), overcast, windy (26 km/h); today -2–7°C, 40% chance of rain (station reading at 08:47).
```

The advanced add-on to [Whereabouts](https://github.com/Sylvie0u0/Whereabouts): Whereabouts knows *where* the user is, SkyCheck knows what it's like *there*.

No API keys, standard library only, Python 3.9+.

## Why "measured"

An assistant said "it feels like 5° outside" while the user's phone said something else. The usual free
weather APIs give a **model estimate** for a grid cell, and every app computes "feels like" with
its own formula. So SkyCheck:

1. asks the **US National Weather Service** for the latest reading from the **nearest station** — a real thermometer — with the **official wind chill / heat index** as "feels like";
2. accepts that reading only if it is **less than 2 hours old**;
3. otherwise (outside the US, station offline, stale reading) falls back to **Open-Meteo**'s model;
4. always says which one it is and when: `station reading at 08:47` / `model estimate at 09:10`;
5. tells the model: if the user's phone says otherwise, **trust the user**.

Today's high / low and chance of rain always come from Open-Meteo.

## Quick start

```bash
git clone https://github.com/Sylvie0u0/SkyCheck.git
cd SkyCheck
python examples/demo_offline.py     # no network needed
python examples/live.py "New York"  # real data
pip install pytest && pytest        # tests run offline against a fake web
```

## Use

```python
from skycheck import SkyCheck

sky = SkyCheck("my-app (me@example.com)", lang="en", unit="C")   # lang="zh", unit="F" also work

w = sky.get("New York")          # blocking; returns a Weather or None
w.observed, w.temp_c, w.feels_c, w.station

# In a chat loop: never blocks, safe to call every turn
line = sky.line("New York")      # None on the very first call (lookup starts in the background)
if line:
    system_prompt += "\n" + line
```

Caching, so a chat that runs all day stays polite to free services:

| setting | default | meaning |
|---|---|---|
| `ttl` | 20 min | refresh in the background after this |
| `max_age` | 45 min | older than this is not shown at all |
| `observation_max_age` | 2 h | older station readings are ignored → model estimate |

Coordinates per city and the nearest station per location are cached too.

## With Whereabouts

Only a **city** is ever sent to the weather services. `city_for()` turns "the library" into one using a Whereabouts route book:

```python
from whereabouts import RouteBook, Tracker
from skycheck import SkyCheck, city_for

book = RouteBook(open("routes.txt").read())     # area: Campus = Maple Hall, Library, …
AREA_CITY = {"Campus": "Seattle"}               # which real city each area is in

st = tracker.current()
city = city_for(st.destination or st.place, book, AREA_CITY)
line = sky.line(city)
```

`city_for` only needs an object with `match()` and `area_of()`, so it works without Whereabouts too.
Full example: [`examples/with_whereabouts.py`](examples/with_whereabouts.py).

## Notes

- api.weather.gov asks every client for a `User-Agent` that identifies the app and a contact; the constructor requires one.
- Station readings exist only in the US. Elsewhere you always get the model estimate, clearly labelled.
- Weather is a nice-to-have: any network or parsing error is logged (`log=print`) and returns `None`; it never breaks the chat.

## License

[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) — free to use, modify and share with attribution; no commercial use. See [LICENSE](LICENSE).

---

## 中文

**她那里现在的天气，尽量用实测的**，整理成一行给聊天模型的 system prompt：

```text
【天气】Harbor City 现在 4°C（体感 -1°C），阴，风挺大（26 km/h）；今天 -2–7°C，降水概率 40%（08:47 气象站实测）。
```

是 [Whereabouts](https://github.com/Sylvie0u0/Whereabouts) 的进阶版：Whereabouts 知道她**在哪**，SkyCheck 知道**那里**现在怎么样。

不用 API key，只用标准库，Python 3.9+。

### 为什么要"实测"

AI 说"外面体感五度"，和她手机上看到的对不上。常见的免费天气接口给的是一个网格的**模型估算**，"体感温度"每家的公式也不一样。所以 SkyCheck：

1. 先问**美国国家气象局（NWS）**：离她**最近的气象站**最新一次**实测**温度，"体感"用官方的风寒 / 热指数；
2. 实测超过 **2 小时**就不用；
3. 查不到（美国以外、气象站没数据、太旧）就退回 **Open-Meteo** 的模型估算；
4. 每次都写明是哪一种、几点的：`08:47 气象站实测` / `09:10 模型估算`；
5. 告诉模型：和她手机上不一样时，**以她说的为准**。

今天的最高最低温、降水概率一直用 Open-Meteo 的。

### 跑起来

```bash
git clone https://github.com/Sylvie0u0/SkyCheck.git
cd SkyCheck
python examples/demo_offline.py     # 不联网也能看
python examples/live.py "New York"  # 真实数据
pip install pytest && pytest        # 测试用假的网络，不联网
```

### 怎么用

- `SkyCheck("你的应用名 (联系方式)", lang="zh", unit="C")`：`unit="F"` 就是华氏度。
- `get(城市)`：马上查，返回 `Weather` 或 `None`。
- `line(城市)`：给聊天每一轮用，**永远不卡**：有新鲜的就给，旧了在后台补查；第一次调用返回 `None`。
- 缓存：20 分钟后台刷新一次，超过 45 分钟的不给，气象站实测超过 2 小时不用；城市坐标、最近的气象站也会记住。

### 和 Whereabouts 一起用

发给天气服务的**只有城市名**，不会是她的精确位置。`city_for()` 用 Whereabouts 的路线表把"图书馆""宿舍"换成城市：片区 → 城市（`{"Campus": "Seattle"}`）。完整例子见 [`examples/with_whereabouts.py`](examples/with_whereabouts.py)。

### 说明

- api.weather.gov 要求每个程序带一个能认出是谁的 `User-Agent`（应用名 + 联系方式），不填会报错。
- 气象站实测只有美国有；别的地方都是模型估算，会写清楚。
- 天气只是锦上添花：网络或解析出错只会记一行日志、返回 `None`，不会影响聊天。

### 许可

[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)（署名-非商业性使用）：可以随便改、可以转发，但**要署名**、**不能商用**。详见 [LICENSE](LICENSE)。
