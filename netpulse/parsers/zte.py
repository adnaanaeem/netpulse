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


def parse_all_instances(xml: str) -> list[dict]:
    """Every <Instance> as {ParaName: ParaValue} (no MAC/IP requirement)."""
    return [dict(re.findall(r"<ParaName>([^<]*)</ParaName>\s*<ParaValue>([^<]*)</ParaValue>", b))
            for b in re.findall(r"<Instance>(.*?)</Instance>", xml, re.S)]


def parse_acl_state(policy_xml: str, rule_xml: str) -> dict:
    """Wi-Fi MAC filter state: per-network policy and the rule list."""
    aps = [{"id": i["_InstID"], "alias": i.get("Alias", i["_InstID"]), "policy": i["ACLPolicy"]}
           for i in parse_all_instances(policy_xml) if re.fullmatch(r"DEV\.WIFI\.AP\d+", i.get("_InstID", "")) and "ACLPolicy" in i]
    rules = [{"id": i.get("_InstID"), "interface": i.get("Interface"), "mac": norm_mac(i["MACAddress"])}
             for i in parse_all_instances(rule_xml) if i.get("MACAddress")]
    return {"aps": aps, "rules": rules}


def plan_block(state: dict, mac: str, only: set[str] | None = None) -> dict:
    """What blocking `mac` would change. Never touches a network in white-list (Allow) mode: that could lock people out."""
    mac = norm_mac(mac)
    aps = [a for a in state["aps"] if only is None or a["id"] in only]
    targets = [a for a in aps if a["policy"] in ("Disabled", "Ban")]
    have = {r["interface"] for r in state["rules"] if r["mac"] == mac}
    return {"set_ban": [a["id"] for a in targets if a["policy"] == "Disabled"],
            "add_rule": [a["id"] for a in targets if a["id"] not in have],
            "skipped_allow": [a["alias"] for a in aps if a["policy"] == "Allow"],
            "names": {a["id"]: a["alias"] for a in aps}}


def plan_unblock(state: dict, mac: str) -> list[str]:
    """Rule ids to delete. The network policy is left alone: a black list without this address blocks nobody else."""
    mac = norm_mac(mac)
    return [r["id"] for r in state["rules"] if r["mac"] == mac and r["id"]]


def parse_client_stats(xml: str) -> dict[str, dict]:
    """Wireless client page -> {mac: {rssi, snr, tx, rx, band}}; tx/rx in Mbps."""
    out = {}
    for i in parse_all_instances(xml):
        mac = i.get("MACAddress", "")
        if not _MAC.match(mac.strip()):
            continue
        num = lambda k: int(i[k]) if i.get(k, "").lstrip("-").isdigit() else None
        ap = re.search(r"AP(\d+)\.", i.get("_InstID", ""))  # the router's BAND field is the channel width; the radio comes from the network (AP1-4 = 2.4 GHz, AP5-8 = 5 GHz)
        band = None if not ap else "2.4 GHz" if int(ap.group(1)) <= 4 else "5 GHz"
        out[norm_mac(mac.strip())] = {"rssi": num("RSSI"), "snr": num("SNR"), "band": band,
                                      "tx": round(num("TxRate") / 1000) if num("TxRate") is not None else None,
                                      "rx": round(num("RxRate") / 1000) if num("RxRate") is not None else None}
    return out


def parse_port_names(xml: str) -> dict[str, str]:
    """DHCP host page -> {mac: 'Wi-Fi' | 'Cable'}: the physical port tells which (SSIDn = Wi-Fi, LANn/ETHn = cable)."""
    out = {}
    for i in parse_all_instances(xml):
        mac, port = i.get("MACAddr", "").strip(), i.get("PhyPortName", "")
        if _MAC.match(mac):
            out[norm_mac(mac)] = "Wi-Fi" if re.match(r"SSID|WLAN|WIFI", port, re.I) else "Cable" if re.match(r"LAN|ETH", port, re.I) else None
    return out
