import psutil


def snapshot() -> list[dict]:
    """Outbound sockets with a remote address. Other users' processes need admin to name."""
    names: dict[int, str | None] = {}
    rows = []
    for c in psutil.net_connections(kind="inet"):
        if not c.raddr or c.raddr.ip in ("127.0.0.1", "::1"):
            continue
        pid = c.pid or 0
        if pid not in names:
            try:
                names[pid] = psutil.Process(pid).name() if pid else None
            except (psutil.AccessDenied, psutil.NoSuchProcess):
                names[pid] = None
        # PID 0 = a closed connection nobody owns any more (TIME_WAIT); it is not a hidden program
        label = names[pid] or ("Closed connection (no program)" if pid == 0 else "Needs admin to see")
        rows.append({"name": label, "pid": pid, "remote": c.raddr.ip, "port": c.raddr.port,
                     "state": c.status, "restricted": names[pid] is None and pid != 0})
    return rows


def grouped(rows: list[dict]) -> list[dict]:
    g: dict[str, dict] = {}
    for r in rows:
        if r["state"] == "TIME_WAIT":  # already closed, just waiting to be cleaned up
            continue
        e = g.setdefault(r["name"], {"name": r["name"], "count": 0, "remote": r["remote"], "port": r["port"]})
        e["count"] += 1
    return sorted(g.values(), key=lambda e: -e["count"])
