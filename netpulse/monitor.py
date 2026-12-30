"""Background loops that keep the dashboard state fresh."""
import statistics
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor

import psutil

from . import db
from .collectors import devices, latency, netinfo, router, security_status

TARGETS = {"Router": None, "Cloudflare": "1.1.1.1", "Google": "8.8.8.8"}  # Router filled from the gateway


class Monitor:
    def __init__(self):
        self.samples = {k: deque(maxlen=20) for k in [*TARGETS, "DNS lookup"]}
        self.up: bool | None = None
        self.up_since = time.time()
        self.open_outage: int | None = None
        self.traffic = {"down": 0.0, "up": 0.0}
        self.history: deque = deque(maxlen=60)
        self.scan_state = {"scanning": False, "last": None, "count": None, "note": ""}
        self._scan_now = threading.Event()
        self.gateway: str | None = None
        self.protection: dict | None = None
        self.latency: list[dict] = []

    def start(self):
        db.x("UPDATE outages SET end=start WHERE end IS NULL")  # app was closed mid-outage; end unknown
        db.alert("info", "Monitoring started")
        for fn in (self._traffic_loop, self._net_loop, self._scan_loop, self._slow_loop, self._router_loop):
            threading.Thread(target=fn, daemon=True).start()

    def scan_now(self):
        self._scan_now.set()

    # --- loops -------------------------------------------------------------
    def _traffic_loop(self):
        last = psutil.net_io_counters()
        while True:
            time.sleep(1)
            cur = psutil.net_io_counters()
            self.traffic = {"down": cur.bytes_recv - last.bytes_recv, "up": cur.bytes_sent - last.bytes_sent}
            self.history.append(self.traffic["down"])
            last = cur

    def _net_loop(self):
        while True:
            try:
                self._net_once()
            except Exception as e:  # keep the loop alive; surface in log
                print("net loop error:", e)
            time.sleep(5)

    def _net_once(self):
        self.gateway = netinfo.gateway()
        with ThreadPoolExecutor(4) as ex:
            r = ex.submit(lambda: netinfo.ping_ms(self.gateway) if self.gateway else None)
            c = ex.submit(netinfo.tcp_ms, "1.1.1.1")
            g = ex.submit(netinfo.tcp_ms, "8.8.8.8")
            d = ex.submit(netinfo.dns_ms)
            res = {"Router": r.result(), "Cloudflare": c.result(), "Google": g.result(), "DNS lookup": d.result()}
        for k, v in res.items():
            self.samples[k].append(v)
        self._set_up(res["Cloudflare"] is not None or res["Google"] is not None)

    def _set_up(self, up: bool):
        now = time.time()
        if up == self.up:
            return
        if self.up is not None:
            if not up:
                self.open_outage = db.x("INSERT INTO outages(start) VALUES(?)", (now,))
                db.alert("outage", "Internet is down")
            else:
                if self.open_outage:
                    db.x("UPDATE outages SET end=? WHERE id=?", (now, self.open_outage))
                db.alert("outage", "Internet is back")
        elif not up:  # first check already failed
            self.open_outage = db.x("INSERT INTO outages(start) VALUES(?)", (now,))
        self.up, self.up_since = up, now

    def _scan_loop(self):
        while True:
            self.scan_state["scanning"] = True
            try:
                n = devices.scan()
                self.merge_router()
                devices.merge_changed_macs()  # after router names are known
                self.scan_state.update(count=n, last=time.time(),
                                       note="" if n is not None else "Not connected to a private network")
            except Exception as e:
                self.scan_state["note"] = f"Scan failed: {e}"
            self.scan_state["scanning"] = False
            self._scan_now.wait(60)  # default 60 s, or sooner when the user clicks Scan
            self._scan_now.clear()

    def _slow_loop(self):
        while True:
            try:
                self.protection = security_status.snapshot()
                if self.up is not False:  # skip city tests while offline
                    self.latency = latency.measure()
            except Exception as e:
                print("slow loop error:", e)
            time.sleep(60)

    def merge_router(self):
        ln = netinfo.local_network()
        for d in router.refresh(self.gateway, ln[1] if ln else None):  # auto-login with the saved password, then read
            db.x("UPDATE devices SET router_name=COALESCE(?,router_name), link=COALESCE(?,link), rssi=?, band=?, tx=?, rx=?, snr=? WHERE mac=?",
                 (d["name"], d["link"], d.get("rssi"), d.get("band"), d.get("tx"), d.get("rx"), d.get("snr"), d["mac"]))

    def _router_loop(self):
        # heartbeat: this router ends idle sessions quickly, so touch it often and log in again if it dropped us
        while True:
            time.sleep(20)
            try:
                self.merge_router()
            except Exception as e:
                print("router loop error:", e)

    # --- views -------------------------------------------------------------
    def ping_view(self):
        out = []
        for k, dq in self.samples.items():
            ok = [v for v in dq if v is not None]
            jitter = statistics.mean(abs(a - b) for a, b in zip(ok, ok[1:])) if len(ok) > 1 else None
            out.append({"name": k, "ms": dq[-1] if dq else None, "pending": not dq,
                        "loss": round(100 * (len(dq) - len(ok)) / len(dq)) if dq else None,
                        "jitter": jitter})
        return out
