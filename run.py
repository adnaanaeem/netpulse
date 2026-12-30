import json
import os
import socket
import sys
import threading
import urllib.request
import webbrowser

import uvicorn

from netpulse import __version__, db, security

PREFERRED_PORT = 8765


def free_port(pref=PREFERRED_PORT) -> int:
    for p in (pref, 0):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return s.getsockname()[1]
            except OSError:
                continue


def netpulse_already_running(port=PREFERRED_PORT) -> bool:
    """True if our own dashboard already answers on this port (so starting again should just open it)."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/about", timeout=1.5) as r:
            return json.load(r).get("app") == "NetPulse"
    except Exception:
        return False


def main():
    for name in ("stdout", "stderr"):  # the windowless Store build has no console: give print() and uvicorn somewhere to write
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w"))
    if netpulse_already_running():
        webbrowser.open(f"http://127.0.0.1:{PREFERRED_PORT}/")  # a second launch just shows the running dashboard
        return
    from netpulse.main import app, mon
    port = free_port()
    security.ALLOWED_HOSTS.update({f"127.0.0.1:{port}", f"localhost:{port}"})
    db.init()
    mon.start()
    print(f"NetPulse {__version__} is running at http://127.0.0.1:{port}/", flush=True)
    print("Your browser opens automatically. Close this window to stop NetPulse.", flush=True)
    print("Nothing leaves your PC except connectivity checks, latency tests and the speed test you start.", flush=True)
    threading.Timer(1.0, lambda: webbrowser.open(f"http://127.0.0.1:{port}/")).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning", log_config=None)


if __name__ == "__main__":
    sys.exit(main())
