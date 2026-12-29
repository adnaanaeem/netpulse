"""Work out what a device is, from what it announces itself. Never guesses a model it didn't announce."""
import ipaddress
import re
import socket
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

_OUI = Path(__file__).resolve().parent.parent / "data" / "oui.tsv"
_UA = {"User-Agent": "NetPulse"}


@lru_cache(maxsize=1)
def _table() -> dict[str, str]:
    return dict(l.split("\t", 1) for l in _OUI.read_text(encoding="utf-8").splitlines() if "\t" in l)


def is_private_mac(mac: str) -> bool:
    """Phones/laptops hide their real MAC per network; bit 1 of the first byte marks it."""
    return bool(int(mac[:2], 16) & 2)


def vendor(mac: str) -> str | None:
    return None if is_private_mac(mac) else _table().get(mac[:8].replace("-", "").lower())


_HINTS = [  # (regex on hostname + vendor + SSDP text, type)
    (r"iphone|ipad|galaxy|pixel|android|oneplus|redmi|xiaomi|huawei|oppo|vivo|realme", "Phone / tablet"),
    (r"macbook|desktop|laptop|thinkpad|dell|lenovo|asus|msi|-pc\b|windows", "Computer"),
    (r"tv|bravia|roku|chromecast|firestick|vizio|webos|tizen|shield", "TV / streamer"),
    (r"printer|epson|canon|brother|hp ?(laser|deskjet|officejet)|lexmark", "Printer"),
    (r"echo|alexa|nest|sonos|homepod|google home|speaker", "Smart speaker"),
    (r"playstation|xbox|nintendo|switch", "Game console"),
    (r"camera|hikvision|dahua|reolink|tapo|ring|v380|ezviz", "Camera"),
    (r"tp-?link|netgear|d-?link|router|gateway|zyxel|mikrotik|ubiquiti|huawei technologies|fiberhome|zte|tenda", "Router / network"),
    (r"espressif|tuya|shelly|sonoff|smart ?(plug|bulb)|bulb|plug", "Smart home device"),
]


def guess_type(text: str, is_gateway: bool, private_mac: bool) -> str:
    if is_gateway:
        return "Router"
    for rx, kind in _HINTS:
        if re.search(rx, text, re.I):
            return kind
    return "Phone / tablet / laptop (private address)" if private_mac else "Unknown"


def ssdp(net: ipaddress.IPv4Network, wait=3.0) -> dict[str, dict]:
    """UPnP discovery on the local network: TVs, printers, routers, speakers often announce model details."""
    msg = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\nST: ssdp:all\r\n\r\n").encode()
    found: dict[str, str] = {}
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.5)
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
            s.sendto(msg, ("239.255.255.250", 1900))
            end = time.time() + wait
            while time.time() < end:
                try:
                    data, (ip, _) = s.recvfrom(4096)
                except socket.timeout:
                    continue
                m = re.search(r"^location:\s*(\S+)", data.decode("latin1"), re.I | re.M)
                if m and ipaddress.ip_address(ip) in net:
                    found.setdefault(ip, m.group(1))
    except OSError:
        return {}
    return {ip: d for ip, loc in found.items() if (d := _describe(ip, loc, net))}


def _describe(ip: str, loc: str, net) -> dict | None:
    # Only fetch descriptions hosted on that same device inside our subnet (blocks redirects to other hosts).
    try:
        host = re.match(r"http://([\d.]+)(?::\d+)?/", loc)
        if not host or host.group(1) != ip or ipaddress.ip_address(ip) not in net:
            return None
        xml = urllib.request.urlopen(urllib.request.Request(loc, headers=_UA), timeout=2).read(60000).decode("utf-8", "replace")
    except (OSError, ValueError):
        return None
    tag = lambda t: (m.group(1).strip() if (m := re.search(rf"<{t}>([^<]{{1,80}})</{t}>", xml)) else None)
    model = tag("modelName") or tag("modelNumber")
    if model and re.search(r"windows media connect|media ?server|upnp", model, re.I):
        model = None  # generic service name, not a hardware model
    d = {"friendly": tag("friendlyName"), "manufacturer": tag("manufacturer"), "model": model}
    return d if any(d.values()) else None
