"""On-demand tools. Speed test runs only when the user clicks; nothing here runs on a timer."""
import http.client
import socket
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


LIVE = {"phase": None, "mbps": 0.0}   # what the gauge shows while a test runs
CANCEL = threading.Event()
_WINDOW_S = 0.7                        # live speed = bytes moved in the last 0.7 s


def _live(phase: str, win: list, now: float, total: int):
    while len(win) > 1 and now - win[0][0] > _WINDOW_S:  # always keep one sample, even after a long gap
        win.pop(0)
    win.append((now, total))
    dt = now - win[0][0]
    if dt > 0.15:
        LIVE.update(phase=phase, mbps=(total - win[0][1]) * 8 / dt / 1e6)


def speedtest() -> dict:
    global LAST_SPEED
    CANCEL.clear()
    try:
        LIVE.update(phase="down", mbps=0.0)
        t0, got, win = time.perf_counter(), 0, [(time.perf_counter(), 0)]
        with urllib.request.urlopen(urllib.request.Request("https://speed.cloudflare.com/__down?bytes=25000000", headers=_UA), timeout=10) as r:
            while time.perf_counter() - t0 < 8 and (b := r.read(65536)):
                if CANCEL.is_set():
                    raise RuntimeError("Cancelled")
                got += len(b)
                _live("down", win, time.perf_counter(), got)
        down = got * 8 / (time.perf_counter() - t0) / 1e6
        LIVE.update(phase="up", mbps=0.0)
        total, chunk = 6_000_000, bytes(65536)
        conn = http.client.HTTPSConnection("speed.cloudflare.com", timeout=20)
        conn.connect()
        conn.sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 32768)  # small buffer: send() blocks as data really leaves, so the live number is honest
        conn.putrequest("POST", "/__up")
        conn.putheader("Content-Length", str(total))
        conn.putheader("Content-Type", "application/octet-stream")
        conn.putheader("User-Agent", "NetPulse")
        conn.endheaders()
        t1, sent, win = time.perf_counter(), 0, [(time.perf_counter(), 0)]
        while sent < total:
            if CANCEL.is_set():
                raise RuntimeError("Cancelled")
            n = min(len(chunk), total - sent)
            conn.send(chunk[:n])
            sent += n
            _live("up", win, time.perf_counter(), sent)
        conn.getresponse().read()  # wait for the server to take it all, so the final figure is honest
        conn.close()
        up = total * 8 / (time.perf_counter() - t1) / 1e6
        LAST_SPEED = {"down": down, "up": up, "at": time.time()}
        return LAST_SPEED
    finally:
        LIVE.update(phase=None, mbps=0.0)


def traceroute(host: str) -> dict:
    # host is validated by security.valid_hostname before it gets here; passed as one list item
    text = netinfo.run(["tracert", "-d", "-h", "20", "-w", "1000", host], timeout=90)
    return {"host": host, "text": text, "hops": parse_tracert(text)}


def netstat() -> str:
    return netinfo.run(["netstat", "-ano"], timeout=15)  # -b would need admin
