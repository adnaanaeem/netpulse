# NetPulse: Handoff Log

Read this first. It lets a new Claude account or session continue without prior context.
Keep it updated after every phase, bug fix and decision. Newest entries go at the top of each log section.

## 1. Product
- **Name:** NetPulse (working name). The banner calls it "SOC Dashboard: Your Home SOC/NOC Dashboard".
- **What:** Windows 10/11 desktop app. A local web dashboard (browser opens automatically) showing PC and home-network activity, explained in simple English for beginners.
- **Original inputs (kept locally, not in the public repo):** a spec text file and a banner image showing the target look (dark green "control room" 16:9 dashboard, sample data). Everything in this file summarises them.

## 2. Tech and hard rules
- Python 3 + FastAPI + psutil + SQLite. Frontend: plain HTML/CSS/JS, all local, no CDN.
- Server on 127.0.0.1 only; reject any other Host or Origin.
- Opens the browser automatically; packaged with PyInstaller as an .exe.
- Must work without admin; if a feature needs admin, say so on screen.
- No telemetry, accounts or data sent anywhere. Outbound only: connectivity checks, latency tests, speed test (only on click).
- Scan only the private subnet this PC is on.
- Never build shell commands from user input; validate hostnames; pass args as a list.
- Never fake data. If something can't be done reliably on Windows, say so on screen and here.
- Drills are labelled simulations and must not change system settings.

## 3. Working rules (from the user)
- Show folder structure and plan first, wait for OK. **(Status: awaiting OK, see section 6.)**
- Build one phase at a time. After each: run it, test it, tell the user what to check.
- Unit tests for parsing and device detection.
- README with run and build steps.
- Keep this file updated.

## 4. Planned structure
```
NetPulse-Network-Tool/
├─ HANDOFF.md, README.md, requirements.txt, netpulse.spec, run.py
├─ netpulse/
│  ├─ main.py  security.py  db.py  explain.py  alerts.py
│  ├─ collectors/ internet.py devices.py connections.py traffic.py ping.py
│  │              security_status.py tools.py latency.py
│  ├─ parsers/    arp, netstat, tracert (pure functions)
│  └─ drills/
├─ static/ index.html, css/ (themes.css), js/, world map SVG
└─ tests/
```

## 5. Phase plan
Banner panels: header clock + status, traffic, protection, ping, world map, programs online, internet speed, alerts, devices online, bottom toolbar (Test speed, Traceroute, Netstat, Simple view, Show names, Full screen, Name devices, Colours, Learn).

### Phase 1: core dashboard (status: BUILT 2026-12-29, awaiting user visual check)
1. Server shell, Host/Origin guard, SQLite, auto-open browser, 16:9 grid layout.
2. Internet status every ~5 s, red screen when down, outage history.
3. Ping panel: router (gateway), Cloudflare, Google, DNS lookup; jitter and loss.
4. Live traffic (psutil net_io_counters).
5. Devices: IP, MAC, name, first/last seen, rename, trusted flag, new-device alert.
6. Programs using the internet: grouped by app, with raw detail view (name, PID, remote, port, state).
7. Alerts feed.

### Phase 2: status and tools (status: BUILT 2026-12-29; speed test not yet clicked live)
- Antivirus, firewall, Windows Update, Remote Desktop status.
- Speed test (click only), traceroute, netstat buttons.
- World map: response time to 10 cities.
- "Explain this" / Learn mode using live data.

### Phase 3: drills, report, themes (NOT STARTED)
- Drills: internet down, websites not opening, unknown device (simulations only).
- Drill report saved as HTML.
- Four colour themes; Simple view; Show names (hide names).

## 6. Open decisions (ask the user / assumed defaults)
| Question | Default if no answer |
|---|---|
| Python 3.11+ installed? | assume yes |
| Speed test endpoint: Cloudflare public files, on click only | yes |
| Device scan interval | every 60 s |
| Product name | NetPulse |

Current state: user approved; defaults accepted. Phase 1 built. Environment: Python 3.14, FastAPI 0.170, Windows 11.

## 7. Known Windows limits (do not fake these)
- ARP shows only devices that answered/sent traffic; sleeping phones may be missing; names often unknown, so show "Unknown".
- Without admin, psutil can't see other users'/system processes' connections; show "needs admin to see".
- AV/firewall: WMI SecurityCenter2 works without admin. Windows Update pending state can't be read reliably without admin: show last installed hotfix date only.
- City latency uses public hosts that approximate each city; label as approximate (CDNs may answer elsewhere).
- Protocol label (HTTPS etc.) is inferred from the port only.
- Scans capped at /24.

## 8. Decision log
- 2026-12-29: Plan written from `Product PLans.txt` and the banner image. Ping panel, traffic, Remote Desktop, alerts feed, grouped programs and toolbar toggles added from the banner. HANDOFF.md created.

## 9. Bug / fix log
- 2026-12-29: User asked that device names NOT be blurred. Names are now visible by default; toolbar button is 'Hide names' (opt-in blur for screenshots). Files: static/index.html, static/js/app.js.

## 10. Test log
- 2026-12-29 Phase 1: pytest 8 passed (arp/ping/gateway parsers, device filter, Host/Origin guard, hostname/MAC validation, new-device alert, rename/trust). Live run: gateway found, 9 devices found, 307 connections (192 need admin), evil Host/Origin got 403. Router ping on this network ~300 ms with ~40% loss over 1 s timeout: real network behaviour, not faked. NOT yet checked: visual layout in browser, outage red screen (needs a real disconnect), PyInstaller build.

## 11. Next step
User checks Phase 1 in browser (http://127.0.0.1:8765/), then start Phase 2. Open items: red-screen outage test, PyInstaller on Python 3.14 (may need 3.12/3.13), speed endpoint confirm.

## 12. Phase 2 notes (2026-12-29)
- Protection: Defender/AV via WMI SecurityCenter2, firewall via Get-NetFirewallProfile, Windows Update date from registry with Get-HotFix fallback, Remote Desktop from registry. All work without admin.
- Tools: speed test (Cloudflare public endpoint, only on click), traceroute (hostname validated, list args), netstat -ano (no -b: needs admin).
- World map: 10 AWS region endpoints (TCP connect time), labelled approximate. Outline is Natural Earth 110m (public domain), stored locally in static/js/world.js.
- Explain this: rule-based text from live data (netpulse/explain.py). Learn button opens all.
- Device details: manufacturer from local OUI table (netpulse/data/oui.tsv, from Wireshark manuf / IEEE), type guessed from name/maker, model only if the device announces it via UPnP (SSDP). Phones/laptops use private MAC addresses, so their maker can't be known: shown as such.
- **Per-device data usage is NOT possible** from a normal Windows PC: only the router (or admin packet capture on a mirrored port) sees other devices' traffic. Do not fake it. UI says so.
- Fixed: Ping list had bullets/no spacing (div instead of ul).

## 13. Router integration + device verdicts (2026-12-29)
- Target router: ZTE web UI (login page uses Frm_Username/Frm_Password, SHA256(password+token), `_type=loginData&_tag=login_token` then `login_entry`). Client: netpulse/collectors/router.py, parser: netpulse/parsers/zte.py.
- Read-only. Credentials typed by the user into the in-app dialog, sent only to the default gateway (must be private + inside our subnet). No auto-retry (router may lock after failed logins).
- After login the client tries every menu tag that looks relevant (lan/wlan/dhcp/dev/host/client/mac/access...) via `?_type=menuData&_tag=`, parses any `<Instance>` with a MAC + IPv4, and shows what it tried in the Connect-router dialog log. **NOT YET TESTED against the real router (needs the user's password typed in the app).** Next step: user connects, reports the dialog log, then adjust tags/parsing.
- Verdicts: devices.trusted is now 1 = Mine, 0 = to review, -1 = Not mine. 'Not mine' devices raise an alert once each time they appear. Online dot = seen in last 150 s.
- Blocking: NOT implemented on purpose. Windows cannot block other devices (ARP spoofing is an attack, not allowed). Router MAC filter needs write calls whose format is unknown until the filter page is seen; a wrong write (e.g. whitelist mode) could lock the owner out. UI shows a 'Block...' helper with the MAC and safe manual steps. Implement later only after reading the real filter page, with a confirm dialog and a guard against blocking own PC or the gateway.
- Device name priority: custom name > router name > reverse DNS name.
- 2026-12-29 (later): router login now **saved in Windows Credential Manager** (keyring, service 'NetPulse', key 'router'; encrypted for the Windows user, not a file; any program running as the same Windows user could read it). 'Remember' checkbox in the dialog (default on). On start and whenever the session ends, `router.ensure()` logs in again with the saved login: at most once per 5 min, never again after a rejected password (avoids router lockout). 'Disconnect & forget login' deletes it. The router's admin UI usually allows one admin session at a time, so NetPulse's login may log the owner out of the router web page (and vice versa).
- Router device page that works on the tested router: tag `wlan_homepage_lua.lua` (returns names for the Wi-Fi clients). Wi-Fi/cable and signal fields not yet mapped; the dialog log now lists field names per page to finish that.

## 14. UI redesign applied (2026-12-29)
- Design canvas (Claude artifact 'NetPulse dashboard') was approved and applied to static/index.html, css/style.css, js/app.js with live data. Layout: left = Traffic, Protection, Ping, Outage history, Alerts; middle = world map (dots + city chips), Programs (with bars), Internet speed; right = Devices. Page now scrolls as a whole (no per-column scrolling); 2 columns under 1180 px, 1 under 760 px.
- Colours button cycles 4 themes (emerald, ocean, amber, violet) via `body[data-theme]` CSS variables, saved in localStorage; the red outage state overrides any theme. Learn opens every Explain box. Alerts list shows the latest 8.

## 15. Blocking groundwork + suggestions (2026-12-29)
- 'Suggested to block' box above the device list (netpulse/suggest.py): flags Not mine devices, and unconfirmed devices with 2+ weak signs (new < 24 h, no name, unknown type). Never suggests Mine devices, this PC or the router. Wording says these are suggestions, not proof.
- Block... is offered on every device except this PC and the router (API field `role`). It still only shows manual MAC-filter steps.
- Added read-only `GET /api/router/inspect?tag=` (router.inspect) that returns field names/structure of a router page (menuView + menuData), refusing reset/reboot/etc. names. PURPOSE: after the user reconnects the router (Connect router, Remember ticked), inspect tags `filterCriteria` and `parentCtrl` (and any other MAC-filter page found in the dialog log), read how the filter form is submitted, then build one-click blocking WITH a confirm dialog, a guard against blocking this PC/the router, and no change of filter mode (never switch to allow-list). NOT built yet: waiting for the user to reconnect the router.
- Closed connections (PID 0, TIME_WAIT) are no longer labelled 'needs admin' and are not counted as programs.

## 16. Duplicate devices after a MAC/IP change (2026-12-30)
- Cause: phones with private Wi-Fi addresses can get a new MAC (and a new IP), and devices are keyed by MAC, so the same phone showed up twice.
- Fix: `devices.merge_changed_macs()` runs after each scan (after router names are merged). Entries merge only if they share a name, both MACs are private, and they were never online together. Verdict, custom name and first_seen carry over; an info alert says it merged. Two phones of the same model online together are NOT merged. Tests cover both cases.
- Privacy rule for this repo: never put real device names, MACs or IPs from the owner's network in code, tests or notes. Tests use made-up addresses.
- 'Test speed did nothing' came from the app not running while the page stayed open. The speed test itself works.

## 17. Speed test redesign (2026-12-30)
- Popup gauge (`#sdlg`) while a test runs, result then shown in the compact Internet speed panel (download/upload cards with % of plan, 'What this means' verdict, Wi-Fi link reading, plan input saved in localStorage as `np-plan`). Design source: Claude artifact 'Speed test panel'.
- Backend: `tools.speedtest()` now reports `tools.LIVE` (phase + Mbps over the last 0.7 s), supports `tools.CANCEL` (POST /api/tools/speedtest/cancel), uploads in chunks with a small send buffer so the live number is honest. `GET /api/wifi` returns the router-to-PC link speed, band and signal from `netsh wlan show interfaces` (SSID is never returned).
- Bug found by live testing and fixed: live window could empty after a long gap between chunks (IndexError). Test added.
- Gauge is skipped when the OS asks for reduced motion (a text status is shown instead). Esc or Cancel stops the test.
- Router: reading the Wi-Fi advanced page showed a per-network MAC filter (tags `wlan_macfilteraclpolicy_lua.lua` policy and `wlan_macfilterrule_lua.lua` rule list; the global on/off lives on `filterCriteria` via `firewall_filterglobal_lua.lua`). Still NOT built: one-click Block. Next: read those two pages (read-only), then write with a confirm dialog, never switching the filter to allow-list mode, never blocking this PC or the router.

## 18. UI audit (2026-12-30)
- Checked by script (overlap / cut-off text / sideways scroll) and by screenshots at 1440, 1180, 900 and 420 px. Fixed: panel headings are now a flex row (the floated Explain button used to hang into the Suggested-to-block box), Programs rows move details below the name in narrow panels (container query), alert times never wrap, stale 'Windows Media Connect' model cleared on start.
- Speed popup verified: Cancel, Esc, and all four themes (emerald, ocean, amber, violet).
- One-click Block still NOT built. Blocker: the saved router login was gone from Windows Credential Manager (Disconnect & forget login was probably clicked), so the filter pages could not be read. Next: user reconnects (Remember ticked), then read `wlanAdvanced` (menuView) for the MAC-filter form fields and POST format, then build.

## 19. Animated ping map (2026-12-30)
- Map is now an animated ping view: arcs from the nearest measured city (lowest latency = the origin; we never geolocate the user) to each other city, a white ping travels out and back along each arc (trip time = latency x 5, shown slow-motion), a ripple pulses on arrival, and city name + ms are written on the map (HTML labels positioned by %, collision-free placement table `PLACE` in app.js). Rebuilds only when a trip time changes by ~40 ms; label numbers update live.
- Narrow panels (< 520 px, container query) hide the map labels and show the chip list instead. Reduced motion: no animation, arcs and dots only.
- World outline regenerated: Antarctica dropped and date-line crossings split, which removed the stray horizontal lines across the map (static/js/world.js).
- Router block work, findings so far (nothing written to the router yet): Wi-Fi MAC filter = per-SSID policy (`wlan_macfilteraclpolicy_lua.lua`, field ACLPolicy: Disabled / Ban = black list / Allow = white list, instances DEV.WIFI.AP1..AP8) and a rule list (`wlan_macfilterrule_lua.lua`, object OBJ_ACLCFG_ID, fields Interface = DEV.WIFI.APn and MACAddress). Writes are POSTs with `IF_ACTION=Apply`, `_InstID` (-1 for new) and `_sessionTOKEN` (the start page's `_sessionTmpToken`, \xNN-escaped). Integrity header only if commConf.IntegCheck is set (not yet confirmed). Never change a policy that is 'Allow'. Wi-Fi may restart on Apply.

## 20. One-click Block built, NOT yet verified against the real router (2026-12-30)
- BUG FOUND (mine): a test called `router.disconnect()`, which also deletes the saved login from Windows Credential Manager, so every pytest run wiped the owner's saved router login. Fixed: `tests/conftest.py` replaces keyring with an in-memory store for the whole suite. Never let tests touch the real credential store.
- Code: `router.block/unblock/blocked_macs/acl_state` (netpulse/collectors/router.py), pure planning in `parsers/zte.py` (`plan_block`, `plan_unblock`, `parse_acl_state`), API `POST /api/router/block|unblock {mac, confirm}` (no confirm = plan only), `GET /api/router/blocked`. Guards: never this PC or the router, device must be known, router must be connected, a network in white-list (Allow) mode is never touched, existing rules never duplicated, stops at the first router error, verifies by re-reading.
- UI: Block... opens a confirmation popup listing exactly what will change (and warns that Wi-Fi may restart for a few seconds); blocked devices show 'Unblock...' and 'Blocked on your router'. If the router is not connected it falls back to the manual steps.
- UNVERIFIED on the real router: the POST format (token from the start page, `IF_ACTION=Apply`, `_InstID=-1`, `Interface`, `MACAddress`), the Delete action for unblock, and whether `commConf.IntegCheck` (a 'Check' header) is required. Plan currently covers all 8 SSIDs; still to check which are switched on (wlanBasic) so only those change. First live test should be Block then Unblock on the device marked Not mine.

## 21. Router session quirks (learned the hard way, 2026-12-30)
- After login the client MUST reload the start page (`GET /`), like the browser does on `login_need_refresh`; without it every data read returns SessionTimeout.
- The router remembers the LAST VIEWED PAGE per session: data tags only work while their page is the current one. Reading Wi-Fi settings (`menuView&_tag=wlanAdvanced`) breaks the Home reads until `menuView&_tag=homePage` is viewed again. So: every device read first views `homePage`; every ACL read/write first views `wlanAdvanced`; enabled-network reads view `wlanBasic` / `localNetGuestwifi` first. Verified with isolated 100 s timing experiments (A/B/C/D).
- One conversation at a time: all router calls take `router._lock` (RLock); `refresh()` does check-login-read atomically. Two loops logging in at once kills the session.
- Heartbeat: `Monitor._router_loop` reads every 20 s and logs in again if dropped (30 s cooldown, never after a rejected password). Actions also log in on demand (`need_session`).
- Networks: SSID1 (2.4 GHz main) and SSID7 (5 GHz main) are enabled; SSID2 is the 2.4 GHz GUEST network and is also enabled (a blocked device could use it, so blocks include it); the rest are off. A block plan covers only enabled networks (falls back to all if unreadable).
- Dry-run `POST /api/router/block {confirm:false}` verified live: plan = add rule + switch to Black List on SSID1, SSID2 (guest), SSID7. NO write has been performed yet; the first real Block/Unblock must be done by the owner through the confirmation popup.

## 22. Signal strength and cable detection (2026-12-30)
- Router pages: view `localNetStatus` -> data `wlan_client_stat_lua.lua` gives per-device RSSI, SNR, TxRate/RxRate (kbps; Tx = router->device = the device's download), `_InstID` DEV.WIFI.APn.ADm (AP1-4 = 2.4 GHz, AP5-8 = 5 GHz). Its `BAND` field is the channel WIDTH (20/80 MHz), not the radio. View `lanMgrIpv4` -> data `Localnet_LanMgrIpv4_DHCPHostInfo_lua.lua` gives `PhyPortName` per MAC (SSIDn = Wi-Fi, LANn/ETHn = cable).
- Read in `router.devices()` after the Home read; stored in devices columns rssi, band, tx, rx, snr, link. UI: quality word + colour (Excellent >= -55, Good >= -67, Fair >= -75, else Weak), band, link speeds. 'Explain this' mentions weak devices.
- Cable detection is covered by a unit test only: no wired device was online to verify it live.

## 23. Windows build, installer and release 0.1.0 (2026-12-30)
- Build recipe: `netpulse.spec` (PyInstaller 6.22 works on Python 3.14; folder app, console window, icon `assets/netpulse.ico`). Installer: `installer/netpulse.iss` (Inno Setup 6, per-user install, no admin, Start Menu entry, optional desktop icon, uninstall offers to delete saved data in `%LOCALAPPDATA%\NetPulse`).
- Steps: copy the project to a NEUTRAL folder (e.g. `C:\np-build-rN`, excluding .git/docs) so the Windows user name and project path are not embedded; `pyinstaller --noconfirm netpulse.spec`; scan `dist\NetPulse` for the user name / project path (was clean, 740 files); `ISCC installer\netpulse.iss`; output `installer-out\NetPulse-Setup-<version>.exe`.
- Test checklist that was run on the exact installer: silent install, run the installed exe (with `NETPULSE_DATA` pointing at a throwaway folder), read the REAL port from the console banner (8765 may be busy), probe page, favicon, state API, wrong Host and wrong Origin (both 403), device scan, manufacturer lookups, saved-login visibility; then silent uninstall (`unins000.exe /VERYSILENT`). Gotchas: do not give Inno `/LOG` a path in the root of C:\ (access denied dialog); Git Bash can mangle `/DIR=` arguments; `rm -rf` on globs is blocked by the safety check.
- Release: GitHub release v0.1.0 with `NetPulse-Setup-0.1.0.exe` (24.8 MB, SHA-256 in the release notes). The installer is NOT code-signed (Windows SmartScreen warns; README explains). The README has a Download button at the top (shields.io badge linking to releases/latest) and screenshots.
- Icons: `tools/make_icons.py` generates app/installer icon (`assets/netpulse.ico`), `static/favicon.ico`, `favicon.svg`, `icon-180.png` from one design. Linked in `static/index.html`.
- Screenshots: `docs/screenshots/*.png` come from `tools/demo_server.py` (made-up sample data, placeholder MACs 00:11:22:33:44:xx), captured with headless Chrome. Never put real device data in screenshots.
- To release a new version: bump `__version__` in `netpulse/__init__.py` and `AppVersion` in the .iss, rebuild as above, `gh release create vX.Y.Z <installer> --notes-file ...`.

## 24. Device card redesign applied (2026-12-30)
- Design source: Claude artifact 'Devices panel'. `deviceCard()` in static/js/app.js builds each row: icon tile by device type (phone, laptop, TV, speaker, camera, printer, router) with online dot, name + pills (Not mine / To review / Blocked on router / This PC), IP + link + band (+ last seen when offline), phone-style signal bars graded green to red, MAC with Copy button (clipboard) and a tooltip for private addresses, type/vendor line, a Mine | Not mine switch, and a ... menu (Rename, Block/Unblock). Router and this PC have no switch and no Block. Offline cards are dimmed. Menu closes on an outside click. Under 470 px wide the actions wrap below.
- Lesson: never reuse a CSS class name across features (`.bars` was used by both Programs and the signal icon and squashed Programs). Signal bar class is `.sigbars`.
- README screenshots retaken from tools/demo_server.py (now includes an offline sample device). Release v0.1.0 still contains the OLD device rows; a v0.1.1 build is needed to ship this look.

## 25. Automated builds and release 0.1.1 (2026-12-30)
- GitHub Actions workflow `.github/workflows/build-release.yml` (windows-latest, Python 3.12): runs the tests, builds with PyInstaller, smoke-tests the built exe (page, favicon, state API, wrong Host must give 403), installs Inno Setup via choco, builds the installer with `/DAppVersion=<version from netpulse/__init__.py>`, uploads it as an artifact, and on a `v*` tag publishes a GitHub release (notes from `RELEASE_NOTES.md` plus the SHA-256). It fails if the tag does not match `__version__`. Run by hand (Actions > Run workflow) to build and test without releasing.
- To release: update `RELEASE_NOTES.md`, bump `__version__` in `netpulse/__init__.py` (the .iss default version is only a fallback), commit, push, then `git tag -a vX.Y.Z -m "..." && git push origin vX.Y.Z`. The workflow does the rest.
- v0.1.1 was built and published this way (CI installer 16 MB, Python 3.12). Verified after release: public download matches the checksum in the notes, silent install works, installed exe reports 0.1.1, new device cards shipped, wrong Host/Origin rejected, devices and manufacturers found, uninstall clean.

## 26. Microsoft Store preparation (2026-12-30)
- Store product reserved in Partner Center (logged in by the owner in Chrome): "NetPulse" was taken; reserved **NetPulse Home**, MSIX type, Store ID 9NRJPNXZB491. Identity (not secret; saved as GitHub repo variables MSIX_IDENTITY_NAME / MSIX_PUBLISHER / MSIX_PUBLISHER_DISPLAY): 4675TrioKnights.NetPulseHome, CN=E53C7CC9-40E3-477F-96CE-8EFE10DFDA5E, TrioKnights. The manifest DisplayName must equal the reserved name ("NetPulse Home").
- Store variant: `NETPULSE_WINDOWLESS=1 pyinstaller ... netpulse.spec` (GUI subsystem, no console). Single instance (a second launch opens the running dashboard via /api/about), `POST /api/quit` and a "Quit NetPulse" button, stdout/stderr fallback when there is no console. `packaging/msix/build_msix.ps1` + `AppxManifest.xml.template` + generated Assets (tools/make_icons.py) build an UNSIGNED .msix with makeappx; Microsoft signs it. makeappx needs the plain logo files (no scale suffix) to exist.
- CI now also builds the Store variant, smoke-tests it (GUI subsystem, /api/about, Quit stops it) and uploads `NetPulse-Store-<version>.msix` as a workflow artifact (not attached to the public release: unsigned).
- Privacy policy: docs/privacy.md, published with GitHub Pages from /docs at https://adnaanaeem.github.io/netpulse/privacy . Listing text and certification notes: packaging/store/listing.md.
- Store submission steps are done in Partner Center by hand (owner approves the final Submit). Accepting the updated App Developer Agreement is the owner's decision.

## 27. Microsoft Store submission (state on 2026-12-30)
Product "NetPulse Home", Store ID 9NRJPNXZB491, draft Submission 1 in Partner Center.
- Done: pricing (free, all markets), properties (Utilities + tools, privacy URL, support URLs), package (CI-built NetPulse-Store-0.1.1.msix, validated; `runFullTrust` warning is expected and reviewed at certification), Store listing text + 3 desktop screenshots, notes for certification.
- Age rating: questionnaire answered (all No, result 3+ / Everyone) but NOT saved: saving needs the owner to tick the IARC Terms of Use box themselves.
- Not pressed: "Submit for certification" (owner decides). Publish option left at "as soon as it passes certification".
- Packages over 10 MB cannot go through the browser tool's file upload; the page fetched the file from a temporary local server instead (stopped afterwards). Upload once only: two uploads create a duplicate-package error.
- Listing screenshots must be uploaded one file per call.

- 2026-12-30: age rating saved by the owner, Submission 1 SUBMITTED for certification (status "In certification"). Next: watch Partner Center and the owner email for the result; if `runFullTrust` is questioned, reply with the section 27 notes. After approval, the Store ID 9NRJPNXZB491 listing goes live (publish option: as soon as it passes).
