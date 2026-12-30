# Microsoft Store listing: NetPulse Home

Product name (reserved): **NetPulse Home**  ·  Type: MSIX app  ·  Category: Utilities & tools (Networking)
Privacy policy URL: https://adnaanaeem.github.io/netpulse/privacy
Website / support: https://github.com/adnaanaeem/netpulse  ·  Support: https://github.com/adnaanaeem/netpulse/issues

## Short description (up to 200 characters)
See what is happening on your home network, in plain English: devices, Wi-Fi signal, speed and internet status. No accounts, no telemetry.

## Description
NetPulse Home is a home network dashboard that explains what it shows in plain English. It runs on your PC and opens in your browser. Nothing is sent to the developer: no accounts, no ads, no tracking.

See at a glance whether your internet is working, how fast it is, and who is on your network.

WHAT YOU GET
• Internet status that turns red when it is down, with an outage history
• Ping, jitter and packet loss to your router, Cloudflare and Google, plus live traffic
• Every device on your network, with its type and manufacturer, Wi-Fi signal bars from green to red, and online or offline status
• Mark devices "Mine" or "Not mine", get an alert when something new joins, and see suggestions for what to check
• A speed test with a live gauge, and a plain-English verdict on whether Wi-Fi or your provider is the limit
• An animated world map of response times to ten cities
• Programs that are using the internet, antivirus, firewall and Windows Update status
• An "Explain this" button on every panel, in simple English
• Four colour themes

OPTIONAL ROUTER CONNECTION
Connect a ZTE web-UI router to see each device's own name, Wi-Fi or cable, and signal strength, and to block or unblock a device in one click. NetPulse always shows exactly what it will change and asks you to confirm first. Your router login stays on your PC.

PRIVATE BY DESIGN
NetPulse only talks to the internet for connectivity checks, latency tests and a speed test that runs only when you click it. The dashboard is served from your own PC and cannot be reached from other devices.

GOOD TO KNOW
• Data use per device is not available: only your router can see other devices' traffic.
• Router features are built for the ZTE web UI. Everything else works with any router.

## Features (bullets, up to 20)
- Internet up/down status with outage history
- Ping, jitter, loss and live traffic
- Devices with Wi-Fi signal bars, manufacturer and type
- Mine / Not mine, new-device alerts and block suggestions
- Speed test with a live gauge and a plain-English verdict
- Animated response-time map to ten cities
- Programs using the internet
- Antivirus, firewall and Windows Update status
- Optional router connection with one-click block and unblock
- Explain this on every panel; four colour themes

## Search terms (up to 7)
home network, wifi monitor, network scanner, internet speed test, router, who is on my wifi, ping

## What's new in this version
First Microsoft Store release of NetPulse: new device cards with Wi-Fi signal bars, a live speed-test gauge, an animated response-time map, and optional router control.

## Screenshots (at least 1366 x 768; use these files)
docs/screenshots/dashboard.png, speed-gauge.png, block-confirm.png (made-up sample data)

## Notes for certification (paste into the "Notes for certification" box)
NetPulse Home is a desktop app (full trust) that shows the status of the user's own home network.
- No sign-in or account is needed. Launch it from the Start menu: it has no window of its own; it starts a local web server on 127.0.0.1 (this PC only) and opens the dashboard in the default browser. To stop it, use the "Quit NetPulse" button at the bottom of the dashboard.
- Why runFullTrust: it reads the local network with ordinary desktop tools (ping, ARP, UPnP discovery), reads Windows security status (Windows Security Center via PowerShell/WMI), reads the Wi-Fi link (netsh), and stores a small database in %LOCALAPPDATA%\NetPulse. These are not possible from a sandboxed app.
- Network behaviour: only connectivity checks (1.1.1.1 and 8.8.8.8), latency tests to AWS regional endpoints, and a speed test (Cloudflare) that runs only when the user clicks it. Nothing is sent to the developer. See the privacy policy.
- The optional router feature needs the user's own router login; reviewers do not need it. It changes the router's Wi-Fi MAC filter only after an explicit confirmation.
- To test: open the dashboard, click "Test speed" to see the gauge, and "Explain this" on any panel.
