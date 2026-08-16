"""rns-weather MeshAPI service: geocode a place (local Nominatim) + fetch the NWS
forecast, answered over an authenticated RNS Link. Same shape as rns-geo."""
import argparse
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import RNS

from . import backends, manifest, protocol

ANNOUNCE_INTERVAL = 900
HEALTH_INTERVAL = 60
GLOBAL_CONCURRENCY = 6
PER_LINK_RPS = 1.0
PER_LINK_BURST = 4

_sem = threading.Semaphore(GLOBAL_CONCURRENCY)
_health = {"nominatim": False, "nws": False, "ok": False, "checked": 0}
_dest_hash_hex = None
_buckets = {}
_buckets_lock = threading.Lock()


def _allow(link_id):
    key = bytes(link_id) if link_id is not None else b"anon"
    now = time.time()
    with _buckets_lock:
        tokens, ts = _buckets.get(key, (PER_LINK_BURST, now))
        tokens = min(PER_LINK_BURST, tokens + (now - ts) * PER_LINK_RPS)
        if tokens >= 1.0:
            _buckets[key] = (tokens - 1.0, now)
            if len(_buckets) > 512:
                for k, (_, t) in list(_buckets.items()):
                    if now - t > 300:
                        _buckets.pop(k, None)
            return True
        _buckets[key] = (tokens, now)
        return False


def _dispatch(req):
    op = req.get("op")
    if op not in protocol.OPS:
        return protocol.err("bad_op", req)
    try:
        if op == protocol.OP_GEOCODE:
            g = backends.geocode(req.get("q", ""))
            return protocol.ok(g, req) if g else protocol.err("not_found", req)
        if op == protocol.OP_FORECAST:
            lat, lon, place = req.get("lat"), req.get("lon"), None
            if lat is None or lon is None:
                q = req.get("q")
                if not q:
                    return protocol.err("missing_field", req, "q or lat+lon")
                g = backends.geocode(q)
                if not g:
                    return protocol.err("geocode_failed", req)
                lat, lon, place = g["lat"], g["lon"], g["label"]
            fc = backends.forecast(lat, lon, bool(req.get("hourly")),
                                   min(int(req.get("limit", 14) or 14), 24))
            if not fc:
                return protocol.err("no_forecast", req, "no NWS coverage (US only) or upstream error")
            if not fc.get("place") and place:
                fc["place"] = place
            return protocol.ok(fc, req)
    except Exception as e:  # noqa: BLE001
        RNS.log(f"[rns-weather] backend error: {e}", RNS.LOG_DEBUG)
        return protocol.err("backend_error", req)
    return protocol.err("bad_op", req)


def on_request(path, data, request_id, link_id, remote_identity, requested_at):
    try:
        req = protocol.unpack(data)
    except Exception:
        return protocol.pack(protocol.err("bad_encoding"))
    if not isinstance(req, dict):
        return protocol.pack(protocol.err("bad_encoding"))
    if not _allow(link_id):
        return protocol.pack(protocol.err("rate_limited", req))
    if req.get("op") == protocol.MANIFEST_OP:
        return protocol.pack({"v": protocol.VERSION, "ok": True, "manifest": manifest.MANIFEST})
    if req.get("v") != protocol.VERSION:
        return protocol.pack(protocol.err("bad_version", req))
    with _sem:
        resp = _dispatch(req)
    if not _health.get("ok"):
        resp["degraded"] = True
    return protocol.pack(resp)


def _refresh_health():
    global _health
    st = backends.health()
    _health = {**st, "ok": bool(st.get("nws")), "checked": time.time()}


def _health_loop():
    while True:
        try:
            _refresh_health()
        except Exception:
            pass
        time.sleep(HEALTH_INTERVAL)


class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.rstrip("/") not in ("/healthz", ""):
            self.send_response(404)
            self.end_headers()
            return
        body = json.dumps({
            "ok": _health.get("ok", False),
            "nws": _health.get("nws", False),
            "nominatim": _health.get("nominatim", False),
            "dest_hash": _dest_hash_hex,
            "app": protocol.APP_NAME,
            "aspect": ".".join(protocol.ASPECTS),
        }).encode()
        self.send_response(200 if _health.get("ok") else 503)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def _start_healthz(port):
    srv = ThreadingHTTPServer(("0.0.0.0", port), _HealthHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    RNS.log(f"[rns-weather] healthz on :{port}")


def main():
    global _dest_hash_hex
    ap = argparse.ArgumentParser()
    ap.add_argument("--identity", default=os.path.expanduser("~/.rns_weather/identity"))
    ap.add_argument("--config", default=None)
    ap.add_argument("--healthz-port", type=int,
                    default=int(os.environ.get("HEALTHZ_PORT", "8216")))
    args = ap.parse_args()

    RNS.Reticulum(args.config)
    os.makedirs(os.path.dirname(args.identity), exist_ok=True)
    if os.path.isfile(args.identity):
        identity = RNS.Identity.from_file(args.identity)
    else:
        identity = RNS.Identity()
        identity.to_file(args.identity)

    dest = RNS.Destination(identity, RNS.Destination.IN, RNS.Destination.SINGLE,
                           protocol.APP_NAME, *protocol.ASPECTS)
    dest.register_request_handler(protocol.PATH, response_generator=on_request,
                                  allow=RNS.Destination.ALLOW_ALL)
    _dest_hash_hex = RNS.hexrep(dest.hash, delimit=False)
    manifest.MANIFEST["service"]["dest"] = _dest_hash_hex
    RNS.log(f"[rns-weather] serving as {RNS.prettyhexrep(dest.hash)}")
    print(f"rns-weather destination: {_dest_hash_hex}", flush=True)

    _refresh_health()
    threading.Thread(target=_health_loop, daemon=True).start()
    _start_healthz(args.healthz_port)

    while True:
        if _health.get("ok"):
            dest.announce()
            RNS.log("[rns-weather] announced")
        else:
            RNS.log("[rns-weather] NOT announcing -- NWS unreachable", RNS.LOG_WARNING)
        time.sleep(ANNOUNCE_INTERVAL)


if __name__ == "__main__":
    main()
