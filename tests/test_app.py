import ipaddress

import pytest
from fastapi.testclient import TestClient

from netpulse import db, security
from netpulse.collectors import devices


@pytest.fixture()
def client(tmp_path):
    security.ALLOWED_HOSTS.clear()
    security.ALLOWED_HOSTS.update({"127.0.0.1:8765", "localhost:8765"})
    db.init(str(tmp_path / "t.db"))
    from netpulse.main import app
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_guard(client):
    assert client.get("/api/devices").status_code == 200
    assert client.get("/api/devices", headers={"host": "evil.com"}).status_code == 403
    assert client.get("/api/devices", headers={"origin": "http://evil.com"}).status_code == 403
    assert client.get("/api/devices", headers={"origin": "http://127.0.0.1:8765"}).status_code == 200


def test_validation():
    assert security.valid_mac("aa-bb-cc-00-11-22") and not security.valid_mac("aa:bb;rm")
    assert security.valid_hostname("example.com") and security.valid_hostname("8.8.8.8")
    for bad in ("", "-n 5", "a b", "x;calc", "a&b", "$(x)"):
        assert not security.valid_hostname(bad)


def test_new_device_detection(client, monkeypatch):
    net = ipaddress.ip_network("192.168.1.0/24")
    arp = {"text": "  192.168.1.1  aa-bb-cc-00-00-01  dynamic\n"}
    monkeypatch.setattr(devices.netinfo, "local_network", lambda: ("192.168.1.3", net))
    monkeypatch.setattr(devices.netinfo, "ping_ms", lambda *a, **k: None)
    monkeypatch.setattr(devices.netinfo, "my_mac", lambda ip: None)
    monkeypatch.setattr(devices.netinfo, "run", lambda *a, **k: arp["text"])
    monkeypatch.setattr(devices, "_name", lambda ip: None)
    assert devices.scan() == 1                       # first scan: baseline, no "new device" alert
    assert not [a for a in db.q("SELECT * FROM alerts") if a["kind"] == "new_device"]
    arp["text"] += "  192.168.1.9  aa-bb-cc-00-00-09  dynamic\n"
    assert devices.scan() == 2
    alerts = [a for a in db.q("SELECT * FROM alerts") if a["kind"] == "new_device"]
    assert len(alerts) == 1 and "192.168.1.9" in alerts[0]["text"]
    devices.scan()                                   # same devices again: no repeat alert
    assert len([a for a in db.q("SELECT * FROM alerts") if a["kind"] == "new_device"]) == 1


def test_rename_trust(client):
    db.x("INSERT INTO devices(mac,ip,first_seen,last_seen) VALUES('aa-bb-cc-00-00-01','1.1.1.1',0,0)")
    assert client.post("/api/devices/aa-bb-cc-00-00-01/rename", json={"name": "TV"}).status_code == 200
    assert client.post("/api/devices/aa-bb-cc-00-00-01/verdict", json={"verdict": "mine"}).status_code == 200
    d = client.get("/api/devices").json()[0]
    assert d["custom_name"] == "TV" and d["trusted"] == 1
    client.post("/api/devices/aa-bb-cc-00-00-01/verdict", json={"verdict": "not_mine"})
    assert client.get("/api/devices").json()[0]["trusted"] == -1
    assert client.post("/api/devices/aa-bb-cc-00-00-01/verdict", json={"verdict": "x"}).status_code == 400
    assert client.post("/api/devices/bad;mac/rename", json={"name": "x"}).status_code == 400


def test_traceroute_rejects_bad_host(client):
    for bad in ("-d", "a b", "x;calc", "", "$(x)"):
        assert client.post("/api/tools/traceroute", json={"host": bad}).status_code == 400


def test_fingerprint():
    from netpulse.collectors import fingerprint as f
    assert f.is_private_mac("e2-aa-bb-cc-dd-02") and not f.is_private_mac("24-c0-13-aa-bb-cc")
    assert f.vendor("e2-aa-bb-cc-dd-02") is None            # private address: never guess a maker
    assert f.vendor("24-c0-13-aa-bb-cc")                      # real OUI resolves
    assert f.guess_type("", True, False) == "Router"
    assert f.guess_type("Galaxy-S23", False, True) == "Phone / tablet"
    assert f.guess_type("", False, False) == "Unknown"


def test_unwanted_device_alert_once(client, monkeypatch):
    net = ipaddress.ip_network("192.168.1.0/24")
    monkeypatch.setattr(devices.netinfo, "local_network", lambda: ("192.168.1.3", net))
    monkeypatch.setattr(devices.netinfo, "ping_ms", lambda *a, **k: None)
    monkeypatch.setattr(devices.netinfo, "my_mac", lambda ip: None)
    monkeypatch.setattr(devices.netinfo, "gateway", lambda: "192.168.1.1")
    monkeypatch.setattr(devices.netinfo, "run", lambda *a, **k: "  192.168.1.9  aa-bb-cc-00-00-09  dynamic\n")
    monkeypatch.setattr(devices, "_name", lambda ip: None)
    monkeypatch.setattr(devices.fingerprint, "ssdp", lambda net: {})
    devices._alerted.clear()
    devices.scan()
    client.post("/api/devices/aa-bb-cc-00-00-09/verdict", json={"verdict": "not_mine"})
    devices.scan(); devices.scan()
    assert len([a for a in db.q("SELECT * FROM alerts") if "Unwanted" in a["text"]]) == 1


def test_router_connect_needs_gateway(client, monkeypatch):
    from netpulse.main import mon
    monkeypatch.setattr(mon, "gateway", "8.8.8.8")  # public address: must be refused
    r = client.post("/api/router/connect", json={"password": "x"})
    assert r.status_code == 400


def test_router_auto_reconnect(monkeypatch):
    import ipaddress as ip
    from netpulse.collectors import router
    net = ip.ip_network("192.168.1.0/24")
    calls = []
    monkeypatch.setattr(router, "load_login", lambda: ("admin", "pw"))
    monkeypatch.setattr(router, "connect", lambda h, u, p: calls.append((h, u)))
    router.status["connected"] = False
    router._auto.update(last=0.0, rejected=False)
    assert router.ensure("192.168.1.1", net, now=1000)           # first try uses the saved login
    assert not router.ensure("192.168.1.1", net, now=1010)       # rate limited (30 s)
    assert router.ensure("192.168.1.1", net, now=1100)
    router._auto["rejected"] = True
    assert not router.ensure("192.168.1.1", net, now=9999)       # wrong saved password: never hammer the router
    router._auto.update(last=0.0, rejected=False)
    assert not router.ensure("8.8.8.8", net, now=9999)           # only ever the private gateway
    assert calls == [("192.168.1.1", "admin")] * 2


def test_closed_connections_not_listed_as_programs():
    from netpulse.collectors.connections import grouped
    rows = [{"name": "Closed connection (no program)", "pid": 0, "remote": "8.8.8.8", "port": 53, "state": "TIME_WAIT", "restricted": False},
            {"name": "chrome.exe", "pid": 5, "remote": "1.2.3.4", "port": 443, "state": "ESTABLISHED", "restricted": False}]
    assert [g["name"] for g in grouped(rows)] == ["chrome.exe"]


def test_router_inspect_refuses_when_disconnected_or_bad_tag(client):
    from netpulse.collectors import router
    router.disconnect()
    assert client.get("/api/router/inspect", params={"tag": "filterCriteria"}).status_code == 400   # not connected
    router._sess["host"] = "192.168.1.1"
    try:
        for bad in ("../x", "a b", "factoryReset", "rebootNow", "x" * 80):
            assert client.get("/api/router/inspect", params={"tag": bad}).status_code == 400
    finally:
        router._sess.clear()


def test_block_suggestions():
    from netpulse.suggest import reasons
    now = 1_000_000.0
    base = {"role": None, "trusted": 0, "first_seen": now - 600, "custom_name": None, "router_name": None, "name": None, "kind": "Unknown", "vendor": None}
    assert len(reasons(base, now)) == 3                                   # new + no name + unknown type
    assert reasons({**base, "trusted": 1}, now) == []                     # marked Mine: never suggested
    assert reasons({**base, "role": "router"}, now) == []                 # router / this PC: never suggested
    assert reasons({**base, "trusted": -1}, now) == ["You marked this device as not yours"]
    assert reasons({**base, "first_seen": now - 10 * 86400, "name": "Galaxy"}, now) == []   # one weak sign only: no suggestion


def test_merge_phone_that_changed_private_mac(client):
    ins = "INSERT INTO devices(mac,ip,router_name,trusted,custom_name,first_seen,last_seen) VALUES(?,?,?,?,?,?,?)"
    db.x(ins, ("e2-aa-bb-cc-dd-03", "192.168.1.4", "Redmi", 1, "Ali phone", 1000, 5000))       # old address, last seen 5000
    db.x(ins, ("c6-aa-bb-cc-dd-01", "192.168.1.50", "Redmi", 0, None, 6000, 9000))             # new address, first seen after
    assert devices.merge_changed_macs() == 1
    rows = db.q("SELECT * FROM devices")
    assert len(rows) == 1 and rows[0]["mac"] == "c6-aa-bb-cc-dd-01"
    assert rows[0]["trusted"] == 1 and rows[0]["custom_name"] == "Ali phone" and rows[0]["first_seen"] == 1000


def test_same_model_two_phones_not_merged(client):
    ins = "INSERT INTO devices(mac,ip,router_name,trusted,first_seen,last_seen) VALUES(?,?,?,?,?,?)"
    db.x(ins, ("e2-aa-bb-cc-dd-03", "192.168.1.4", "Redmi", 1, 1000, 9000))   # both online together: two phones
    db.x(ins, ("c6-aa-bb-cc-dd-01", "192.168.1.50", "Redmi", 0, 2000, 9000))
    assert devices.merge_changed_macs() == 0 and len(db.q("SELECT * FROM devices")) == 2


def test_live_speed_window_survives_a_long_gap():
    from netpulse.collectors import tools
    win = [(0.0, 0)]
    tools._live("down", win, 5.0, 1_000_000)      # 5 s gap between chunks: window must not empty
    tools._live("down", win, 5.3, 2_000_000)
    assert tools.LIVE["phase"] == "down" and tools.LIVE["mbps"] > 0


def test_block_endpoint_guards(client, monkeypatch):
    from netpulse.collectors import router
    from netpulse.main import mon
    db.x("INSERT INTO devices(mac,ip,first_seen,last_seen) VALUES('aa-bb-cc-00-00-07','192.168.1.7',0,0)")
    db.x("INSERT INTO devices(mac,ip,first_seen,last_seen) VALUES('aa-bb-cc-00-00-01','192.168.1.1',0,0)")
    monkeypatch.setattr(mon, "gateway", "192.168.1.1")
    monkeypatch.setattr(router, "block", lambda mac, dry: {"done": False, "plan": {"called": mac, "dry": dry}})
    monkeypatch.setattr(router, "need_session", lambda: False)
    assert client.post("/api/router/block", json={"mac": "aa-bb-cc-00-00-07"}).status_code == 400   # router not connected
    monkeypatch.setattr(router, "need_session", lambda: True)
    try:
        assert client.post("/api/router/block", json={"mac": "bad;mac"}).status_code == 400
        assert client.post("/api/router/block", json={"mac": "aa-bb-cc-00-00-99"}).status_code == 404  # not a known device
        assert client.post("/api/router/block", json={"mac": "aa-bb-cc-00-00-01"}).status_code == 400  # the router itself
        r = client.post("/api/router/block", json={"mac": "aa-bb-cc-00-00-07"}).json()                 # no confirm: plan only
        assert r["plan"]["dry"] is True
        r = client.post("/api/router/block", json={"mac": "aa-bb-cc-00-00-07", "confirm": True}).json()
        assert r["plan"]["dry"] is False
    finally:
        router.status["connected"] = False


def test_about_and_quit_are_guarded(client, monkeypatch):
    from netpulse import main
    assert client.get("/api/about").json()["app"] == "NetPulse"
    assert client.post("/api/quit", headers={"host": "evil.com"}).status_code == 403          # wrong Host: never stops the app
    assert client.post("/api/quit", headers={"origin": "http://evil.com"}).status_code == 403  # a web page elsewhere cannot stop it
    started = []
    monkeypatch.setattr(main.threading, "Timer", lambda delay, fn, args: type("T", (), {"start": lambda self: started.append(fn)})())
    assert client.post("/api/quit").json() == {"ok": True} and started == [main.os._exit]      # never really exits inside a test
