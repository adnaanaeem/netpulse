"""Windows protection status. Everything here works without admin; what can't be read is reported as None."""
import time
import winreg
from datetime import datetime, timezone

from ..parsers.net import parse_av, parse_firewall
from . import netinfo


def _ps(cmd: str) -> str:
    return netinfo.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd], timeout=20)


def _reg(path: str, name: str):
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def last_update_days() -> int | None:
    v = _reg(r"SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\Results\Install", "LastSuccessTime")
    try:
        t = datetime.strptime(v, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        # Fallback: newest installed update (hotfix) date; readable without admin
        out = _ps("(Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 1).InstalledOn.ToString('yyyy-MM-dd')").strip()
        try:
            t = datetime.strptime(out, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return (datetime.now(timezone.utc) - t).days


def snapshot() -> dict:
    raw = _ps("Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct"
              " | Select-Object displayName,productState | ConvertTo-Json -Compress")
    av = parse_av(raw) if raw.strip() else None  # no output at all = the read failed (slow PowerShell), not "no antivirus"
    fw = parse_firewall(_ps("Get-NetFirewallProfile | Select-Object Name,Enabled | ConvertTo-Json -Compress"))
    rdp = _reg(r"SYSTEM\CurrentControlSet\Control\Terminal Server", "fDenyTSConnections")
    return {"antivirus": av, "firewall": fw, "update_days": last_update_days(),
            "rdp_on": None if rdp is None else rdp == 0, "at": time.time()}
