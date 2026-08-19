# rns-weather

US weather forecasts over [Reticulum](https://reticulum.network). Type a place;
the service geocodes it with the station's own map data (a local Nominatim) and
returns the US [National Weather Service](https://www.weather.gov/documentation/services-web-api)
forecast over an authenticated Reticulum Link, rendered as NomadNet micron for a
human, or as structured data for a program. No internet required on the asking end.

US locations only (NWS coverage). Part of a family of small "data services over
Reticulum" that speak [MeshAPI](https://github.com/wdunn001/meshapi).

## How it works

```
NomadNet / MeshAPI client ──mesh──> rns-weather (fc / geo ops)
                                        │
                     place text ─> Nominatim (local, .88)  ─> lat/lon
                                        │
                             lat/lon ─> api.weather.gov (NWS) ─> forecast
```

- **`rns_weather.backends`** provides `geocode()` (local Nominatim) and `forecast()`
  (NWS `/points` -> forecast periods). Stdlib urllib only; NWS needs a descriptive
  User-Agent (set via `NWS_UA`).
- **`rns_weather.render`** renders a forecast as micron for the NomadNet node page.
- **`rns_weather.server`** is the MeshAPI controller (`fc`, `geo` ops, `__manifest__`).

## Configuration (env)

| var | default | meaning |
|-----|---------|---------|
| `NOMINATIM_URL` | `http://192.168.1.88:8092` | local geocoder |
| `NWS_URL` | `https://api.weather.gov` | NWS API base |
| `NWS_UA` | `rns-weather/0.1 (...)` | required NWS User-Agent |

MIT licensed.
