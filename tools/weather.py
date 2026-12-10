"""Northern Beaches weather for the post images (added 11 Dec 2026). Open-Meteo, free, no key; centred on Dee Why
like the site's weather strip. Context only: posts never say the weather caused delays.

now()      -> weather right now plus rain so far today (daily Reel, 7am story)
day(date)  -> a whole past day (9am group cards show yesterday)
Each returns {"kind": "storm"|"rain"|"hot"|"fine", "label": "Rain · 6 mm today", "emoji": "🌧️", "temp": 21}
or None if the weather couldn't be fetched (posts then go out without it)."""
import datetime as dt
import requests

URL = "https://api.open-meteo.com/v1/forecast"
LAT, LON = -33.75, 151.29
RAIN_CODES = set(range(51, 68)) | set(range(80, 83))
EMOJI = {"storm": "⛈️", "rain": "🌧️", "hot": "🥵", "fine": "☀️"}


def _get(params):
    p = {"latitude": LAT, "longitude": LON, "timezone": "Australia/Sydney", **params}
    r = requests.get(URL, params=p, timeout=20)
    r.raise_for_status()
    return r.json()


def classify(code, mm, temp_max):
    code = int(code or 0)
    if code >= 95:
        return "storm"
    if (mm or 0) >= 1 or code in RAIN_CODES:
        return "rain"
    if (temp_max or 0) >= 35:
        return "hot"
    return "fine"


def _label(kind, mm, temp, when):
    t = f"{round(temp)}°" if temp is not None else ""
    if kind == "storm":
        return f"Storms · {mm:.0f} mm {when}".strip()
    if kind == "rain":
        return f"Rain · {mm:.0f} mm {when}" if mm >= 1 else "Light rain"
    if kind == "hot":
        return f"Hot · {t}"
    return f"Fine · {t}"


def now(at=None):
    try:
        j = _get({"current": "temperature_2m,weather_code,precipitation",
                  "hourly": "precipitation,weather_code", "past_days": 1, "forecast_days": 1})
        c = j["current"]
        at = at or dt.datetime.fromisoformat(c["time"])
        today = at.strftime("%Y-%m-%d")
        hrs = j["hourly"]
        mm = sum(p or 0 for t, p in zip(hrs["time"], hrs["precipitation"]) if t.startswith(today) and t <= at.strftime("%Y-%m-%dT%H:%M"))
        code = max([c.get("weather_code") or 0] + [w or 0 for t, w in zip(hrs["time"], hrs["weather_code"])
                                                     if t.startswith(today) and at.strftime("%Y-%m-%dT%H") >= t[:13] >= (at - dt.timedelta(hours=3)).strftime("%Y-%m-%dT%H")])
        kind = classify(code, mm, c.get("temperature_2m"))
        return {"kind": kind, "label": _label(kind, mm, c.get("temperature_2m"), "today"), "emoji": EMOJI[kind],
                "temp": c.get("temperature_2m"), "mm": round(mm, 1)}
    except Exception as exc:   # never stop a post over the weather
        print("Weather not fetched:", type(exc).__name__, str(exc)[:120])
        return None


def day(date):
    try:
        j = _get({"daily": "weather_code,precipitation_sum,temperature_2m_max", "past_days": 7, "forecast_days": 1})
        d = j["daily"]
        i = d["time"].index(date.isoformat() if hasattr(date, "isoformat") else str(date))
        code, mm, tmax = d["weather_code"][i], d["precipitation_sum"][i] or 0, d["temperature_2m_max"][i]
        kind = classify(code, mm, tmax)
        return {"kind": kind, "label": _label(kind, mm, tmax, ""), "emoji": EMOJI[kind], "temp": tmax, "mm": round(mm, 1)}
    except Exception as exc:
        print("Weather not fetched:", type(exc).__name__, str(exc)[:120])
        return None
