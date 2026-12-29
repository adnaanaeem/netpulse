"""Read-only client for a ZTE web-UI router (ZTE firmware family). Credentials live in memory only and go only to the gateway."""
import hashlib
import http.cookiejar
import ipaddress
import json
import re
import time
import urllib.parse
import urllib.request

from ..parsers.zte import parse_instances

_SKIP = re.compile(r"reset|reboot|restart|upgrade|restore|factory|logout|backup|password|passwd|delete|remove", re.I)
_WANT = re.compile(r"lan|wlan|dhcp|dev|host|client|mac|access|assoc|topo|wifi|filter|block|parent", re.I)

status = {"connected": False, "message": "Not connected", "devices": 0, "tags": [], "log": [], "at": None}
_sess: dict = {}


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


def connect(host: str, username: str, password: str) -> dict:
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
        status.update(connected=True, message="Connected", at=time.time())
    except Exception as e:
        _sess.clear()
        status.update(connected=False, message=f"Could not log in: {e}")
    return status


def disconnect():
    _sess.clear()
    status.update(connected=False, message="Not connected", devices=0)


def devices() -> list[dict]:
    """Find the router pages that list clients, return the devices they report. Also records every page tried."""
    if not _sess.get("host"):
        return []
    host, found, log = _sess["host"], {}, []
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
    status.update(log=log[-40:], devices=len(found), at=time.time())
    if not found and status["connected"]:
        status["message"] = "Logged in, but no device list was found on this router model (see log)"
    return list(found.values())
