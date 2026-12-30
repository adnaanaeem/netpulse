import ipaddress

from netpulse.parsers.net import is_device_ip, parse_arp, parse_gateway, parse_ping_ms

ARP = """
Interface: 192.168.1.3 --- 0x4
  Internet Address      Physical Address      Type
  192.168.1.1           AA-BB-CC-00-11-22     dynamic
  192.168.1.20          aa-bb-cc-00-11-33     dynamic
  192.168.1.255         ff-ff-ff-ff-ff-ff     static
  224.0.0.22            01-00-5e-00-00-16     static
"""
NET = ipaddress.ip_network("192.168.1.0/24")


def test_arp_keeps_dynamic_only():
    assert parse_arp(ARP) == [("192.168.1.1", "aa-bb-cc-00-11-22"), ("192.168.1.20", "aa-bb-cc-00-11-33")]


def test_ping():
    assert parse_ping_ms("Reply from 1.1.1.1: bytes=32 time=14ms TTL=57") == 14
    assert parse_ping_ms("Reply from 192.168.1.1: bytes=32 time<1ms TTL=64") == 0.5
    assert parse_ping_ms("Request timed out.") is None
    assert parse_ping_ms("Reply from 192.168.1.3: Destination host unreachable.") is None


def test_gateway_lowest_metric():
    t = """   0.0.0.0   0.0.0.0   10.0.0.1   10.0.0.9   50
   0.0.0.0   0.0.0.0   192.168.1.1   192.168.1.3   35"""
    assert parse_gateway(t) == "192.168.1.1"
    assert parse_gateway("nothing") is None


def test_device_filter():
    assert is_device_ip("192.168.1.20", "aa-bb-cc-00-11-33", NET)
    assert not is_device_ip("192.168.1.255", "ff-ff-ff-ff-ff-ff", NET)   # broadcast
    assert not is_device_ip("224.0.0.22", "01-00-5e-00-00-16", NET)      # multicast
    assert not is_device_ip("10.1.1.5", "aa-bb-cc-00-11-33", NET)        # other subnet


def test_tracert():
    from netpulse.parsers.net import parse_tracert
    t = """  1    <1 ms    <1 ms    <1 ms  192.168.1.1
  2     *        *        *     Request timed out.
  3    12 ms    14 ms    11 ms  10.20.30.1
"""
    assert parse_tracert(t) == [{"hop": 1, "ip": "192.168.1.1", "ms": 1}, {"hop": 2, "ip": None, "ms": None},
                                {"hop": 3, "ip": "10.20.30.1", "ms": 11}]


def test_av_and_firewall():
    from netpulse.parsers.net import parse_av, parse_firewall
    assert parse_av('{"displayName":"Defender","productState":397568}') == [{"name": "Defender", "on": True, "up_to_date": True}]
    assert parse_av('[{"displayName":"X","productState":397584}]')[0]["up_to_date"] is False
    assert parse_av("garbage") == []
    assert parse_firewall('[{"Name":"Domain","Enabled":1},{"Name":"Public","Enabled":0}]') == {"Domain": True, "Public": False}
    assert parse_firewall("") is None


def test_explain_uses_live_data():
    from netpulse.explain import explain
    c = {"up": False, "outages": [], "traffic": {"down": 1e6, "up": 0}, "ping": [], "devices": [], "groups": [],
         "protection": None, "speed": None, "latency": []}
    assert "down" in explain("internet", c).lower()
    assert "8.0 Mbps" in explain("traffic", c)
    assert "No speed test yet" in explain("speed", c)


def test_zte_parse_and_login_hash():
    from netpulse.collectors.router import gateway_ok, password_hash
    from netpulse.parsers.zte import parse_instances
    xml = """<OBJ_ACCESSDEV_ID><Instance>
      <ParaName>HostName</ParaName><ParaValue>Galaxy-S23</ParaValue>
      <ParaName>MACAddress</ParaName><ParaValue>AA:BB:CC:00:11:22</ParaValue>
      <ParaName>IPAddress</ParaName><ParaValue>192.168.1.51</ParaValue>
      <ParaName>InterfaceType</ParaName><ParaValue>WLAN</ParaValue>
      <ParaName>RSSI</ParaName><ParaValue>-58</ParaValue></Instance>
      <Instance><ParaName>Foo</ParaName><ParaValue>bar</ParaValue></Instance></OBJ_ACCESSDEV_ID>"""
    assert parse_instances(xml) == [{"mac": "aa-bb-cc-00-11-22", "ip": "192.168.1.51", "name": "Galaxy-S23", "link": "Wi-Fi", "rssi": -58}]
    import hashlib
    assert password_hash("pw", "123") == hashlib.sha256(b"pw123").hexdigest()
    net = ipaddress.ip_network("192.168.1.0/24")
    assert gateway_ok("192.168.1.1", net) and not gateway_ok("8.8.8.8", net) and not gateway_ok("10.0.0.1", net) and not gateway_ok(None, net)


def test_parse_wlan_never_returns_ssid():
    from netpulse.parsers.net import parse_wlan
    t = """    Name                   : Wi-Fi
    SSID                   : MyHomeNetwork
    Band                   : 5 GHz
    Receive rate (Mbps)    : 52
    Transmit rate (Mbps)   : 413
    Signal                 : 83%
"""
    r = parse_wlan(t)
    assert r == {"rx": 52.0, "tx": 413.0, "band": "5 GHz", "signal": 83}
    assert "MyHomeNetwork" not in str(r)
    assert parse_wlan("There is no wireless interface on the system.") == {}


def test_block_plan_rules():
    from netpulse.parsers.zte import plan_block, plan_unblock
    state = {"aps": [{"id": "DEV.WIFI.AP1", "alias": "SSID1", "policy": "Disabled"},
                     {"id": "DEV.WIFI.AP2", "alias": "SSID2", "policy": "Ban"},
                     {"id": "DEV.WIFI.AP3", "alias": "SSID3", "policy": "Allow"}],
             "rules": [{"id": "R1", "interface": "DEV.WIFI.AP2", "mac": "aa-bb-cc-dd-ee-01"}]}
    p = plan_block(state, "AA:BB:CC:DD:EE:01")
    assert p["set_ban"] == ["DEV.WIFI.AP1"]                       # only a Disabled network is switched to black list
    assert p["add_rule"] == ["DEV.WIFI.AP1"]                      # AP2 already has this rule: no duplicate
    assert p["skipped_allow"] == ["SSID3"]                        # white-list network is never touched
    assert plan_block(state, "aa-bb-cc-dd-ee-02")["add_rule"] == ["DEV.WIFI.AP1", "DEV.WIFI.AP2"]
    assert plan_unblock(state, "aa-bb-cc-dd-ee-01") == ["R1"] and plan_unblock(state, "aa-bb-cc-dd-ee-09") == []


def test_acl_state_parse():
    from netpulse.parsers.zte import parse_acl_state
    pol = """<OBJ_WLAN_AP_ID><Instance><ParaName>_InstID</ParaName><ParaValue>DEV.WIFI.AP1</ParaValue><ParaName>Alias</ParaName><ParaValue>SSID1</ParaValue><ParaName>ACLPolicy</ParaName><ParaValue>Disabled</ParaValue></Instance>
    <Instance><ParaName>_InstID</ParaName><ParaValue>DEV.WIFI.RD1</ParaValue><ParaName>Band</ParaName><ParaValue>2.4GHz</ParaValue></Instance></OBJ_WLAN_AP_ID>"""
    rule = """<OBJ_ACLCFG_ID><Instance><ParaName>_InstID</ParaName><ParaValue>DEV.WIFI.ACL1</ParaValue><ParaName>Interface</ParaName><ParaValue>DEV.WIFI.AP1</ParaValue><ParaName>MACAddress</ParaName><ParaValue>AA:BB:CC:DD:EE:01</ParaValue></Instance></OBJ_ACLCFG_ID>"""
    s = parse_acl_state(pol, rule)
    assert s["aps"] == [{"id": "DEV.WIFI.AP1", "alias": "SSID1", "policy": "Disabled"}]     # radios are not networks
    assert s["rules"] == [{"id": "DEV.WIFI.ACL1", "interface": "DEV.WIFI.AP1", "mac": "aa-bb-cc-dd-ee-01"}]


def test_client_stats_and_port_names():
    from netpulse.parsers.zte import parse_client_stats, parse_port_names
    stats = """<OBJ_WLAN_ASSOC_ID><Instance><ParaName>_InstID</ParaName><ParaValue>DEV.WIFI.AP7.AD1</ParaValue><ParaName>MACAddress</ParaName><ParaValue>AA:BB:CC:00:11:22</ParaValue>
      <ParaName>RSSI</ParaName><ParaValue>-58</ParaValue><ParaName>SNR</ParaName><ParaValue>32</ParaValue>
      <ParaName>TxRate</ParaName><ParaValue>86000</ParaValue><ParaName>RxRate</ParaName><ParaValue>58000</ParaValue><ParaName>BAND</ParaName><ParaValue>2.4GHz</ParaValue></Instance></OBJ_WLAN_ASSOC_ID>"""
    assert parse_client_stats(stats) == {"aa-bb-cc-00-11-22": {"rssi": -58, "snr": 32, "band": "5 GHz", "tx": 86, "rx": 58}}
    ports = """<X><Instance><ParaName>MACAddr</ParaName><ParaValue>aa:bb:cc:00:11:22</ParaValue><ParaName>PhyPortName</ParaName><ParaValue>SSID7</ParaValue></Instance>
      <Instance><ParaName>MACAddr</ParaName><ParaValue>aa:bb:cc:00:11:33</ParaValue><ParaName>PhyPortName</ParaName><ParaValue>LAN2</ParaValue></Instance></X>"""
    assert parse_port_names(ports) == {"aa-bb-cc-00-11-22": "Wi-Fi", "aa-bb-cc-00-11-33": "Cable"}
