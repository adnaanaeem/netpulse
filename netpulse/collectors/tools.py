"""On-demand tools. Speed test runs only when the user clicks; nothing here runs on a timer."""
import threading
import time
import urllib.request

from ..parsers.net import parse_tracert
from . import netinfo

JOBS: dict[str, dict] = {}
LAST_SPEED: dict | None = None  # kept in memory only; lost on restart
_UA = {"User-Agent": "NetPulse"}


def start(name: str, fn, *args) -> bool:
    if JOBS.get(name, {}).get("state") == "running":
        return False
    JOBS[name] = {"state": "running", "started": time.time(), "result": None}

    def work():
        try:
            JOBS[name].update(result=fn(*args), state="done")
        except Exception as e:
            JOBS[name].update(result=str(e), state="error")
    threading.Thread(target=work, daemon=True).start()
    return True


def speedtest() -> dict:
    global LAST_SPEED
    t0, got = time.perf_counter(), 0
    with urllib.request.urlopen(urllib.request.Request("https://speed.cloudflare.com/__down?bytes=25000000", headers=_UA), timeout=10) as r:
        while time.perf_counter() - t0 < 8 and (b := r.read(65536)):
            got += len(b)
    down = got * 8 / (time.perf_counter() - t0) / 1e6
    body = bytes(4_000_000)
    t1 = time.perf_counter()
    urllib.request.urlopen(urllib.request.Request("https://speed.cloudflare.com/__up", data=body, headers=_UA), timeout=20).read()
    up = len(body) * 8 / (time.perf_counter() - t1) / 1e6
    LAST_SPEED = {"down": down, "up": up, "at": time.time()}
    return LAST_SPEED


def traceroute(host: str) -> dict:
    # host is validated by security.valid_hostname before it gets here; passed as one list item
    text = netinfo.run(["tracert", "-d", "-h", "20", "-w", "1000", host], timeout=90)
    return {"host": host, "text": text, "hops": parse_tracert(text)}


def netstat() -> str:
    return netinfo.run(["netstat", "-ano"], timeout=15)  # -b would need admin
