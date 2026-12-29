"""Parser for ZTE web-UI ajax XML (pure, unit-tested)."""
import re

_MAC = re.compile(r"^[0-9a-f]{2}([:-][0-9a-f]{2}){5}$", re.I)
_IP = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def norm_mac(m: str) -> str:
    return m.lower().replace(":", "-")


def parse_instances(xml: str) -> list[dict]:
    """Every <Instance> with a MAC and an IPv4 becomes {mac, ip, name, link, rssi}."""
    out = []
    for block in re.findall(r"<Instance>(.*?)</Instance>", xml, re.S):
        kv = dict(re.findall(r"<ParaName>([^<]*)</ParaName>\s*<ParaValue>([^<]*)</ParaValue>", block))
        mac = next((v for v in kv.values() if _MAC.match(v.strip())), None)
        ip = next((v for v in kv.values() if _IP.match(v.strip())), None)
        if not (mac and ip):
            continue
        name = next((v.strip() for k, v in kv.items() if re.search(r"host|devname|devicename|alias|^name$", k, re.I)
                     and v.strip() and not _MAC.match(v.strip()) and not _IP.match(v.strip())), None)
        kind = " ".join(v for k, v in kv.items() if re.search(r"interface|port|type|connect|access|ssid", k, re.I)).lower()
        link = "Wi-Fi" if re.search(r"wlan|wifi|wi-fi|wireless|ssid", kind) else "Cable" if re.search(r"lan|eth", kind) else None
        rssi = next((v for k, v in kv.items() if re.search(r"rssi|signal", k, re.I) and v.strip().lstrip("-").isdigit()), None)
        out.append({"mac": norm_mac(mac.strip()), "ip": ip.strip(), "name": name, "link": link, "rssi": int(rssi) if rssi else None})
    return out
