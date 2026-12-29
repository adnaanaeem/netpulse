"""Which devices look worth blocking, and why. Suggestions only: new phones can look like this too."""


def _ago(sec: float) -> str:
    return f"{max(1, round(sec / 60))} min ago" if sec < 3600 else f"{round(sec / 3600)} h ago"


def reasons(d: dict, now: float) -> list[str]:
    if d.get("role") or d["trusted"] == 1:  # never suggest this PC, the router, or anything you marked Mine
        return []
    if d["trusted"] == -1:
        return ["You marked this device as not yours"]
    r = []
    age = now - (d["first_seen"] or now)
    if age < 86400:
        r.append(f"New: first seen {_ago(age)} and you haven't confirmed it")
    if not (d.get("custom_name") or d.get("router_name") or d.get("name")):
        r.append("It doesn't give itself a name")
    if d.get("kind") in (None, "Unknown") and not d.get("vendor"):
        r.append("Can't tell what kind of device it is")
    return r if len(r) >= 2 else []  # one weak sign alone is not worth bothering you with
