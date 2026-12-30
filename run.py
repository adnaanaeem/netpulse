import socket
import sys
import threading
import webbrowser

import uvicorn

from netpulse import __version__, db, security


def free_port(pref=8765) -> int:
    for p in (pref, 0):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return s.getsockname()[1]
            except OSError:
                continue


def main():
    from netpulse.main import app, mon
    port = free_port()
    security.ALLOWED_HOSTS.update({f"127.0.0.1:{port}", f"localhost:{port}"})
    db.init()
    mon.start()
    print(f"NetPulse {__version__} is running at http://127.0.0.1:{port}/", flush=True)
    print("Your browser opens automatically. Close this window to stop NetPulse.", flush=True)
    print("Nothing leaves your PC except connectivity checks, latency tests and the speed test you start.", flush=True)
    threading.Timer(1.0, lambda: webbrowser.open(f"http://127.0.0.1:{port}/")).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    sys.exit(main())
