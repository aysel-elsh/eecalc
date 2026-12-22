"""Web front end for eecalc: an interactive page plus a small JSON API.

Pure ASGI with no dependencies, so eecalc itself stays dependency-free. Vercel
loads ``app`` from this file; run it locally with any ASGI server, e.g.
``uvicorn app:app --reload``.

API: ``GET /api/<calculator>?param=value``. Values accept SI prefixes ("4k7").
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.parse import parse_qs

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))

import eecalc as ee  # noqa: E402

PAGE = (ROOT / "site" / "index.html").read_bytes()


def _num(q: dict, key: str, default: float | None = None) -> float:
    if key not in q or q[key] == "":
        if default is None:
            raise ValueError(f"missing {key}")
        return default
    return ee.parse(q[key])


def _color(q):
    if q.get("bands"):
        c = ee.decode_bands(q["bands"])
    else:
        bands = int(q["band_count"]) if q.get("band_count") else None
        c = ee.encode_bands(_num(q, "value"), _num(q, "tol", 5.0), bands)
    return {
        "bands": list(c.bands),
        "ohms": c.ohms,
        "text": str(c),
        "range": f"{ee.fmt(c.min_ohms, 'Ω')} to {ee.fmt(c.max_ohms, 'Ω')}",
    }


def _trace(q):
    w = ee.trace_width(_num(q, "current"), _num(q, "rise", 10), _num(q, "oz", 1), q.get("layer", "external"))
    return {"width_mm": round(w.width_mm, 4), "width_mil": round(w.width_mil, 2), "layer": w.layer}


def _divider(q):
    vin, vout = _num(q, "vin"), _num(q, "vout")
    if not 0 < vout < vin:
        raise ValueError("Vout must be between 0 and Vin")
    p = ee.divider_pair(vout / vin, q.get("series", "E24"))
    return {
        "r_top": p.r_top,
        "r_bottom": p.r_bottom,
        "r_top_text": ee.fmt(p.r_top, "Ω"),
        "r_bottom_text": ee.fmt(p.r_bottom, "Ω"),
        "vout": round(vin * p.ratio, 4),
        "error_pct": round(p.error_pct, 3),
    }


def _led(q):
    r = ee.led_resistor(
        _num(q, "supply"), _num(q, "vf"), _num(q, "current", 0.02), int(_num(q, "count", 1))
    )
    return {
        "resistor_ohms": r.standard_ohms,
        "resistor_text": ee.fmt(r.standard_ohms, "Ω"),
        "current_text": ee.fmt(r.actual_current_a, "A"),
        "power_text": ee.fmt(r.resistor_power_w, "W"),
        "rating_w": r.suggested_rating_w,
    }


def _rc(q):
    p = ee.rc_for_cutoff(_num(q, "f"))
    return {
        "r_text": ee.fmt(p.r, "Ω"),
        "c_text": ee.fmt(p.c, "F"),
        "cutoff_text": ee.fmt(p.cutoff_hz, "Hz"),
        "error_pct": round(p.error_pct, 3),
    }


def _nearest(q):
    value, series = _num(q, "value"), q.get("series", "E24")
    v = ee.nearest(value, series)
    return {"value": v, "text": ee.fmt(v), "error_pct": round((v - value) / value * 100, 3)}


def _ldo(q):
    theta = _num(q, "theta_ja") if q.get("theta_ja") else None
    r = ee.linear_regulator(
        _num(q, "vin"), _num(q, "vout"), _num(q, "current"), _num(q, "iq", 0.0),
        theta, _num(q, "ambient", 25.0), _num(q, "tj_max", 125.0),
    )
    return {
        "dissipation_w": round(r.dissipation_w, 6),
        "dissipation_text": ee.fmt(r.dissipation_w, "W"),
        "efficiency_pct": round(r.efficiency_pct, 1),
        "junction_c": None if r.junction_temp_c is None else round(r.junction_temp_c, 1),
        "margin_c": None if r.margin_c is None else round(r.margin_c, 1),
        "ok": r.ok,
    }


def _buck(q):
    b = ee.buck_converter(
        _num(q, "vin"), _num(q, "vout"), _num(q, "current"), _num(q, "fsw", 500e3),
        _num(q, "ripple", 30.0) / 100, _num(q, "vripple") if q.get("vripple") else None,
    )
    return {
        "duty_pct": round(b.duty * 100, 1),
        "inductance_h": b.inductance_h,
        "inductance_text": ee.fmt(b.inductance_h, "H"),
        "ripple_text": ee.fmt(b.ripple_current_a, "A"),
        "peak_text": ee.fmt(b.peak_current_a, "A"),
        "cout_min_text": ee.fmt(b.min_output_capacitance_f, "F"),
    }


def _dbm(q):
    if q.get("dbm"):
        dbm = float(q["dbm"])
        w = ee.dbm_to_watts(dbm)
    else:
        w = _num(q, "watts")
        dbm = ee.watts_to_dbm(w)
    return {"dbm": round(dbm, 3), "watts": w, "watts_text": ee.fmt(w, "W")}


API = {
    "color": _color,
    "trace": _trace,
    "divider": _divider,
    "led": _led,
    "rc": _rc,
    "nearest": _nearest,
    "ldo": _ldo,
    "buck": _buck,
    "dbm": _dbm,
}


async def _send(send, status: int, body: bytes, content_type: str, cache: str) -> None:
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", content_type.encode()),
                (b"cache-control", cache.encode()),
                (b"access-control-allow-origin", b"*"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


async def app(scope, receive, send):
    if scope["type"] == "lifespan":
        while True:
            msg = await receive()
            if msg["type"] == "lifespan.startup":
                await send({"type": "lifespan.startup.complete"})
            elif msg["type"] == "lifespan.shutdown":
                await send({"type": "lifespan.shutdown.complete"})
                return
    if scope["type"] != "http":
        return

    path = scope["path"].rstrip("/") or "/"
    if path == "/":
        await _send(send, 200, PAGE, "text/html; charset=utf-8", "public, max-age=300")
        return
    if path.startswith("/api/") and path[5:] in API:
        query = {k: v[0] for k, v in parse_qs(scope.get("query_string", b"").decode()).items()}
        try:
            status, data = 200, API[path[5:]](query)
        except (ValueError, KeyError) as e:
            status, data = 400, {"error": str(e).strip("'")}
        body = json.dumps(data, ensure_ascii=False).encode()
        await _send(send, status, body, "application/json; charset=utf-8", "public, max-age=86400")
        return
    body = json.dumps({"error": "not found", "endpoints": [f"/api/{k}" for k in API]}).encode()
    await _send(send, 404, body, "application/json; charset=utf-8", "no-store")
