import socket
import time
from concurrent.futures import ThreadPoolExecutor

from .. import db
from ..parsers.net import is_device_ip, parse_arp
from . import fingerprint, netinfo


_alerted: set[str] = set()  # 'not mine' devices already announced while online


def _name(ip: str) -> str | None:
    try:
        return socket.gethostbyaddr(ip)[0]
    except OSError:
        return None


def scan() -> int | None:
    """Ping-sweep our subnet to fill the ARP table, then record devices. Returns count or None if offline."""
    ln = netinfo.local_network()
    if not ln:
        return None
    my_ip, net = ln
    hosts = [str(h) for h in net.hosts() if str(h) != my_ip]
    with ThreadPoolExecutor(64) as ex:
        list(ex.map(lambda h: netinfo.ping_ms(h, 300), hosts))
    found = {mac: ip for ip, mac in parse_arp(netinfo.run(["arp", "-a"])) if is_device_ip(ip, mac, net)}
    if (m := netinfo.my_mac(my_ip)):
        found[m] = my_ip
    gw = netinfo.gateway()
    upnp = fingerprint.ssdp(net)
    first_scan = not db.q("SELECT 1 FROM devices LIMIT 1")
    known = {d["mac"] for d in db.q("SELECT mac FROM devices")}
    now = time.time()
    with ThreadPoolExecutor(16) as ex:
        names = dict(zip(found, ex.map(_name, found.values())))
    for mac, ip in found.items():
        u = upnp.get(ip) or {}
        v = u.get("manufacturer") or fingerprint.vendor(mac)
        model = " ".join(x for x in (u.get("model"),) if x) or None
        text = " ".join(filter(None, [names[mac], v, u.get("friendly"), model]))
        kind = fingerprint.guess_type(text, ip == gw, fingerprint.is_private_mac(mac))
        if mac in known:
            db.x("UPDATE devices SET ip=?, last_seen=?, name=COALESCE(?,name), vendor=?, kind=?, model=COALESCE(?,model) WHERE mac=?",
                 (ip, now, names[mac], v, kind, model, mac))
        else:
            db.x("INSERT INTO devices(mac,ip,name,first_seen,last_seen,vendor,kind,model) VALUES(?,?,?,?,?,?,?,?)",
                 (mac, ip, names[mac] or u.get("friendly"), now, now, v, kind, model))
            if not first_scan:
                db.alert("new_device", f"New device joined the network: {names[mac] or 'Unknown'} ({ip})")
    for d in db.q("SELECT mac, ip, name, custom_name, router_name FROM devices WHERE trusted = -1"):
        if d["mac"] in found and d["mac"] not in _alerted:
            _alerted.add(d["mac"])
            db.alert("new_device", f"Unwanted device is on your network: {d['custom_name'] or d['router_name'] or d['name'] or 'Unknown'} ({d['ip']})")
        elif d["mac"] not in found:
            _alerted.discard(d["mac"])
    if first_scan:
        db.alert("info", f"First scan found {len(found)} devices. Mark the ones you know as trusted.")
    return len(found)


def merge_changed_macs() -> int:
    """Phones rotate their private Wi-Fi address, so one phone can show up as a new device. Merge entries that
    share a name, both use private addresses, and were never online at the same time. Returns merges done."""
    groups: dict[str, list[dict]] = {}
    for r in db.q("SELECT * FROM devices"):
        key = (r["router_name"] or r["name"] or "").strip().lower()
        if key and fingerprint.is_private_mac(r["mac"]):
            groups.setdefault(key, []).append(r)
    merged = 0
    for rows in groups.values():
        rows.sort(key=lambda r: -r["last_seen"])
        keep = rows[0]
        for old in rows[1:]:
            if old["last_seen"] >= keep["first_seen"] + 300:  # overlapped in time: two real devices (e.g. same phone model)
                continue
            db.x("UPDATE devices SET trusted=?, custom_name=?, first_seen=? WHERE mac=?",
                 (old["trusted"] if keep["trusted"] == 0 else keep["trusted"], keep["custom_name"] or old["custom_name"],
                  min(old["first_seen"], keep["first_seen"]), keep["mac"]))
            db.x("DELETE FROM devices WHERE mac=?", (old["mac"],))
            db.alert("info", f"{keep['router_name'] or keep['name']} changed its Wi-Fi address; kept one entry")
            merged += 1
    return merged
