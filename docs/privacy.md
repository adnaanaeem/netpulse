# NetPulse privacy policy

**Last updated: 30 December 2026**

This policy covers the NetPulse app for Windows, also listed on the Microsoft Store as **NetPulse Home**.

## In short
NetPulse does **not** collect your data. It has no accounts, no advertising and no analytics, and it sends nothing to the developer. Everything it learns about your PC and your home network stays on your PC.

## What NetPulse looks at (on your PC and home network only)
- **Devices on your home network:** IP addresses, MAC addresses, device names that the network reveals, and the manufacturer, looked up from a table that ships inside the app (no online lookup). It asks the local network which devices are present (ping, ARP, UPnP/SSDP discovery).
- **Your PC:** which programs have internet connections (program name, remote address and port), Windows security status (antivirus, firewall, last update date, Remote Desktop on or off), and your Wi-Fi link speed, band and signal strength.
- **Your router, only if you connect it:** the device list the router reports (names, Wi-Fi or cable, signal strength) and its Wi-Fi MAC-filter lists. NetPulse changes the router's MAC filter only when you press Block or Unblock and confirm.

## What NetPulse stores, and where
- A small database in `%LOCALAPPDATA%\NetPulse` on your PC: the device list, names you give devices, your "Mine / Not mine" choices, outage history and alerts. It never leaves your PC.
- Your router login, **only if you leave "Remember on this PC" ticked**, in Windows Credential Manager (encrypted for your Windows account). It is sent only to your router on your home network. **Disconnect & forget login** deletes it.
- Your colour theme, device filter and plan speed, in your browser's local storage on this PC.

## What leaves your PC
NetPulse makes only these internet requests, and none of them carry your device list or any personal data:
- **Connectivity checks** every few seconds: a connection to public servers at 1.1.1.1 (Cloudflare) and 8.8.8.8 (Google), and a DNS lookup of a public name.
- **Response-time map:** a connection to Amazon Web Services regional endpoints (`ec2.<region>.amazonaws.com`) in ten cities. It does not find or use your location.
- **Speed test and traceroute, only when you click them:** the speed test downloads and uploads test data with Cloudflare (`speed.cloudflare.com`); traceroute contacts the name or address you type.

Like any website or server you connect to, those services can see your public IP address. Their own privacy policies apply to what they do with it.

## The local web server
The dashboard is a web page served by NetPulse on `127.0.0.1` (your own PC) only. Other devices cannot reach it, and it rejects requests from other websites.

## Sharing and selling
NetPulse does not sell, share or disclose any information, because it never receives any.

## Children
NetPulse is not directed at children and does not knowingly collect information from anyone.

## Deleting your data
Uninstall NetPulse (it offers to delete the saved data), or delete the folder `%LOCALAPPDATA%\NetPulse`, and use **Disconnect & forget login** in the app to remove the saved router login.

## Changes and contact
If this policy changes, the new version will be published at this address with a new date. Questions or concerns: please open an issue at [github.com/adnaanaeem/netpulse/issues](https://github.com/adnaanaeem/netpulse/issues).
