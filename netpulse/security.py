"""Request guard (loopback only) and input validation."""
import re

ALLOWED_HOSTS: set[str] = set()  # filled by run.py with "127.0.0.1:port" / "localhost:port"
_MAC = re.compile(r"^([0-9a-f]{2}-){5}[0-9a-f]{2}$")
_HOST = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)*[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$", re.I)


def host_ok(host: str | None) -> bool:
    return (host or "").lower() in ALLOWED_HOSTS


def origin_ok(origin: str | None) -> bool:
    # Browsers omit Origin on same-origin GETs; if present it must be ours.
    return origin is None or origin.lower().removeprefix("http://") in ALLOWED_HOSTS


def valid_mac(mac: str) -> bool:
    return bool(_MAC.match(mac.lower()))


def valid_hostname(name: str) -> bool:
    """Hostname or IPv4 only; used before any value reaches a subprocess argument list."""
    return bool(name) and not name.startswith("-") and bool(_HOST.match(name))
