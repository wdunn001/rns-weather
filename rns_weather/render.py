"""Render an NWS forecast result as NomadNet micron (used by the node page)."""


def _esc(s):
    return str(s).replace("\\", "\\\\").replace("`", "\\`")


def forecast_micron(fc):
    """fc = backends.forecast(...) result -> micron body string."""
    out = []
    place = fc.get("place") or f"{fc['lat']}, {fc['lon']}"
    out.append("`F888" + _esc(place) + "`f")
    out.append("`F666" + f"{fc['lat']}, {fc['lon']}" + "`f")
    out.append("-")
    for p in fc.get("periods", []):
        temp = f"{p['temp']}°{p['unit']}" if p.get("temp") is not None else ""
        head = f">> {p.get('name', '')}"
        out.append(head)
        meta = "  ".join(x for x in [temp, p.get("wind", "")] if x)
        if meta:
            out.append("`F6cf" + _esc(meta) + "`f")
        if p.get("short"):
            out.append("`!" + _esc(p["short"]) + "`!")
        if p.get("detailed") and p["detailed"] != p.get("short"):
            out.append(_esc(p["detailed"]))
        out.append("")
    return "\n".join(out)
