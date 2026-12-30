import ipaddress
import socket
import subprocess
import time

import psutil

from ..parsers.net import parse_gateway, parse_ping_ms

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run(args: list[str], timeout=5) -> str:
    """Always a list, never shell=True: no user text becomes a command line."""
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                              creationflags=NOWIN, errors="replace").stdout
    except (subprocess.TimeoutExpired, OSError):
        return ""


def ping_ms(ip: str, wait_ms=1000) -> float | None:
    return parse_ping_ms(run(["ping", "-n", "1", "-w", str(wait_ms), ip], timeout=wait_ms / 1000 + 2))


def tcp_ms(host: str, port=443, timeout=2.0) -> float | None:
    try:
        ip = socket.getaddrinfo(host, port, socket.AF_INET)[0][4][0]  # resolve first: time the connect only
        t = time.perf_counter()
        with socket.create_connection((ip, port), timeout=timeout):
            return (time.perf_counter() - t) * 1000
    except OSError:
        return None


def dns_ms(name="example.com") -> float | None:
    t = time.perf_counter()
    try:
        socket.getaddrinfo(name, 443)
        return (time.perf_counter() - t) * 1000
    except OSError:
        return None


def gateway() -> str | None:
    return parse_gateway(run(["route", "print", "-4", "0.0.0.0"]))


def local_network() -> tuple[str, ipaddress.IPv4Network] | None:
    """This PC's private IP and subnet (capped at /24). No packet is sent by the UDP connect."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            ip = s.getsockname()[0]
    except OSError:
        return None
    for addrs in psutil.net_if_addrs().values():
        for a in addrs:
            if a.family == socket.AF_INET and a.address == ip and a.netmask:
                net = ipaddress.ip_network(f"{ip}/{a.netmask}", strict=False)
                if not ipaddress.ip_address(ip).is_private:
                    return None
                if net.prefixlen < 24:  # shortcut: scan only our own /24, upgrade if larger LANs matter
                    net = ipaddress.ip_network(f"{ip}/24", strict=False)
                return ip, net
    return None


def my_mac(ip: str) -> str | None:
    for addrs in psutil.net_if_addrs().values():
        if any(a.family == socket.AF_INET and a.address == ip for a in addrs):
            for a in addrs:
                if a.family == psutil.AF_LINK:
                    return a.address.lower().replace(":", "-")
    return None


def wifi_link() -> dict:
    from ..parsers.net import parse_wlan
    return parse_wlan(run(["netsh", "wlan", "show", "interfaces"]))
