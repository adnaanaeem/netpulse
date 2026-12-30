"""Serves the real NetPulse dashboard with MADE-UP sample data, for README screenshots. Nothing here touches your network.

    python tools/demo_server.py          then open http://127.0.0.1:8800/   (or /shot/devices, /shot/speed, /shot/block)
"""
import random
import sys
import time
from pathlib import Path

import uvicorn
from fastapi import Body, FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

STATIC = Path(__file__).resolve().parent.parent / "static"
app = FastAPI()
NOW = time.time()
random.seed(7)

DEVICES = [  # name, ip, link, band, rssi, tx, rx, kind, vendor, verdict(1 mine, 0 review, -1 not mine), role, online
    ("Living-room TV", "192.168.1.12", "Wi-Fi", "5 GHz", -52, 433, 120, "TV / streamer", "Samsung Electronics", 1, None, 1),
    ("Alex's laptop", "192.168.1.5", "Wi-Fi", "5 GHz", -61, 585, 200, "Computer", "Intel Corporate", 1, "this_pc", 1),
    ("Sam's phone", "192.168.1.14", "Wi-Fi", "5 GHz", -66, 390, 150, "Phone / tablet", None, 1, None, 1),
    ("Kitchen speaker", "192.168.1.21", "Wi-Fi", "2.4 GHz", -72, 72, 40, "Smart speaker", "Amazon Technologies", 1, None, 1),
    ("Hallway camera", "192.168.1.30", "Wi-Fi", "2.4 GHz", -79, 43, 20, "Camera", "Hikvision", 1, None, 1),
    ("Office printer", "192.168.1.40", "Cable", None, None, None, None, "Printer", "Brother Industries", 1, None, 1),
    ("Home router", "192.168.1.1", "Cable", None, None, None, None, "Router", "ZTE", 1, "router", 1),
    ("Galaxy Tab", "192.168.1.9", "Wi-Fi", "5 GHz", None, None, None, "Phone / tablet", "Samsung Electronics", 0, None, 0),
    ("Unknown device", "192.168.1.77", "Wi-Fi", "2.4 GHz", -81, 24, 6, "Unknown", None, -1, None, 1),
]


def mac(i, private=False):
    return ("a2" if private else "00") + f"-11-22-33-44-{i:02x}"


def devices():
    out = []
    for i, d in enumerate(DEVICES):
        name, ip, link, band, rssi, tx, rx, kind, vendor, verdict, role, on = d
        out.append({"mac": mac(i, kind == "Phone / tablet"), "ip": ip, "name": None, "custom_name": name, "router_name": None, "trusted": verdict,
                    "first_seen": NOW - 86400 * 9, "last_seen": NOW - (5 if on else 7200), "vendor": vendor, "kind": kind, "model": None, "link": link,
                    "rssi": None if rssi is None else str(rssi), "band": band, "tx": tx, "rx": rx, "snr": None, "role": role,
                    "suggest": ["You marked this device as not yours"] if verdict == -1 else []})
    return out


CITIES = [("London", 51.5, -0.1, 168), ("Oregon", 45.8, -119.7, 291), ("Virginia", 38.9, -77.4, 224), ("Tokyo", 35.7, 139.7, 187),
          ("Mumbai", 19.1, 72.9, 66), ("UAE", 25.2, 55.3, 42), ("Singapore", 1.35, 103.8, 121), ("São Paulo", -23.5, -46.6, 322),
          ("Cape Town", -33.9, 18.4, 231), ("Sydney", -33.9, 151.2, 214)]
SPEED = {"running": False}


@app.get("/api/state")
def state():
    hist = [max(0, 180000 + 120000 * random.random() + (900000 if 25 < i < 31 else 0)) for i in range(60)]
    ping = [{"name": n, "ms": ms, "pending": False, "loss": 0, "jitter": 1.4} for n, ms in (("Router", 3), ("Cloudflare", 21), ("Google", 38), ("DNS lookup", 9))]
    alerts = [{"id": 3, "ts": NOW - 300, "kind": "new_device", "text": "Unwanted device is on your network: Unknown device (192.168.1.77)"},
              {"id": 2, "ts": NOW - 86000, "kind": "info", "text": "Sam's phone changed its Wi-Fi address; kept one entry"},
              {"id": 1, "ts": NOW - 90000, "kind": "info", "text": "Monitoring started"}]
    return {"now": time.time(), "up": True, "up_since": NOW - 5400, "traffic": {"down": 3_250_000, "up": 410_000}, "history": hist, "ping": ping,
            "gateway": "192.168.1.1", "alerts": alerts, "outages": [], "scan": {"scanning": False, "last": time.time() - 20, "count": 8, "note": ""}, "devices_online": 8}


@app.get("/api/devices")
def devs():
    return devices()


@app.get("/api/connections")
def conns():
    g = [("chrome.exe", 14, "151.101.1.40", 443), ("Spotify.exe", 6, "35.186.224.25", 443), ("Teams.exe", 4, "52.113.194.132", 443),
         ("OneDrive.exe", 2, "13.107.42.12", 443), ("steam.exe", 2, "162.254.197.38", 27015), ("Slack.exe", 2, "3.164.163.59", 443)]
    groups = [{"name": n, "count": c, "remote": r, "port": p} for n, c, r, p in g]
    rows = [{"name": n, "pid": 1000 + i, "remote": r, "port": p, "state": "ESTABLISHED", "restricted": False} for i, (n, c, r, p) in enumerate(g)]
    return {"groups": groups, "rows": rows, "restricted": 0, "active": sum(c for _, c, _, _ in g)}


@app.get("/api/latency")
def latency():
    return [{"city": c, "lat": la, "lon": lo, "ms": ms} for c, la, lo, ms in CITIES]


@app.get("/api/protection")
def prot():
    return {"antivirus": [{"name": "Windows Defender", "on": True, "up_to_date": True}], "firewall": {"Domain": True, "Private": True, "Public": True},
            "update_days": 6, "rdp_on": False, "at": NOW}


@app.get("/api/tools/speedtest")
def speed():
    if SPEED["running"]:
        return {"job": {"state": "running", "started": NOW}, "last": None, "live": {"phase": "down", "mbps": 47.3}}
    return {"job": None, "last": {"down": 94.0, "up": 38.0, "at": NOW - 600}, "live": {"phase": None, "mbps": 0}}


@app.get("/api/wifi")
def wifi():
    return {"rx": 433.0, "tx": 390.0, "band": "5 GHz", "signal": 82}


@app.get("/api/router/status")
def rstat():
    return {"saved": True, "connected": True, "message": "Connected", "devices": 8, "tags": [], "log": [], "at": NOW, "gateway": "192.168.1.1"}


@app.get("/api/router/blocked")
def rblocked():
    return {"blocked": []}


@app.post("/api/router/block")
def rblock(b: dict = Body(...)):
    return {"done": False, "already": False, "plan": {"set_ban": ["a", "b"], "add_rule": ["a", "b", "c"], "skipped_allow": [],
            "names": {"a": "Home Wi-Fi 2.4 GHz", "b": "Home Wi-Fi 5 GHz", "c": "Guest Wi-Fi (guest Wi-Fi)"}}}


@app.get("/api/explain/{panel}")
def explain(panel: str):
    return {"text": "Sample explanation: this panel is shown with demo data."}


EXTRA = {  # screenshot variants: the same page, with a little CSS or a scripted click
    "devices": "<style>header,.col:nth-child(1),.col:nth-child(2),nav{display:none}main{grid-template-columns:minmax(0,560px);justify-content:center}</style>",
    "speed": "<script>addEventListener('load',()=>fetch('/demo/speed-on'))</script>",
    "block": "<script>addEventListener('load',()=>setTimeout(()=>[...document.querySelectorAll('#devices .cb')].find(b=>b.textContent==='Block…').click(),2500))</script>",
}


@app.get("/demo/speed-on")
def speed_on():
    SPEED["running"] = True
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def home():
    return shot("home")


@app.get("/shot/{kind}", response_class=HTMLResponse)
def shot(kind: str):
    SPEED["running"] = False  # every view starts from a clean state; the speed view switches it on itself
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    return html.replace("</head>", EXTRA.get(kind, "") + "</head>", 1).replace('href="css/', 'href="/css/').replace('href="favicon', 'href="/favicon').replace('href="icon-', 'href="/icon-').replace('src="js/', 'src="/js/')


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]) if len(sys.argv) > 1 else 8800, log_level="warning")
