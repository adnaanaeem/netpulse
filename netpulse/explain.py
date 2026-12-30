"""Plain-English explanations built from live data. Pure functions: no I/O, easy to test."""


def _ms(v):
    return "no reply" if v is None else f"{v:.0f} ms"


def explain(panel: str, c: dict) -> str:
    f = _PANELS.get(panel)
    return f(c) if f else "No explanation for this panel yet."


def _internet(c):
    if c["up"] is None:
        return "NetPulse is still doing its first check."
    if c["up"]:
        return ("Your internet is working. NetPulse tries to open a connection to two big public servers (Cloudflare and Google) every 5 seconds. "
                f"If both fail, it calls that an outage. {len(c['outages'])} outage(s) recorded so far.")
    return ("Your internet is down: NetPulse can't reach Cloudflare or Google. Check that your router has power and its internet light is on, "
            "then restart the router. If your Wi-Fi works but nothing loads, the problem is usually your internet provider.")


def _traffic(c):
    d, u = c["traffic"]["down"] * 8 / 1e6, c["traffic"]["up"] * 8 / 1e6
    return (f"Right now this PC is downloading {d:.1f} Mbps and uploading {u:.1f} Mbps. Download is data coming to you (videos, pages); "
            "upload is data you send out (backups, video calls). High numbers when you aren't doing anything can mean an update or a background app.")


def _ping(c):
    rows = {p["name"]: p for p in c["ping"]}
    r, cf = rows.get("Router"), rows.get("Cloudflare")
    msg = "Ping measures how long a tiny message takes to reach something and come back. Lower is better. "
    if r and r["ms"] is not None and cf and cf["ms"] is not None:
        msg += f"Your router answers in {_ms(r['ms'])} and Cloudflare in {_ms(cf['ms'])}. "
        msg += ("The router is already slow, so the problem is probably your Wi-Fi signal." if r["ms"] > 100
                else "The router is quick, so any slowness comes after it, from your internet provider.")
    elif r and r["ms"] is None:
        msg += "Your router isn't answering. Some routers ignore ping, but lost replies can also mean weak Wi-Fi."
    loss = [p["name"] for p in c["ping"] if p["loss"]]
    return msg + (f" Lost replies seen for: {', '.join(loss)}." if loss else "")


def _devices(c):
    d = c["devices"]
    mine, bad = [x for x in d if x["trusted"] == 1], [x for x in d if x["trusted"] == -1]
    todo = len(d) - len(mine) - len(bad)
    msg = (f"{len(d)} devices have been seen on your home network: {len(mine)} marked Mine, {len(bad)} marked Not mine, {todo} still to review. "
           "Go through the list and press Mine for what you recognise (phone, TV, printer). Anything you don't recognise: press Not mine and you get an alert whenever it connects. "
           "To find a phone, switch its Wi-Fi off and see which row goes offline. ")
    weak = [x for x in d if x.get("rssi") is not None and x["rssi"] < -75]
    msg += (f"{len(weak)} device(s) have a weak Wi-Fi signal: moving them closer to the router, or the router closer to them, usually helps. " if weak else "")
    return msg + ("Connect your router to see each device's own name, signal strength and whether it uses Wi-Fi or cable." if not any(x.get("router_name") for x in d) else "")


def _programs(c):
    g = [x for x in c["groups"] if not x["name"].startswith("Needs")]
    top = ", ".join(f"{x['name']} ({x['count']})" for x in g[:3]) or "none"
    hidden = sum(x["count"] for x in c["groups"] if x["name"].startswith("Needs"))
    msg = f"These are programs on this PC talking to the internet right now. Busiest: {top}. Many connections from a browser is normal."
    return msg + (f" {hidden} connections belong to programs Windows hides from a normal user; run NetPulse as administrator to see them." if hidden else "")


def _protection(c):
    p = c["protection"]
    if not p:
        return "NetPulse is still reading your protection status."
    av = p["antivirus"]
    parts = ["Antivirus: " + ("couldn't be read just now" if av is None else "; ".join(f"{a['name']} is {'on' if a['on'] else 'OFF'}"
                                          f"{'' if a['up_to_date'] else ' and out of date'}" for a in av) if av else "none found")]
    if p["firewall"] is not None:
        off = [k for k, v in p["firewall"].items() if not v]
        parts.append("Firewall is on for all network types" if not off else f"Firewall is OFF for: {', '.join(off)}")
    else:
        parts.append("Firewall status couldn't be read")
    parts.append("Windows Update: " + ("last installed update " + f"{p['update_days']} days ago" if p["update_days"] is not None
                                       else "last update time can't be read") + " (NetPulse can't see pending updates without admin)")
    return ". ".join(parts) + ". Antivirus blocks bad programs, the firewall blocks unwanted connections, updates fix security holes."


def _speed(c):
    s = c["speed"]
    if not s:
        return "No speed test yet. Click Test speed. It downloads and uploads a little test data from Cloudflare, and only when you click."
    return (f"Last test: {s['down']:.0f} Mbps down, {s['up']:.0f} Mbps up. Download matters for streaming and browsing; upload for video calls and backups. "
            "Compare with the speed on your internet plan. Much lower at busy hours often means congestion or weak Wi-Fi.")


def _map(c):
    ok = [x for x in c["latency"] if x["ms"] is not None]
    if not ok:
        return "No city results yet."
    best, worst = min(ok, key=lambda x: x["ms"]), max(ok, key=lambda x: x["ms"])
    return (f"Each dot is the time to reach a cloud data centre in that city. Closest: {best['city']} ({best['ms']:.0f} ms); farthest: {worst['city']} ({worst['ms']:.0f} ms). "
            "Distance matters because signals take time to travel, so far cities are always slower. These are approximate: they measure one data centre, not the whole city.")


_PANELS = {"internet": _internet, "traffic": _traffic, "ping": _ping, "devices": _devices, "programs": _programs,
           "protection": _protection, "speed": _speed, "map": _map}
