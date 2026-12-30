import os
import sqlite3
import threading
import time
from pathlib import Path

_dir = Path(os.environ.get("NETPULSE_DATA") or Path(os.environ.get("LOCALAPPDATA", ".")) / "NetPulse")
_lock = threading.Lock()
_conn: sqlite3.Connection | None = None


def init(path: str | None = None):
    global _conn
    if path is None:
        _dir.mkdir(parents=True, exist_ok=True)
        path = str(_dir / "netpulse.db")
    _conn = sqlite3.connect(path, check_same_thread=False)
    _conn.row_factory = sqlite3.Row
    _conn.executescript("""
    CREATE TABLE IF NOT EXISTS outages(id INTEGER PRIMARY KEY, start REAL, end REAL);
    CREATE TABLE IF NOT EXISTS devices(mac TEXT PRIMARY KEY, ip TEXT, name TEXT, custom_name TEXT,
        trusted INTEGER DEFAULT 0, first_seen REAL, last_seen REAL);
    CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY, ts REAL, kind TEXT, text TEXT);
    """)
    cols = {r["name"] for r in _conn.execute("PRAGMA table_info(devices)")}
    for c in ("vendor", "kind", "model", "router_name", "link", "rssi", "band", "tx", "rx", "snr"):  # added in Phase 2
        if c not in cols:
            _conn.execute(f"ALTER TABLE devices ADD COLUMN {c} TEXT")
    _conn.execute("UPDATE devices SET model=NULL WHERE lower(model) LIKE '%windows media connect%'")  # generic service name, not a model
    _conn.commit()


def q(sql, args=()):
    with _lock:
        return [dict(r) for r in _conn.execute(sql, args).fetchall()]


def x(sql, args=()):
    with _lock:
        cur = _conn.execute(sql, args)
        _conn.commit()
        return cur.lastrowid


def alert(kind: str, text: str):
    x("INSERT INTO alerts(ts,kind,text) VALUES(?,?,?)", (time.time(), kind, text))
