"""The web front end (app.py) answers with the library's own numbers."""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import app  # noqa: E402


def get(path, query=""):
    sent = []

    async def receive():
        return {"type": "http.request", "body": b""}

    async def send(msg):
        sent.append(msg)

    scope = {"type": "http", "method": "GET", "path": path, "query_string": query.encode()}
    asyncio.run(app(scope, receive, send))
    return sent[0]["status"], sent[1]["body"]


def test_home_page():
    status, body = get("/")
    assert status == 200
    assert b"eecalc" in body


def test_api_color():
    status, body = get("/api/color", "value=4k7")
    assert status == 200
    assert json.loads(body)["bands"] == ["yellow", "violet", "red", "gold"]


def test_api_trace_matches_library():
    status, body = get("/api/trace", "current=1")
    assert status == 200
    assert json.loads(body)["width_mil"] == 11.83


def test_api_divider():
    d = json.loads(get("/api/divider", "vin=5&vout=3.3")[1])
    assert (d["r_top"], d["r_bottom"]) == (47000.0, 91000.0)


def test_api_bad_input_is_400_with_message():
    status, body = get("/api/color", "value=4k75&band_count=4")
    assert status == 400
    assert "significant digits" in json.loads(body)["error"]


def test_unknown_path_is_404():
    assert get("/nope")[0] == 404


def test_api_ldo():
    d = json.loads(get("/api/ldo", "vin=5&vout=3.3&current=500m&theta_ja=50")[1])
    assert d["dissipation_w"] == 0.85 and d["junction_c"] == 67.5 and d["ok"] is True


def test_api_ldo_without_theta():
    d = json.loads(get("/api/ldo", "vin=5&vout=3.3&current=0.1&theta_ja=")[1])
    assert d["junction_c"] is None


def test_api_ldo_vout_above_vin_is_400():
    assert get("/api/ldo", "vin=3.3&vout=5&current=0.1")[0] == 400


def test_api_dbm():
    assert json.loads(get("/api/dbm", "dbm=30")[1])["watts"] == 1.0
    assert json.loads(get("/api/dbm", "watts=1m")[1])["dbm"] == 0.0


def test_api_buck():
    d = json.loads(get("/api/buck", "vin=12&vout=3.3&current=3&fsw=500k&vripple=")[1])
    assert d["inductance_text"] == "5.6 uH" and d["duty_pct"] == 27.5


def test_api_buck_vout_above_vin_is_400():
    assert get("/api/buck", "vin=3.3&vout=5&current=1")[0] == 400
