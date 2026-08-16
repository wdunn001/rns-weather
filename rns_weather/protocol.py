"""Wire protocol for rns-weather. Compact umsgpack over an RNS Link request
handler, same shape as rns-geo/rns-wiki. umsgpack is pip-installed explicitly in
the service image (not reliably importable from an RNS install)."""
import umsgpack

APP_NAME = "rnsweather"
ASPECTS = ("query",)
PATH = "q"
VERSION = 1

OP_FORECAST = "fc"     # {q | lat+lon, hourly?, limit?} -> {place,lat,lon,periods:[...]}
OP_GEOCODE = "geo"     # {q}                            -> {lat,lon,label}
OPS = frozenset((OP_FORECAST, OP_GEOCODE))

MANIFEST_OP = "__manifest__"


def pack(obj):
    return umsgpack.packb(obj)


def unpack(data):
    return umsgpack.unpackb(data)


def ok(payload, req=None):
    d = {"v": VERSION, "ok": True}
    d.update(payload)
    if req is not None and "id" in req:
        d["id"] = req["id"]
    return d


def err(code, req=None, msg=None):
    d = {"v": VERSION, "ok": False, "err": code}
    if msg:
        d["msg"] = msg
    if req is not None and isinstance(req, dict) and "id" in req:
        d["id"] = req["id"]
    return d
