import os
import threading
import time
from pathlib import Path

import re

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import db, security
from . import explain as ex, suggest
from pydantic import BaseModel

from .collectors import connections, netinfo, router, tools
from .monitor import Monitor

STATIC = Path(__file__).resolve().parent.parent / "static"
mon = Monitor()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def guard(request: Request, call_next):
    if not security.host_ok(request.headers.get("host")) or not security.origin_ok(request.headers.get("origin")):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    resp = await call_next(request)
    resp.headers["Cache-Control"] = "no-cache"  # always revalidate so updates show after a restart
    return resp


@app.get("/api/about")
def about():
    from . import __version__
    return {"app": "NetPulse", "version": __version__}


@app.post("/api/quit")
def quit_app():
    """Stop NetPulse (the Store build has no console window to close). Same Host/Origin guard as everything else."""
    threading.Timer(0.4, os._exit, [0]).start()
    return {"ok": True}


@app.get("/api/state")
def state():
    outages = db.q("SELECT * FROM outages ORDER BY start DESC LIMIT 20")
    return {
        "now": time.time(), "up": mon.up, "up_since": mon.up_since, "traffic": mon.traffic,
        "history": list(mon.history), "ping": mon.ping_view(), "gateway": mon.gateway,
        "alerts": db.q("SELECT * FROM alerts ORDER BY id DESC LIMIT 15"),
        "outages": outages, "scan": mon.scan_state,
        "devices_online": db.q("SELECT COUNT(*) n FROM devices WHERE last_seen > ?", (time.time() - 150,))[0]["n"],
    }


@app.get("/api/devices")
def list_devices():
    ln = netinfo.local_network()
    me = netinfo.my_mac(ln[0]) if ln else None
    rows = db.q("SELECT * FROM devices ORDER BY last_seen DESC, ip")
    for r in rows:  # this PC and the router must never be offered for blocking
        r["role"] = "this_pc" if r["mac"] == me else "router" if r["ip"] == mon.gateway else None
        r["suggest"] = suggest.reasons(r, time.time())
    return rows


@app.post("/api/devices/{mac}/rename")
def rename(mac: str, name: str = Body(embed=True)):
    if not security.valid_mac(mac):
        raise HTTPException(400, "bad MAC")
    db.x("UPDATE devices SET custom_name=? WHERE mac=?", (name.strip()[:40] or None, mac.lower()))
    return {"ok": True}


_VERDICT = {"mine": 1, "not_mine": -1, "unreviewed": 0}


@app.post("/api/devices/{mac}/verdict")
def verdict(mac: str, verdict: str = Body(embed=True)):
    if not security.valid_mac(mac) or verdict not in _VERDICT:
        raise HTTPException(400, "bad request")
    db.x("UPDATE devices SET trusted=? WHERE mac=?", (_VERDICT[verdict], mac.lower()))
    return {"ok": True}


class RouterLogin(BaseModel):
    username: str = "admin"
    password: str
    remember: bool = True


@app.post("/api/router/connect")
def router_connect(b: RouterLogin):
    ln = netinfo.local_network()
    if not router.gateway_ok(mon.gateway, ln[1] if ln else None):
        raise HTTPException(400, "No router found on your private network.")
    if not (0 < len(b.password) <= 128 and 0 < len(b.username) <= 64):
        raise HTTPException(400, "Enter the router's username and password.")
    router.connect(mon.gateway, b.username, b.password)
    if router.status["connected"]:
        if b.remember:
            router.save_login(b.username, b.password)
        mon.scan_now()
    return router.status


@app.get("/api/router/status")
def router_status():
    router.status["saved"] = router.load_login() is not None
    return {**router.status, "gateway": mon.gateway}


@app.get("/api/router/inspect")
def router_inspect(tag: str, grep: str | None = None, data: str | None = None):
    if grep is not None and not re.fullmatch(r"[A-Za-z0-9_|. ]{1,60}", grep):
        raise HTTPException(400, "bad pattern")
    try:
        return router.inspect(tag, grep, data)
    except ValueError as e:
        raise HTTPException(400, str(e))


class BlockReq(BaseModel):
    mac: str
    confirm: bool = False   # without it, only the plan is returned and nothing is changed on the router


def _block_target(mac: str) -> str:
    mac = mac.lower()
    if not security.valid_mac(mac):
        raise HTTPException(400, "bad MAC")
    dev = next((d for d in list_devices() if d["mac"] == mac), None)
    if not dev:
        raise HTTPException(404, "Unknown device")
    if dev["role"]:
        raise HTTPException(400, "This PC and the router can never be blocked.")
    if not router.need_session():
        raise HTTPException(400, "Connect the router first.")
    return mac


def _router_call(fn, *a):
    try:
        return fn(*a)
    except (OSError, ValueError) as e:
        raise HTTPException(502, f"Router problem: {e}")


@app.post("/api/router/block")
def router_block(b: BlockReq):
    return _router_call(router.block, _block_target(b.mac), not b.confirm)


@app.post("/api/router/unblock")
def router_unblock(b: BlockReq):
    return _router_call(router.unblock, _block_target(b.mac), not b.confirm)


@app.get("/api/router/blocked")
def router_blocked():
    return {"blocked": _router_call(router.blocked_macs) if router.need_session() else []}


@app.post("/api/router/disconnect")
def router_disconnect():
    router.disconnect()
    return router.status


@app.post("/api/scan")
def scan():
    mon.scan_now()
    return {"ok": True}


@app.get("/api/connections")
def conns():
    rows = connections.snapshot()
    return {"groups": connections.grouped(rows), "rows": rows, "active": sum(r["state"] != "TIME_WAIT" for r in rows),
            "restricted": sum(r["restricted"] for r in rows)}


@app.get("/api/protection")
def protection():
    return mon.protection or {}


@app.get("/api/latency")
def latency():
    return mon.latency


@app.post("/api/tools/speedtest")
def speed_start():
    return {"started": tools.start("speed", tools.speedtest)}


@app.get("/api/tools/speedtest")
def speed_get():
    return {"job": tools.JOBS.get("speed"), "last": tools.LAST_SPEED, "live": tools.LIVE}


@app.post("/api/tools/speedtest/cancel")
def speed_cancel():
    tools.CANCEL.set()
    return {"ok": True}


@app.get("/api/wifi")
def wifi():
    return netinfo.wifi_link()


@app.post("/api/tools/traceroute")
def trace_start(host: str = Body(embed=True)):
    host = host.strip()
    if not security.valid_hostname(host):
        raise HTTPException(400, "Enter a website name like example.com or an IP address.")
    return {"started": tools.start("trace", tools.traceroute, host)}


@app.get("/api/tools/traceroute")
def trace_get():
    return {"job": tools.JOBS.get("trace")}


@app.get("/api/tools/netstat")
def netstat():
    return {"text": tools.netstat()}


@app.get("/api/explain/{panel}")
def explain(panel: str):
    s = state()
    rows = connections.snapshot() if panel == "programs" else []
    ctx = {**s, "devices": list_devices(), "groups": connections.grouped(rows), "protection": mon.protection,
           "speed": tools.LAST_SPEED, "latency": mon.latency, "outages": s["outages"]}
    return {"text": ex.explain(panel, ctx)}


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
