"""Pure parsers for Windows command output (unit-tested)."""
import ipaddress
import re


def parse_arp(text: str) -> list[tuple[str, str]]:
    """`arp -a` -> [(ip, mac)] for dynamic entries only."""
    out = []
    for m in re.finditer(r"^\s*(\d+\.\d+\.\d+\.\d+)\s+([0-9a-f]{2}(?:-[0-9a-f]{2}){5})\s+(\w+)", text, re.I | re.M):
        ip, mac, kind = m.groups()
        if kind.lower() == "dynamic":
            out.append((ip, mac.lower()))
    return out


def parse_ping_ms(text: str) -> float | None:
    """`ping -n 1` -> round-trip ms, or None if no reply. Accepts 'time=5ms' and 'time<1ms'."""
    m = re.search(r"time\s*([=<])\s*(\d+)\s*ms", text, re.I)
    if not m or "TTL=" not in text.upper():
        return None
    return float(m.group(2)) if m.group(1) == "=" else 0.5


def parse_gateway(text: str) -> str | None:
    """`route print -4 0.0.0.0` -> gateway of the lowest-metric default route."""
    best = None
    for m in re.finditer(r"^\s*0\.0\.0\.0\s+0\.0\.0\.0\s+(\d+\.\d+\.\d+\.\d+)\s+\S+\s+(\d+)", text, re.M):
        gw, metric = m.group(1), int(m.group(2))
        if best is None or metric < best[1]:
            best = (gw, metric)
    return best[0] if best else None


def is_device_ip(ip: str, mac: str, net: ipaddress.IPv4Network) -> bool:
    """Reject broadcast/multicast and anything outside our private subnet."""
    a = ipaddress.ip_address(ip)
    return (a in net and a.is_private and not a.is_multicast and a != net.broadcast_address
            and mac != "ff-ff-ff-ff-ff-ff" and not mac.startswith("01-00-5e"))


def parse_tracert(text: str) -> list[dict]:
    """`tracert -d` -> [{hop, ip, ms}] where ms is the best reply time or None."""
    hops = []
    for line in text.splitlines():
        m = re.match(r"\s*(\d+)\s+(.*)$", line)
        if not m:
            continue
        rest = m.group(2)
        ip = re.search(r"(\d+\.\d+\.\d+\.\d+)\s*$", rest)
        times = [int(t) for t in re.findall(r"<?(\d+)\s*ms", rest)]
        hops.append({"hop": int(m.group(1)), "ip": ip.group(1) if ip else None, "ms": min(times) if times else None})
    return hops


def parse_av(js: str) -> list[dict]:
    """PowerShell JSON of SecurityCenter2 AntiVirusProduct -> [{name, on, up_to_date}]."""
    import json
    try:
        d = json.loads(js)
    except ValueError:
        return []
    out = []
    for p in ([d] if isinstance(d, dict) else d or []):
        s = int(p.get("productState", 0))
        out.append({"name": p.get("displayName", "Unknown"), "on": (s >> 12) & 0xF == 1, "up_to_date": (s >> 4) & 0xF == 0})
    return out


def parse_firewall(js: str) -> dict[str, bool] | None:
    """PowerShell JSON of Get-NetFirewallProfile -> {profile: enabled}; None if unreadable."""
    import json
    try:
        d = json.loads(js)
    except ValueError:
        return None
    d = [d] if isinstance(d, dict) else d
    return {p["Name"]: p["Enabled"] in (True, 1) for p in d} if d else None


def parse_wlan(text: str) -> dict:
    """`netsh wlan show interfaces` -> {rx, tx, band, signal}. rx = router-to-PC link speed in Mbps. SSID is never returned."""
    def f(label):
        m = re.search(rf"^\s*{label}\s*:\s*(.+?)\s*$", text, re.M | re.I)
        return m.group(1) if m else None
    rx, tx, sig = f(r"Receive rate \(Mbps\)"), f(r"Transmit rate \(Mbps\)"), f("Signal")
    if not rx or not rx.replace(".", "").isdigit():
        return {}
    return {"rx": float(rx), "tx": float(tx) if tx and tx.replace(".", "").isdigit() else None,
            "band": f("Band"), "signal": int(sig.rstrip("%")) if sig and sig.rstrip("%").isdigit() else None}
