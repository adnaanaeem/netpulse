<p align="center">
  <a href="https://github.com/adnaanaeem/netpulse/releases/latest"><img src="https://img.shields.io/badge/Download-NetPulse%20for%20Windows-39ff88?style=for-the-badge&logo=windows&logoColor=black" alt="Download NetPulse for Windows"></a>
  <a href="https://apps.microsoft.com/detail/9NRJPNXZB491"><img src="https://img.shields.io/badge/Get%20it%20from-Microsoft%20Store-0078d4?style=for-the-badge&logo=microsoft&logoColor=white" alt="Get NetPulse Home from the Microsoft Store"></a>
</p>
<p align="center">
  <img src="https://img.shields.io/github/v/release/adnaanaeem/netpulse?label=latest&color=1d5c36" alt="Latest release">
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-1d5c36" alt="Windows 10 and 11">
  <img src="https://img.shields.io/badge/licence-MIT-1d5c36" alt="MIT licence">
</p>

# NetPulse

A home network dashboard for Windows 10/11. It runs on your PC, opens in your browser, and explains what it shows in plain English.

- No telemetry, no accounts. The server listens on `127.0.0.1` only and rejects any other Host/Origin.
- Works without admin rights. Where a feature needs them, the screen says so.
- Outbound traffic is limited to connectivity checks, latency tests, and a speed test that runs only when you click it.

## Screenshots
Shown with made-up sample data (see `tools/demo_server.py`); nothing here comes from a real network.

![The NetPulse dashboard](docs/screenshots/dashboard.png)

<table>
  <tr>
    <td width="50%"><b>Live speed test gauge</b><br><img src="docs/screenshots/speed-gauge.png" alt="Speed test popup with a live gauge"></td>
    <td width="50%"><b>Block a device, with a confirmation first</b><br><img src="docs/screenshots/block-confirm.png" alt="Confirmation popup listing exactly what will change on the router"></td>
  </tr>
</table>

<p align="center"><img src="docs/screenshots/devices.png" width="420" alt="Device list with Wi-Fi signal bars, mine / not mine, and suggestions to block"></p>

## Install (Windows)
1. Click **Download NetPulse for Windows** above and get `NetPulse-Setup-<version>.exe` from the latest release.
2. Run it. No administrator rights are needed; it installs for your user and adds a Start Menu entry.
3. Start **NetPulse**. A small window opens (close it to stop NetPulse) and your browser shows the dashboard.

Windows may show **"Windows protected your PC"** because the installer is not code-signed yet. Choose **More info**, then **Run anyway**. The full source is in this repository, so you can also build it yourself (below).

## What it shows
Internet status and outage history, ping/jitter/loss, live traffic, devices on your network (manufacturer, type, rename, mine / not mine, new-device alerts, Wi-Fi signal strength and Wi-Fi or cable when your router is connected), programs using the internet, antivirus / firewall / Windows Update / Remote Desktop status, an animated map of response times to ten cities, a speed test with a live gauge, traceroute, netstat, and an "Explain this" button on each panel.

## Your router (optional)
Connect a ZTE web-UI router from inside the dashboard to see each device's own name, signal strength and Wi-Fi/cable, and to block or unblock a device with one click. The login is kept in Windows Credential Manager, is sent only to your router on your home network, and can be removed with **Disconnect & forget login**. Blocking uses the router's Wi-Fi MAC filter, always shows what will change first, and asks you to confirm.

## Limits (by design: no faked data)
- **Per-device data usage is not available.** Only your router can see other devices' traffic.
- Device models appear only if the device announces one (UPnP). Phones and laptops use private MAC addresses, so their maker can't be known.
- Without admin rights, some programs' names are hidden by Windows; the screen says "Needs admin to see".
- City response times use cloud data-centre endpoints and are approximate.
- Router features are built for the ZTE web UI; other routers still work for everything else.

## Regenerate the screenshots
```powershell
python tools/demo_server.py
```
Then open `http://127.0.0.1:8800/` (or `/shot/devices`, `/shot/speed`, `/shot/block`) and capture it.

## Run from source
```powershell
pip install -r requirements.txt
python run.py
```
The browser opens at http://127.0.0.1:8765/. Data is stored in `%LOCALAPPDATA%\NetPulse\netpulse.db`.

## Test
```powershell
python -m pytest -q
```

## Build the installer
You need Python 3.11+ and [Inno Setup 6](https://jrsoftware.org/isinfo.php).
```powershell
pip install -r requirements.txt pyinstaller pillow
pyinstaller --noconfirm netpulse.spec
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\netpulse.iss
```
The installer is written to `installer-out\`. Tip: build from a neutral folder (for example `C:\np-build`) so your Windows user name and project path are not embedded in the program.

## Status
See `HANDOFF.md` for the plan and log. Next up: practice incident drills with a saved HTML report.

## Licence
MIT, see `LICENSE`. Third-party data: see `NOTICE.md`.
