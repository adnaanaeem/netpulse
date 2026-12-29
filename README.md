# NetPulse

A home network dashboard for Windows 10/11. It runs on your PC, opens in your browser, and explains what it shows in plain English.

- No telemetry, no accounts. The server listens on `127.0.0.1` only and rejects any other Host/Origin.
- Works without admin rights. Where a feature needs them, the screen says so.
- Outbound traffic is limited to connectivity checks, latency tests, and a speed test that runs only when you click it.

## What it shows
Internet status and outage history, ping/jitter/loss, live traffic, devices on your network (manufacturer, type, rename, trust, new-device alerts), programs using the internet, antivirus / firewall / Windows Update / Remote Desktop status, response time to 10 cities, speed test, traceroute, netstat, and an "Explain this" button on each panel.

## Limits (by design: no faked data)
- **Per-device data usage is not available.** Only your router can see other devices' traffic.
- Device models appear only if the device announces one (UPnP). Phones and laptops use private MAC addresses, so their maker can't be known.
- Without admin rights, some programs' names are hidden by Windows; the screen says "Needs admin to see".
- City response times use cloud data-centre endpoints and are approximate.

## Run
```powershell
pip install -r requirements.txt
python run.py
```
The browser opens at http://127.0.0.1:8765/. Data is stored in `%LOCALAPPDATA%\NetPulse\netpulse.db`.

## Test
```powershell
python -m pytest -q
```

## Build the .exe (not yet verified)
```powershell
pip install pyinstaller
pyinstaller --onefile --add-data "static;static" --add-data "netpulse/data;netpulse/data" --name NetPulse run.py
```

## Status
Phase 1 (core dashboard) and Phase 2 (protection, tools, map, explanations, device details) are built. Phase 3 (practice drills, HTML report, colour themes) is next. See `HANDOFF.md` for the plan and log.

## Licence
MIT, see `LICENSE`. Third-party data: see `NOTICE.md`.
