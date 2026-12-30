"""Read-only client for a ZTE web-UI router (ZTE firmware family). Credentials live in memory only and go only to the gateway."""
import hashlib
import json as _json
import http.cookiejar
import ipaddress
import json
import re
import threading
import time
import urllib.parse
import urllib.request

from ..parsers.zte import norm_mac, parse_acl_state, parse_all_instances, parse_client_stats, parse_port_names, parse_instances, plan_block, plan_unblock

_SKIP = re.compile(r"reset|reboot|restart|upgrade|restore|factory|logout|backup|password|passwd|delete|remove", re.I)
_WANT = re.compile(r"lan|wlan|dhcp|dev|host|client|mac|access|assoc|topo|wifi|filter|block|parent", re.I)

status = {"saved": False, "connected": False, "message": "Not connected", "devices": 0, "tags": [], "log": [], "at": None}
_sess: dict = {}
_lock = threading.RLock()  # this router handles one conversation at a time: reads and changes must never interleave
_RETRY_S = 30        # background re-login at most this often; a rejected password stops all retries (it could lock the router)
_auto = {"last": 0.0, "rejected": False}
_last = {"host": None}  # gateway we last logged in to, so actions can log in again on demand


# --- saved login: Windows Credential Manager (encrypted for this Windows user), never a plain file -----------
def save_login(username: str, password: str):
    try:
        import keyring
        keyring.set_password("NetPulse", "router", _json.dumps({"u": username, "p": password}))
        status["saved"] = True
    except Exception as e:  # no usable credential store: still works for this session
        status["saved"] = False
        status["message"] += f" (could not save login: {e})"


def load_login() -> tuple[str, str] | None:
    try:
        import keyring
        raw = keyring.get_password("NetPulse", "router")
        d = _json.loads(raw) if raw else None
        return (d["u"], d["p"]) if d else None
    except Exception:
        return None


def forget_login():
    try:
        import keyring
        keyring.delete_password("NetPulse", "router")
    except Exception:
        pass
    status["saved"] = False
    _auto["rejected"] = False


def ensure(host: str | None, my_net, now: float | None = None) -> bool:
    """Reconnect with the saved login if we are not connected. One try per 5 minutes; none after a rejected password."""
    with _lock:  # check and log in as one step, so two loops can never both log in
        return _ensure(host, my_net, now)


def _ensure(host, my_net, now):
    now = time.time() if now is None else now
    if status["connected"] or _auto["rejected"] or not gateway_ok(host, my_net) or now - _auto["last"] < _RETRY_S:
        return False
    creds = load_login()
    status["saved"] = creds is not None
    if not creds:
        return False
    _auto["last"] = now
    connect(host, *creds)
    return True


def password_hash(password: str, token: str) -> str:
    return hashlib.sha256((password + token).encode()).hexdigest()


def gateway_ok(host: str | None, my_net: ipaddress.IPv4Network | None) -> bool:
    """Only ever talk to a private address on our own subnet."""
    try:
        a = ipaddress.ip_address(host or "")
    except ValueError:
        return False
    return a.is_private and my_net is not None and a in my_net


def _open(host: str):
    if "op" not in _sess:
        _sess["op"] = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    return _sess["op"]


def _get(host: str, path: str, timeout=8) -> str:
    return _open(host).open(f"http://{host}{path}", timeout=timeout).read().decode("utf-8", "replace")


def _connect(host: str, username: str, password: str) -> dict:
    _sess.clear()
    status.update(connected=False, message="Connecting…", devices=0, tags=[], log=[])
    try:
        _get(host, "/")  # sets the SID cookie
        tok = re.search(r">([^<\s]+)</ajax_response_xml_root>", _get(host, "/?_type=loginData&_tag=login_token"))
        if not tok:
            raise ValueError("Router did not give a login token")
        body = urllib.parse.urlencode({"action": "login", "Password": password_hash(password, tok.group(1)),
                                       "Username": username, "_sessionTOKEN": ""}).encode()
        r = _open(host).open(urllib.request.Request(f"http://{host}/?_type=loginData&_tag=login_entry", data=body), timeout=8)
        data = json.loads(r.read().decode("utf-8", "replace"))
        if not data.get("login_need_refresh"):
            raise ValueError("Router rejected the login (wrong username or password, or it is temporarily locked)")
        _sess.update(host=host, token=data.get("sess_token"))
        _last["host"] = host
        _get(host, "/")  # a browser reloads the start page after login (login_need_refresh); that completes the session
        status.update(connected=True, message="Connected", at=time.time())
        _auto["rejected"] = False
    except Exception as e:
        _sess.clear()
        _auto["rejected"] = "rejected" in str(e)  # saved password no longer works: stop retrying until the user re-enters it
        status.update(connected=False, message=f"Could not log in: {e}")
    return status


def disconnect():
    """Disconnect and forget the saved login."""
    _sess.clear()
    forget_login()
    status.update(connected=False, message="Not connected", devices=0)


def devices() -> list[dict]:
    """Devices the router reports. Tries the one page known to list clients first; probes other pages only if that finds nothing."""
    with _lock:
        if not _sess.get("host"):
            return []
        host, found, log = _sess["host"], {}, []
        for attempt in (1, 2):  # one retry before declaring the session dead
            try:
                _get(host, "/?_type=menuView&_tag=homePage")  # this router remembers the last page viewed: return to Home so its data can be read
                xml = _get(host, "/?_type=menuData&_tag=wlan_homepage_lua.lua")
                for d in parse_instances(xml):
                    if not d["link"]:
                        d["link"] = "Wi-Fi"  # a WLAN page only lists Wi-Fi clients
                    found.setdefault(d["mac"], d)
                note = "" if found else "; reply: " + (re.search(r"IF_ERRORSTR>([^<]*)", xml) or [None, re.sub(r"\s+", " ", xml)[:100]])[1]
                log.append(f"read {attempt}: wlan_homepage_lua.lua: {len(xml)} bytes, {len(found)} devices{note}")
            except OSError as e:
                log.append(f"read {attempt} error: {e}")
            if found:
                break
            time.sleep(1.0)
        if not found:
            log += _discover(host, found)
        if found:  # signal strength (Wi-Fi) and the physical port (Wi-Fi or cable) come from two other pages
            try:
                _get(host, "/?_type=menuView&_tag=localNetStatus")
                stats = parse_client_stats(_get(host, "/?_type=menuData&_tag=wlan_client_stat_lua.lua"))
                _get(host, "/?_type=menuView&_tag=lanMgrIpv4")
                ports = parse_port_names(_get(host, "/?_type=menuData&_tag=Localnet_LanMgrIpv4_DHCPHostInfo_lua.lua"))
                for mac, d in found.items():
                    d["link"] = ports.get(mac) or d["link"]
                    st = stats.get(mac)
                    if st:
                        d.update(rssi=st["rssi"], snr=st["snr"], band=st["band"], tx=st["tx"], rx=st["rx"], link="Wi-Fi")
                log.append(f"signal for {len(stats)} Wi-Fi clients, port names for {len(ports)}")
            except OSError as e:
                log.append(f"signal/port read failed: {e}")
        status.update(log=log[-40:], devices=len(found), at=time.time())
        if not found and status["connected"]:
            _sess.clear()  # most likely the router ended our session; ensure() logs in again (rate-limited)
            status.update(connected=False, message="Session ended or no device list found; will retry with the saved login")
        return list(found.values())


def _discover(host: str, found: dict) -> list[str]:
    """Slow path: probe every page that looks like it lists clients, and note any MAC-filter pages."""
    log = []
    try:
        page = _get(host, "/")
        ids = sorted(set(re.findall(r'"id"\s*:\s*"([A-Za-z0-9_.]+)"', page)) | set(re.findall(r"_tag=([A-Za-z0-9_.]+)", page)))
        status["tags"] = [t for t in ids if re.search(r"mac|filter|block|acl|parent", t, re.I)]
        for tag in [t for t in ids if _WANT.search(t) and not _SKIP.search(t)][:60]:
            try:
                xml = _get(host, f"/?_type=menuData&_tag={tag}")
            except OSError:
                continue
            devs = parse_instances(xml)
            log.append(f"{tag}: {len(xml)} bytes, {len(devs)} devices")
            for d in devs:
                found.setdefault(d["mac"], d)
    except Exception as e:
        log.append(f"error: {e}")
    return log


_TAG = re.compile(r"^[A-Za-z0-9_.]{1,64}$")


def _inspect(tag: str, grep: str | None = None, data: str | None = None) -> dict:
    """Read-only look at one router page: field names and structure only (GET requests, nothing is changed)."""
    if not _sess.get("host"):
        raise ValueError("Router is not connected")
    if not (_TAG.match(tag) or tag == "main") or _SKIP.search(tag) or (data and (not _TAG.match(data) or _SKIP.search(data))):
        raise ValueError("That page name is not allowed")
    out = {}
    if tag == "main":  # the router's own start page: only matching source lines are returned
        txt = _get(_sess["host"], "/")
        rx = re.compile(grep or "_sessionTmpToken", re.I)
        return {"lines": [l.strip()[:240] for l in txt.splitlines() if rx.search(l)][:60]}
    for kind in ("menuView", "menuData"):
        try:
            txt = _get(_sess["host"], f"/?_type={kind}&_tag={tag}")
        except OSError as e:
            out[kind] = {"error": str(e)}
            continue
        if grep and kind == "menuView":  # matching source lines only, to learn how a form is submitted
            rx = re.compile(grep, re.I)
            out["lines"] = [l.strip()[:240] for l in txt.splitlines() if rx.search(l)][:60]
        out[kind] = {
            "bytes": len(txt),
            "para_names": sorted(set(re.findall(r"<ParaName>([^<]*)</ParaName>", txt))),
            "objects": sorted(set(re.findall(r"<(OBJ_[A-Z0-9_]+)>", txt)))[:20],
            "form_fields": sorted(set(re.findall(r"""(?:name|id)=["']([A-Za-z0-9_.]+)["']""", txt)))[:80],
            "other_tags": sorted(set(re.findall(r"_tag=([A-Za-z0-9_.]+)", txt)))[:40],
            "reply": (re.search(r"<IF_ERRORSTR>([^<]*)", txt) or [None, None])[1] if len(txt) < 600 else None,
        }
    if data:  # page was opened first (like a browser does); now read one of its data sources: names and values
        try:
            txt = _get(_sess["host"], f"/?_type=menuData&_tag={data}")
            inst = [dict(re.findall(r"<ParaName>([^<]*)</ParaName>\s*<ParaValue>([^<]*)</ParaValue>", b)) for b in re.findall(r"<Instance>(.*?)</Instance>", txt, re.S)]
            out["data"] = {"bytes": len(txt), "instances": inst[:30], "reply": (re.search(r"<IF_ERRORSTR>([^<]*)", txt) or [None, None])[1]}
        except OSError as e:
            out["data"] = {"error": str(e)}
    return out


# --- Wi-Fi MAC filter (blocking). Every write is a confirmed, narrow change; see plan_block for the safety rules. ---
def _tokens(page: str) -> list[str]:
    """The router's start page carries the session token as a \\xNN-escaped JS string; the first one is the live one."""
    found = re.findall(r'_sessionTmpToken\s*=\s*"((?:\\x[0-9a-fA-F]{2})+)"', page)
    return list(dict.fromkeys(re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), t) for t in found))


def _reply(txt: str) -> str:
    m = re.search(r'IF_ERRORSTR"?\s*[:>]\s*"?([A-Za-z_]+)', txt)
    return m.group(1) if m else "NoReply"


def _post(tag: str, fields: dict) -> str:
    host, last = _sess["host"], "NoToken"
    toks = _tokens(_get(host, "/"))                       # the token lives on the start page...
    _get(host, "/?_type=menuView&_tag=wlanAdvanced")      # ...but the change must come from the Wi-Fi page the router last saw
    for tok in toks:
        body = urllib.parse.urlencode([*fields.items(), ("_sessionTOKEN", tok)]).encode()
        req = urllib.request.Request(f"http://{host}/?_type=menuData&_tag={tag}", data=body,
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        last = _reply(_open(host).open(req, timeout=15).read().decode("utf-8", "replace"))
        if last != "SessionTimeout":
            break
    return last


def _acl_state() -> dict:
    if not _sess.get("host"):
        raise ValueError("Router is not connected")
    host = _sess["host"]
    _get(host, "/?_type=menuView&_tag=wlanAdvanced")  # open the page first, as a browser does
    return parse_acl_state(_get(host, "/?_type=menuData&_tag=wlan_macfilteraclpolicy_lua.lua"),
                           _get(host, "/?_type=menuData&_tag=wlan_macfilterrule_lua.lua"))


def _enabled_aps() -> tuple[set[str], set[str]]:
    """Wi-Fi networks that are switched on (main and guest), and which of them are guest networks. Empty if unreadable."""
    host, on, guest = _sess["host"], set(), set()
    for view, data, is_guest in (("wlanBasic", "wlan_wlansssidconf_lua.lua", False), ("localNetGuestwifi", "wlan_guestwifi_lua.lua", True)):
        try:
            _get(host, f"/?_type=menuView&_tag={view}")  # open the page first, as a browser does
            for i in parse_all_instances(_get(host, f"/?_type=menuData&_tag={data}")):
                if re.fullmatch(r"DEV\.WIFI\.AP\d+", i.get("_InstID", "")) and i.get("Enable") == "1":
                    on.add(i["_InstID"])
                    if is_guest:
                        guest.add(i["_InstID"])
        except OSError:
            return set(), set()
    return on, guest


def _block(mac: str, dry_run: bool = True) -> dict:
    on, guest = _enabled_aps()                 # only networks that are switched on; if that can't be read, all of them (safer)
    state = acl_state()
    plan = plan_block(state, mac, on or None)
    for ap in guest:
        if ap in plan["names"]:
            plan["names"][ap] += " (guest Wi-Fi)"
    if dry_run or not (plan["add_rule"] or plan["set_ban"]):
        return {"done": False, "plan": plan, "already": not (plan["add_rule"] or plan["set_ban"])}
    mc = norm_mac(mac).replace("-", ":")
    steps = [("wlan_macfilterrule_lua.lua", {"IF_ACTION": "Apply", "_InstID": "-1", "Interface": ap, "MACAddress": mc}) for ap in plan["add_rule"]]
    steps += [("wlan_macfilteraclpolicy_lua.lua", {"IF_ACTION": "Apply", "_InstID": ap, "ACLPolicy": "Ban"}) for ap in plan["set_ban"]]
    for tag, f in steps:  # rules first, then the black-list switch; stop at the first error rather than half-apply silently
        r = _post(tag, f)
        if r != "SUCC":
            return {"done": False, "plan": plan, "error": f"Router answered '{r}' for {f.get('Interface') or f['_InstID']}"}
    after = plan_block(acl_state(), mac, on or None)
    return {"done": not (after["add_rule"] or after["set_ban"]), "plan": plan, "verified": not (after["add_rule"] or after["set_ban"])}


def _unblock(mac: str, dry_run: bool = True) -> dict:
    ids = plan_unblock(acl_state(), mac)
    if dry_run or not ids:
        return {"done": False, "rules": len(ids)}
    for rid in ids:
        r = _post("wlan_macfilterrule_lua.lua", {"IF_ACTION": "Delete", "_InstID": rid})
        if r != "SUCC":
            return {"done": False, "rules": len(ids), "error": f"Router answered '{r}' for {rid}"}
    return {"done": not plan_unblock(acl_state(), mac), "rules": len(ids)}


def _blocked_macs() -> list[str]:
    return sorted({r["mac"] for r in acl_state()["rules"]})


def inspect(*a, **k):
    with _lock:
        need_session()
        return _inspect(*a, **k)


def acl_state(*a, **k):
    with _lock:
        need_session()
        return _acl_state(*a, **k)


def block(*a, **k):
    with _lock:
        return _block(*a, **k)


def unblock(*a, **k):
    with _lock:
        return _unblock(*a, **k)


def blocked_macs(*a, **k):
    with _lock:
        return _blocked_macs(*a, **k)


def connect(*a, **k):
    with _lock:
        return _connect(*a, **k)


def need_session() -> bool:
    """True if we have a live router session; otherwise try once to log in again with the saved login."""
    with _lock:
        if _sess.get("host"):
            return True
        creds, host = load_login(), _last["host"]
        if not creds or not host or _auto["rejected"]:
            return False
        _connect(host, *creds)
        return bool(_sess.get("host"))


def refresh(host, my_net) -> list[dict]:
    """Background heartbeat: log in if needed, then read the device list, all under one lock."""
    with _lock:
        ensure(host, my_net)
        return devices() if status["connected"] else []
