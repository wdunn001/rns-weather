"""rns-weather backends: forward-geocode a place via the local Nominatim (.88),
then fetch a forecast from the US National Weather Service (api.weather.gov).

Nominatim is on the LAN (fast, private); NWS is an outbound HTTPS call (US only,
no key, but it REQUIRES a descriptive User-Agent or it 403s). Everything is
stdlib urllib, with no third-party HTTP dep.
"""
import json
import os
import urllib.parse
import urllib.request

NOMINATIM_URL = os.environ.get("NOMINATIM_URL", "http://192.168.1.88:8092").rstrip("/")
NWS_URL = os.environ.get("NWS_URL", "https://api.weather.gov").rstrip("/")
NWS_UA = os.environ.get("NWS_UA", "rns-weather/0.1 (reticulum; +https://github.com/wdunn001/rns-weather)")
HTTP_TIMEOUT = float(os.environ.get("WEATHER_TIMEOUT", "20"))


def _get_json(url, ua=None, timeout=HTTP_TIMEOUT):
    headers = {"User-Agent": ua or "rns-weather/0.1", "Accept": "application/json"}
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def geocode(q):
    """Place text -> {lat, lon, label} or None (via local Nominatim)."""
    qs = urllib.parse.urlencode({"q": q, "format": "json", "limit": "1"})
    try:
        rows = _get_json(f"{NOMINATIM_URL}/search?{qs}")
    except Exception:
        return None
    if not rows:
        return None
    r = rows[0]
    return {"lat": float(r["lat"]), "lon": float(r["lon"]),
            "label": r.get("display_name", q)}


def forecast(lat, lon, hourly=False, limit=14):
    """NWS forecast for a coordinate. Returns {place, lat, lon, periods:[...]} or None."""
    lat = round(float(lat), 4)
    lon = round(float(lon), 4)
    try:
        pts = _get_json(f"{NWS_URL}/points/{lat},{lon}", ua=NWS_UA)
    except Exception:
        return None
    props = pts.get("properties", {})
    fc_url = props.get("forecastHourly") if hourly else props.get("forecast")
    if not fc_url:
        return None
    rel = props.get("relativeLocation", {}).get("properties", {})
    place = None
    if rel.get("city"):
        place = f"{rel['city']}, {rel.get('state', '')}".strip().rstrip(",")
    try:
        fc = _get_json(fc_url, ua=NWS_UA)
    except Exception:
        return None
    periods = []
    for p in fc.get("properties", {}).get("periods", [])[:limit]:
        periods.append({
            "name": p.get("name"),
            "temp": p.get("temperature"),
            "unit": p.get("temperatureUnit"),
            "wind": (str(p.get("windSpeed", "")) + " " + str(p.get("windDirection", ""))).strip(),
            "short": p.get("shortForecast"),
            "detailed": p.get("detailedForecast"),
            "is_day": p.get("isDaytime"),
        })
    if not periods:
        return None
    out = {"place": place, "lat": lat, "lon": lon, "periods": periods}
    if props.get("timeZone"):
        out["tz"] = props["timeZone"]     # IANA tz -> caller can show local time
    return out


def health():
    """(nominatim_ok, nws_ok)."""
    nom = nws = False
    try:
        urllib.request.urlopen(urllib.request.Request(
            f"{NOMINATIM_URL}/search?q=test&format=json&limit=1",
            headers={"User-Agent": "rns-weather/0.1"}), timeout=8)
        nom = True
    except Exception:
        pass
    try:
        _get_json(f"{NWS_URL}/points/38.9,-77.0", ua=NWS_UA, timeout=10)
        nws = True
    except Exception:
        pass
    return {"nominatim": nom, "nws": nws}
