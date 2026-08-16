"""MeshAPI 0.1 manifest for rns-weather. `dest` filled at runtime (server.main)."""
MANIFEST = {
    "meshapi": "0.1",
    "service": {
        "name": "rns-weather",
        "summary": "US weather forecasts over Reticulum",
        "description": ("Type a place; the service geocodes it with the station's own "
                        "map data and returns the US National Weather Service forecast "
                        "over an authenticated Reticulum Link. US locations only (NWS "
                        "coverage). No internet required on the asking end."),
        "app": "rnsweather",
        "aspect": "query",
        "path": "q",
        "dest": "",
        "encoding": "umsgpack",
        "source": "https://github.com/wdunn001/rns-weather",
    },
    "ops": [
        {"op": "fc", "summary": "Forecast for a place or coordinate", "auth": "none",
         "request": {
             "q": {"type": "str?", "desc": "place/address text (geocoded); use this OR lat+lon"},
             "lat": {"type": "float?", "desc": "latitude in decimal degrees"},
             "lon": {"type": "float?", "desc": "longitude in decimal degrees"},
             "hourly": {"type": "bool", "desc": "hourly instead of day/night periods (default false)"},
             "limit": {"type": "int<=24", "desc": "max forecast periods (default 14)"}},
         "response": {"place": "str", "lat": "float", "lon": "float", "tz": "str?",
                      "periods": "[{name,temp,unit,wind,short,detailed,is_day}]"}},
        {"op": "geo", "summary": "Forward-geocode a place to a coordinate", "auth": "none",
         "request": {"q": {"type": "str!", "desc": "free-text place/address query"}},
         "response": {"lat": "float", "lon": "float", "label": "str"}},
    ],
}
