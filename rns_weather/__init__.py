"""rns-weather: US NWS forecasts over Reticulum. Geocode a place with the local
map data, return the National Weather Service forecast as micron or structured
data. MeshAPI service + NomadNet node."""
__version__ = "0.1.0"

from . import backends, render  # noqa: F401
