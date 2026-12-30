"use strict";
// All dynamic text goes through textContent (device names are untrusted network data).
const $ = id => document.getElementById(id);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; };
const j = (url, body) => fetch(url, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {}).then(r => r.json());
const mbps = b => { const m = b * 8 / 1e6; return m >= 1 ? m.toFixed(1) + " Mbps" : (m * 1000).toFixed(0) + " kbps"; };
const ago = s => { s = Math.max(0, Math.round(s)); return s < 60 ? s + "s" : s < 3600 ? Math.round(s / 60) + " min" : (s / 3600).toFixed(1) + " h"; };
const hhmm = t => new Date(t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
let editMode = false, editMac = null, devFilter = localStorage.getItem("np-filter") || "all";

function fill(ul, rows) { ul.replaceChildren(...rows); if (!rows.length) ul.append(el("li", "Nothing yet", "note")); }

function spark(data) {
  const c = $("spark"), g = c.getContext("2d"); g.clearRect(0, 0, c.width, c.height);
  const max = Math.max(...data, 1); g.strokeStyle = "#39ff88"; g.beginPath();
  data.forEach((v, i) => { const x = i * c.width / 59, y = c.height - 2 - v / max * (c.height - 6); i ? g.lineTo(x, y) : g.moveTo(x, y); });
  g.stroke();
}

async function tickState() {
  let s; try { s = await j("/api/state"); } catch { $("headline").textContent = "Lost contact with NetPulse"; return; }
  document.body.classList.toggle("down", s.up === false);
  $("headline").textContent = s.up === null ? "Checking…" : s.up ? "All systems normal" : "Internet is DOWN";
  $("subline").textContent = s.up === null ? "" : s.up ? `Internet stable for ${ago(s.now - s.up_since)}` : `Down for ${ago(s.now - s.up_since)}`;
  $("dl").textContent = mbps(s.traffic.down); $("ul").textContent = mbps(s.traffic.up); spark(s.history);
  $("pingnote").textContent = "last ~100 s";
  fill($("ping"), s.ping.map(p => {
    const li = el("li"); li.append(el("span", p.name));
    const v = p.pending ? "…" : p.ms == null ? "no reply" : p.ms.toFixed(0) + " ms";
    li.append(el("span", v + (p.loss ? `  (${p.loss}% lost)` : ""), "mono " + (p.ms == null && !p.pending ? "bad" : "ok"))); return li;
  }));
  fill($("outages"), s.outages.map(o => el("li", `${new Date(o.start * 1000).toLocaleString()} — ${o.end ? "lasted " + ago(o.end - o.start) : "still down"}`)));
  fill($("alerts"), s.alerts.slice(0, 8).map(a => { const li = el("li"); li.append(el("span", a.text, a.kind === "new_device" || a.kind === "outage" ? "bad" : "")); li.append(el("small", hhmm(a.ts))); return li; }));
  $("dcount").textContent = `${s.devices_online} online`;
  $("scannote").textContent = s.scan.note || (s.scan.scanning ? "Scanning…" : s.scan.last ? `Last scan ${ago(s.now - s.scan.last)} ago` : "");
}

async function tickConns() {
  try {
    const c = await j("/api/connections");
    $("pcount").textContent = `${c.active} active connections`;
    const max = Math.max(1, ...c.groups.map(g => g.count));
    fill($("groups"), c.groups.slice(0, 12).map(g => { const li = el("li"); li.append(el("span", g.name, g.name.startsWith("Needs") ? "note" : ""));
      const bar = el("span", null, "bar"), f = el("b"); f.style.width = Math.round(g.count / max * 100) + "%"; bar.append(f);
      li.append(bar, el("span", `${g.count} conn · ${g.remote}:${g.port}`, "mono")); return li; }));
    $("raw").querySelector("tbody").replaceChildren(...c.rows.map(r => { const tr = el("tr");
      [r.name, r.pid, r.remote, r.port, r.state].forEach(v => tr.append(el("td", v))); return tr; }));
    $("adminnote").classList.toggle("hidden", !c.restricted);
  } catch { /* server restarting */ }
}

async function tickDevices() {
  if (document.activeElement?.classList.contains("rn")) return; // do not clobber typing
  try {
    const d = await j("/api/devices"), now = Date.now() / 1000;
    const rank = x => x.trusted === -1 ? 0 : x.trusted === 0 ? 1 : 2; // unwanted first, then to-review, then mine
    d.sort((a, b) => rank(a) - rank(b));
    const n = v => d.filter(x => x.trusted === v).length;
    $("verdicts").textContent = `${n(1)} mine · ${n(0)} to review · ${n(-1)} not mine`;
    renderSuggestions(d);
    // Known = marked Mine; Unknown = still to review or marked Not mine
    const known = d.filter(x => x.trusted === 1), cnt = { all: d.length, known: known.length, unknown: d.length - known.length };
    document.querySelectorAll("#dfilter .cb").forEach(b => { b.classList.toggle("on", b.dataset.f === devFilter); b.textContent = `${b.dataset.f[0].toUpperCase()}${b.dataset.f.slice(1)} (${cnt[b.dataset.f]})`; });
    const shown = d.filter(x => devFilter === "all" || (devFilter === "known") === (x.trusted === 1));
    fill($("devices"), shown.map(x => deviceCard(x, now)));
  } catch { }
}

// ---- device card (approved design): icon tile, name + tags, signal bars, MAC with copy, Mine/Not mine switch, more-actions menu ----
let menuMac = null, copiedMac = null;
const ICONS = { phone: "M8 3h8a1 1 0 011 1v16a1 1 0 01-1 1H8a1 1 0 01-1-1V4a1 1 0 011-1zM11 18h2", laptop: "M5 6h14v9H5zM3 18h18", tv: "M4 6h16v10H4zM9 20h6M12 16v4",
  speaker: "M8 3h8v18H8zM12 7v.01M12 15a2 2 0 100 .01", camera: "M3 8h12v8H3zM15 11l6-3v8l-6-3", printer: "M7 8V4h10v4M5 8h14v8h-3v4H8v-4H5zM8 13h8",
  router: "M4 15h16v4H4zM8 15V9M16 15V9M7 6a7 7 0 0110 0", unknown: "M9 9a3 3 0 116 0c0 2-3 2.5-3 4.5M12 17.5v.01" };
const iconFor = x => /router/i.test(x.kind || "") || x.role === "router" ? "router" : /phone|tablet/i.test(x.kind || "") ? "phone" : /computer|laptop|pc/i.test(x.kind || "") ? "laptop"
  : /tv|stream/i.test(x.kind || "") ? "tv" : /speaker/i.test(x.kind || "") ? "speaker" : /camera/i.test(x.kind || "") ? "camera" : /printer/i.test(x.kind || "") ? "printer" : "unknown";
function icon(path) {
  const NSV = "http://www.w3.org/2000/svg", sv = document.createElementNS(NSV, "svg"), p = document.createElementNS(NSV, "path");
  sv.setAttribute("viewBox", "0 0 24 24"); sv.setAttribute("width", 22); sv.setAttribute("height", 22); sv.setAttribute("fill", "none"); sv.setAttribute("stroke", "currentColor");
  sv.setAttribute("stroke-width", 1.7); sv.setAttribute("stroke-linecap", "round"); sv.setAttribute("stroke-linejoin", "round"); sv.setAttribute("aria-hidden", "true");
  p.setAttribute("d", path); sv.append(p); return sv;
}
document.addEventListener("click", e => { if (menuMac && !e.target.closest(".dmenu,.kebab")) { menuMac = null; tickDevices(); } });

function deviceCard(x, now) {
  const online = now - x.last_seen < 150, bad = x.trusted === -1, mine = x.trusted === 1, isB = blockedSet.has(x.mac), special = !!x.role;
  const li = el("li", null, "dcard " + (bad ? "v-bad" : x.trusted === 0 ? "v-unk" : "") + (online ? "" : " off"));
  const tile = el("div", null, "dtile"); tile.append(icon(ICONS[iconFor(x)]), el("span", null, "ddot"));

  const info = el("div", null, "dinfo"), l1 = el("div", null, "dl1"), name = x.custom_name || x.router_name || x.name || "Unknown device";
  if (editMode || editMac === x.mac) {
    const i = el("input", null, "rn"), save = el("button", "Save", "cb t on"); i.value = x.custom_name || ""; i.placeholder = x.router_name || x.name || "Unknown"; i.maxLength = 40; i.setAttribute("aria-label", "Device name"); save.type = "button";
    const done = () => { editMac = null; setTimeout(tickDevices, 0); };
    const commit = async () => { await j(`/api/devices/${x.mac}/rename`, { name: i.value }); done(); };
    i.onkeydown = e => { if (e.key === "Escape") done(); else if (e.key === "Enter") commit(); };
    save.onclick = commit; l1.append(i, save); if (editMac === x.mac) setTimeout(() => i.focus(), 0);
  } else l1.append(el("span", name, "dname nm"));
  if (bad) l1.append(el("span", "Not mine", "pill bad")); else if (x.trusted === 0 && !special) l1.append(el("span", "To review", "pill warn"));
  if (isB) l1.append(el("span", "Blocked on router", "pill bad"));
  if (x.role === "this_pc") l1.append(el("span", "This PC", "pill me"));
  info.append(l1);
  info.append(el("div", `${x.ip}${x.link ? " · " + x.link : ""}${x.band ? " " + x.band : ""}${online ? "" : " · last seen " + ago(now - x.last_seen) + " ago"}`, "dl2"));

  if (x.rssi != null && online) {  // phone-style bars; colour fades green -> yellow -> red with strength
    const rssi = Number(x.rssi), q = rssi >= -55 ? ["Excellent", 4] : rssi >= -67 ? ["Good", 3] : rssi >= -75 ? ["Fair", 2] : ["Weak", 1];
    const col = `hsl(${Math.round(Math.max(0, Math.min(1, (rssi + 85) / 45)) * 125)} 90% 55%)`;   // -85 dBm = red ... -40 dBm = green
    const line = el("div", null, "sigline"), bars = el("span", null, "sigbars"); bars.style.setProperty("--c", col); bars.setAttribute("role", "img"); bars.setAttribute("aria-label", `Signal ${q[0]}, ${rssi} dBm`);
    for (let n = 1; n <= 4; n++) bars.append(el("i", null, n <= q[1] ? "on" : ""));
    const t = el("span", `${q[0]} · ${rssi} dBm`); t.style.cssText = `color:${col};font-weight:600`;
    line.append(bars, t); if (x.tx != null) line.append(el("span", `${x.tx}↓ ${x.rx || 0}↑ Mbps`, "dl2"));
    line.title = "Signal strength as the router sees this device. Closer to 0 dBm is stronger. Link speed: ↓ is what the router sends to the device (its download), ↑ what it sends back.";
    info.append(line);
  }
  const mac = el("div", null, "dmac"), mt = x.mac.toUpperCase().replaceAll("-", ":"), cp = el("button", copiedMac === x.mac ? "Copied" : "Copy", "copy" + (copiedMac === x.mac ? " done" : ""));
  const priv = /^.[26ae]/i.test(x.mac), mtxt = el("span", `MAC ${mt}${priv ? " · private" : ""}`, "nm mono");
  if (priv) mtxt.title = "Private Wi-Fi address: this phone or laptop made up this address for your network, so its maker can't be told from it.";
  mac.append(mtxt); cp.type = "button"; cp.setAttribute("aria-label", "Copy MAC address");
  cp.onclick = async () => { try { await navigator.clipboard.writeText(mt); } catch { /* not allowed: ignore */ } copiedMac = x.mac; tickDevices(); setTimeout(() => { copiedMac = null; tickDevices(); }, 1400); };
  mac.append(cp); info.append(mac);
  const kind = [x.kind && x.kind !== "Unknown" ? x.kind : null, x.vendor, x.model].filter(Boolean).join(" · ");
  info.append(el("div", kind || "Type unknown (device doesn't announce itself)", "dl2 dkind nm"));

  const act = el("div", null, "dact"), post = v => async () => { await j(`/api/devices/${x.mac}/verdict`, { verdict: v }); tickDevices(); };
  if (!special) {
    const seg = el("div", null, "seg2"), m = el("button", "Mine", "m" + (mine ? " on" : "")), n = el("button", "Not mine", "n" + (bad ? " on" : ""));
    seg.setAttribute("role", "group"); seg.setAttribute("aria-label", "Is this your device?"); m.type = n.type = "button";
    m.onclick = post(mine ? "unreviewed" : "mine"); n.onclick = post(bad ? "unreviewed" : "not_mine"); seg.append(m, n); act.append(seg);
  }
  const kb = el("button", "⋯", "kebab"); kb.type = "button"; kb.setAttribute("aria-label", "More actions"); kb.setAttribute("aria-haspopup", "menu");
  kb.onclick = () => { menuMac = menuMac === x.mac ? null : x.mac; tickDevices(); }; act.append(kb);
  li.append(tile, info, act);
  if (menuMac === x.mac) {
    const menu = el("div", null, "dmenu"), rn = el("button", "Rename", null); menu.setAttribute("role", "menu"); rn.type = "button"; rn.setAttribute("role", "menuitem");
    rn.onclick = () => { menuMac = null; editMac = x.mac; tickDevices(); }; menu.append(rn);
    if (!special) { const b = el("button", isB ? "Unblock this device…" : "Block this device…", isB ? "ok" : "bad"); b.type = "button"; b.setAttribute("role", "menuitem"); b.onclick = () => { menuMac = null; tickDevices(); openBlock(x); }; menu.append(b); }
    li.append(menu);
  }
  return li;
}

function renderSuggestions(d) {
  const box = $("suggest"), sug = d.filter(x => x.suggest && x.suggest.length);
  box.classList.toggle("hidden", !sug.length);
  box.replaceChildren(...(sug.length ? [el("h3", `Suggested to block (${sug.length})`),
    el("p", "These are suggestions, not proof: a new phone can look like this too. Check each one before you block it.", "note")] : []),
    ...sug.map(x => {
      const card = el("div", null, "sg"), top = el("div");
      top.append(el("b", x.custom_name || x.router_name || x.name || "Unknown device", "nm"), el("small", `  ${x.ip} · MAC ${x.mac.toUpperCase().replaceAll("-", ":")}`, "nm"));
      const ul = el("ul"); x.suggest.forEach(r => ul.append(el("li", r)));
      const acts = el("div", null, "acts"), mine = el("button", "It's mine", "cb t"), blk = el("button", "Block…", "cb x");
      mine.type = blk.type = "button";
      mine.onclick = async () => { await j(`/api/devices/${x.mac}/verdict`, { verdict: "mine" }); tickDevices(); };
      blk.onclick = () => openBlock(x); acts.append(mine, blk); card.append(top, ul, acts); return card; }));
}

function showBlock(x) {
  openTool("How to block this device", false);
  $("tout").textContent = `Device: ${x.custom_name || x.router_name || x.name || "Unknown"}\nIP: ${x.ip}\nMAC address: ${x.mac}\n\n` +
(x.trusted === 1 ? "You marked this device as yours. Blocking it cuts off its internet access.\n\n" : "") +
`NetPulse can't block a device by itself: only your router can. Open the router's admin page (http://${routerGw || "192.168.1.1"}/), find its MAC filter / access control page, and add the MAC address above to the block list.\n\n` +
`Be careful: never turn on an "allow only listed devices" mode without adding your own devices first, or you will lock yourself out.\n\n` +
`Stronger fix: change the Wi-Fi password. A blocked device can copy another device's MAC address, but it can't connect without the password. Phones that use private addresses also change their MAC, which can defeat MAC blocking.`;
}

function tickClock() { const n = new Date(); $("clock").textContent = n.toLocaleTimeString([], { hour12: false }); $("date").textContent = n.toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" }); }

const toggle = (id, fn) => $(id).onclick = e => fn(e.currentTarget);
let routerGw = null, routerOn = false, blockedSet = new Set();
async function tickRouter() {
  const r = await j("/api/router/status"); routerGw = r.gateway; routerOn = r.connected; tickBlocked();
  $("rstate").textContent = r.connected ? `Router connected · ${r.devices} devices read` : r.saved ? "Router: reconnecting with saved login…" : "Router not connected";
  $("rstate").className = r.connected ? "ok" : "note";
  $("b-router").textContent = r.connected ? "Router ✓" : "Connect router";
  $("rlog").textContent = r.message + (r.log.length ? "\n\nPages checked:\n" + r.log.join("\n") : "") + (r.tags.length ? "\n\nMAC-filter pages seen: " + r.tags.join(", ") : "");
}
$("b-router").onclick = () => { $("rpass").value = ""; $("rdlg").showModal(); tickRouter(); };
$("rclose").onclick = () => $("rdlg").close();
$("rdisc").onclick = async () => { await j("/api/router/disconnect", {}); tickRouter(); };
$("rform").onsubmit = async e => {
  e.preventDefault(); $("rlog").textContent = "Connecting…";
  const r = await fetch("/api/router/connect", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username: $("ruser").value || "admin", password: $("rpass").value, remember: $("rrem").checked }) });
  $("rpass").value = ""; // never keep it in the page
  if (!r.ok) { $("rlog").textContent = (await r.json()).detail; return; }
  await tickRouter(); setTimeout(tickRouter, 12000);
};
setInterval(tickRouter, 30000); tickRouter();

toggle("b-simple", b => { document.body.classList.toggle("simple"); b.classList.toggle("on"); });
toggle("b-names", b => { document.body.classList.toggle("names-hidden"); b.classList.toggle("on", document.body.classList.contains("names-hidden")); });
toggle("b-full", () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen());
toggle("b-edit", b => { editMode = !editMode; b.classList.toggle("on", editMode); tickDevices(); });
toggle("b-scan", async () => { await j("/api/scan", {}); $("scannote").textContent = "Scanning…"; });
$("rawbtn").onclick = () => { $("raw").classList.toggle("hidden"); $("rawbtn").textContent = $("raw").classList.contains("hidden") ? "Show details" : "Hide details"; };

setInterval(tickClock, 1000); setInterval(tickState, 2000); setInterval(tickConns, 5000); setInterval(tickDevices, 5000);
tickClock(); tickState(); tickConns(); tickDevices();

// ---- Phase 2 ------------------------------------------------------------
document.querySelectorAll(".ex").forEach(b => b.onclick = async () => {
  const box = b.closest("[data-p]").querySelector(".exbox");
  if (!box.classList.toggle("hidden")) box.textContent = (await j("/api/explain/" + b.dataset.ex)).text;
});
$("b-learn").onclick = async e => { // Learn = open every explanation at once
  const on = e.currentTarget.classList.toggle("on");
  for (const b of document.querySelectorAll(".ex")) {
    const box = b.closest("[data-p]").querySelector(".exbox");
    box.classList.toggle("hidden", !on); if (on) box.textContent = (await j("/api/explain/" + b.dataset.ex)).text;
  }
};

const NS = "http://www.w3.org/2000/svg";
const svg = (t, a) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); return e; };
$("map").append(svg("path", { d: WORLD_PATH, class: "land" }));
const colour = ms => ms == null ? "#888" : ms < 100 ? "#39ff88" : ms < 250 ? "#ffd84d" : "#ff7a4d";
// ---- animated ping map: pulses travel from your nearest city to each city; trip time ~ measured latency ----
const MAP_SLOW = 5;                                   // shown 5x slower than real time, so 300 ms is a 1.5 s trip
const PLACE = { London: "t", Oregon: "l", Virginia: "b", Tokyo: "l", Mumbai: "r", UAE: "l", Singapore: "r", "São Paulo": "r", "Cape Town": "b", Sydney: "b" };
let mapSig = "", msEls = {};
function buildMap(pts, origin, still) {
  const layer = $("pings"), labels = $("mlabels"); layer.replaceChildren(); labels.replaceChildren(); msEls = {};
  pts.forEach((p, i) => {
    const col = colour(p.ms), live = p.ms != null && p !== origin;
    if (live) {
      const d = `M${origin.x},${origin.y} Q${(origin.x + p.x) / 2},${(origin.y + p.y) / 2 - Math.hypot(p.x - origin.x, p.y - origin.y) * 0.28} ${p.x},${p.y}`;
      layer.append(svg("path", { d, fill: "none", stroke: col, "stroke-width": 0.5, "stroke-opacity": still ? 0.55 : 0.4, "stroke-dasharray": "1.5 1.5" }));
      if (!still) {
        const move = Math.max(0.5, p.ms * MAP_SLOW / 1000), total = 2 * move + 1, delay = (i * 0.25).toFixed(2) + "s", f = n => (n / total).toFixed(3);
        const ball = svg("circle", { r: 1.4, fill: "#fff", opacity: 0.95 });
        ball.append(svg("animateMotion", { path: d, dur: total + "s", begin: delay, repeatCount: "indefinite", calcMode: "linear", keyPoints: "0;1;0;0", keyTimes: `0;${f(move)};${f(2 * move)};1` }));
        const ring = svg("circle", { cx: p.x, cy: p.y, r: 1.8, fill: "none", stroke: col, "stroke-width": 0.5, opacity: 0 });
        const begin = (i * 0.25 + move).toFixed(2) + "s";
        ring.append(svg("animate", { attributeName: "r", values: "1.8;8;8", keyTimes: "0;0.3;1", dur: total + "s", begin, repeatCount: "indefinite" }),
                    svg("animate", { attributeName: "opacity", values: "0.9;0;0", keyTimes: "0;0.3;1", dur: total + "s", begin, repeatCount: "indefinite" }));
        layer.append(ring, ball);
      }
    }
    layer.append(svg("circle", { cx: p.x, cy: p.y, r: p === origin ? 2.4 : 1.9, fill: col, stroke: "#000", "stroke-width": 0.4 }));
    if (p === origin && !still) layer.append(svg("circle", { cx: p.x, cy: p.y, r: 2.4, fill: "none", stroke: col, "stroke-width": 0.6, opacity: 0 }));
    const lab = el("div", null, "mlabel " + (PLACE[p.city] || "r") + (p === origin ? " origin" : ""));
    lab.style.left = (p.x / 360 * 100).toFixed(2) + "%"; lab.style.top = ((p.y - 8) / 140 * 100).toFixed(2) + "%";
    const ms = el("i", ""); ms.style.color = col; msEls[p.city] = ms;
    lab.append(el("b", p.city), ms); if (p === origin) lab.append(el("em", "nearest to you"));
    labels.append(lab);
  });
}
async function tickMap() {
  const rows = await j("/api/latency"), still = reduced();
  const pts = rows.map(r => ({ ...r, x: r.lon + 180, y: 90 - r.lat })), ok = pts.filter(p => p.ms != null);
  const origin = ok.length ? ok.reduce((a, b) => (a.ms <= b.ms ? a : b)) : null;
  const sig = pts.map(p => p.city + ":" + (p.ms == null ? "x" : Math.round(p.ms / 40))).join("|") + "|" + still; // rebuild only when a trip time visibly changes
  if (origin && sig !== mapSig) { mapSig = sig; buildMap(pts, origin, still); }
  pts.forEach(p => { if (msEls[p.city]) { msEls[p.city].textContent = p.ms == null ? " –" : " " + Math.round(p.ms) + " ms"; msEls[p.city].style.color = colour(p.ms); } });
  $("chips").replaceChildren(...pts.map(p => { const chip = el("div", null, "chip"), dot = el("i"); dot.style.background = colour(p.ms);
    const v = el("span", p.ms == null ? "–" : Math.round(p.ms) + " ms", "mono"); v.style.color = colour(p.ms); chip.append(dot, el("span", p.city), v); return chip; }));
}

async function tickProt() {
  const p = await j("/api/protection"); if (!p.at) return;
  const row = (label, val, good) => { const li = el("li"); li.append(el("span", label)); li.append(el("span", val, good == null ? "note" : good ? "ok" : "bad")); return li; };
  const rows = p.antivirus === null ? [row("Antivirus", "Can't read right now", null)] : p.antivirus.length ? p.antivirus.map(a => row("Antivirus", a.on ? (a.up_to_date ? "On, up to date" : "On, out of date") : "OFF", a.on && a.up_to_date))
    : [row("Antivirus", "None found", false)];
  const off = p.firewall && Object.entries(p.firewall).filter(([, v]) => !v).map(([k]) => k);
  rows.push(row("Firewall", !p.firewall ? "Can't read" : off.length ? "Off: " + off.join(", ") : "On", !p.firewall ? null : !off.length));
  rows.push(row("Windows update", p.update_days == null ? "Can't read" : p.update_days + " days ago", p.update_days == null ? null : p.update_days < 45));
  rows.push(row("Remote Desktop", p.rdp_on == null ? "Can't read" : p.rdp_on ? "On" : "Off", p.rdp_on == null ? null : !p.rdp_on));
  fill($("prot"), rows);
}

// ---- speed test: gauge popup while it runs, result in the compact panel ----
const planVal = () => { const v = parseInt(localStorage.getItem("np-plan"), 10); return v > 0 ? v : 0; };
$("plan").value = planVal() || "";
$("plan").oninput = () => { const v = parseInt($("plan").value, 10); v > 0 ? localStorage.setItem("np-plan", v) : localStorage.removeItem("np-plan"); if (lastSpeed) showSpeed(lastSpeed); };
let lastSpeed = null, wifi = {}, running = false, gaugeMax = 100;
const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const polar = (r, f) => [130 + r * Math.cos(Math.PI * (1 - f)), 120 - r * Math.sin(Math.PI * (1 - f))];

function buildTicks() {
  const g = $("g-ticks"); g.replaceChildren();
  for (let i = 0; i <= 5; i++) {
    const [x, y] = polar(118, i / 5), t = svg("text", { x: x.toFixed(1), y: (y + 3).toFixed(1), "text-anchor": "middle", "font-size": 9, fill: "#9cc2ad" });
    t.textContent = Math.round(gaugeMax * i / 5); g.append(t);
  }
}
function setGauge(phase, mbps) {
  const f = Math.max(0, Math.min(1, mbps / gaugeMax)), down = phase !== "up", col = down ? "var(--glow)" : "var(--up)";
  $("g-arc").style.strokeDashoffset = (314.16 * (1 - f)).toFixed(1); $("g-arc").setAttribute("stroke", col);
  $("g-needle").style.transform = `rotate(${(180 * f).toFixed(1)}deg)`;
  $("g-num").textContent = mbps.toFixed(1); $("g-num").setAttribute("fill", col);
  $("g-lab").textContent = `Mbps · ${down ? "Download" : "Upload"}`;
  $("st-d").className = "step " + (down ? "on" : "done"); $("st-d").textContent = down ? "1 Download · testing" : "1 Download ✓";
  $("st-u").className = "step " + (down ? "wait" : "on"); $("st-u").textContent = down ? "2 Upload" : "2 Upload · testing";
}
function showSpeed(r) {
  lastSpeed = r; const plan = planVal(), pc = v => Math.min(100, Math.round(v / plan * 100));
  $("sdl").textContent = r.down.toFixed(0) + " Mbps"; $("sul").textContent = r.up.toFixed(0) + " Mbps";
  $("sdlsub").textContent = plan ? `${pc(r.down)}% of your ${plan} Mbps plan` : "Add your plan speed below";
  $("sulsub").textContent = plan ? `${pc(r.up)}% of your plan` : "\u00a0";
  $("sat").textContent = "Tested at " + hhmm(r.at);
  const v = $("sverdict"), ratio = r.down / plan; let tone = "", text;
  if (!plan) text = "Type your plan speed below to see how close you are to what you pay for.";
  else if (ratio >= 0.8) { tone = "good"; text = "Your download is close to what you pay for. Nothing to fix."; }
  else if (wifi.rx && wifi.rx < plan * 1.2) { tone = "warn"; text = `Download is well below your plan, and your Wi-Fi link to the router is only ${Math.round(wifi.rx)} Mbps. Wi-Fi is the likely limit. Plug in a cable and test again to find out.`; }
  else { tone = "bad"; text = "Download is well below your plan and your connection to the router looks fast enough, so the slowdown is probably your internet provider or a busy network. Test again later."; }
  v.className = "verdict " + tone; $("sv-text").textContent = text;
  $("swifi").classList.toggle("hidden", !wifi.rx);
  if (wifi.rx) { $("swifi-val").textContent = Math.round(wifi.rx) + " Mbps"; $("swifi-sub").textContent = [wifi.band, wifi.signal != null ? "signal " + wifi.signal + "%" : null, "read from this PC"].filter(Boolean).join(" · "); }
}
const setSpeedButtons = run => ["b-speed", "sbtn"].forEach(id => { $(id).disabled = run; $(id).textContent = run ? "Testing…" : (lastSpeed ? "Test again" : "Test speed"); });

function watchSpeed() { // attaches to a running test (also after a page reload) and shows the gauge until it ends
  if (running) return; running = true; setSpeedButtons(true);
  gaugeMax = Math.max(100, Math.ceil(Math.max(planVal() * 1.25, (lastSpeed ? lastSpeed.down : 0) * 1.25) / 50) * 50); buildTicks(); setGauge("down", 0);
  if (reduced()) $("sat").textContent = "Testing… about 15 seconds"; else $("sdlg").showModal();
  const t = setInterval(async () => {
    const r = await j("/api/tools/speedtest"), job = r.job;
    if (job && job.state === "running") { if (!reduced()) setGauge(r.live.phase, r.live.mbps); return; }
    clearInterval(t); running = false; if ($("sdlg").open) $("sdlg").close();
    if (job && job.state === "error") $("sat").textContent = job.result === "Cancelled" ? "Test cancelled." : "Speed test failed: " + job.result;
    else if (r.last) { wifi = await j("/api/wifi"); showSpeed(r.last); }
    setSpeedButtons(false);
  }, 200);
}
async function startSpeed() { if (running) return; await j("/api/tools/speedtest", {}); watchSpeed(); }
async function tickSpeed() {
  if (running) return;
  const r = await j("/api/tools/speedtest");
  if (r.job && r.job.state === "running") watchSpeed();
  else if (r.last && (!lastSpeed || r.last.at !== lastSpeed.at)) { wifi = await j("/api/wifi"); showSpeed(r.last); setSpeedButtons(false); }
}
$("b-speed").onclick = $("sbtn").onclick = startSpeed;
$("scancel").onclick = () => j("/api/tools/speedtest/cancel", {});
$("sdlg").addEventListener("cancel", e => { e.preventDefault(); $("scancel").click(); }); // Esc cancels the test

const dlg = $("tool");
$("tclose").onclick = () => dlg.close();
function openTool(title, form) { $("ttitle").textContent = title; $("tform").classList.toggle("hidden", !form); $("tout").textContent = ""; dlg.showModal(); }
$("b-netstat").onclick = async () => { openTool("Netstat: connections on this PC", false); $("tout").textContent = (await j("/api/tools/netstat")).text; };
$("b-trace").onclick = () => { openTool("Traceroute: path to a website", true); $("thost").focus(); };
$("tform").onsubmit = async e => {
  e.preventDefault(); const host = $("thost").value.trim(); $("tout").textContent = "Tracing… this can take up to a minute.";
  const r = await fetch("/api/tools/traceroute", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ host }) });
  if (!r.ok) { $("tout").textContent = (await r.json()).detail; return; }
  const t = setInterval(async () => { const s = (await j("/api/tools/traceroute")).job;
    if (s && s.state !== "running") { clearInterval(t); $("tout").textContent = s.state === "done" ? s.result.text : "Failed: " + s.result; } }, 1500);
};

setInterval(tickMap, 10000); setInterval(tickProt, 10000); setInterval(tickSpeed, 10000);
tickMap(); tickProt(); tickSpeed();

// ---- Colours: cycle themes, remembered on this PC ----
const THEMES = ["emerald", "ocean", "amber", "violet"];
const setTheme = t => { document.body.dataset.theme = t; localStorage.setItem("np-theme", t); $("b-colours").textContent = "Colours: " + t; };
setTheme(THEMES.includes(localStorage.getItem("np-theme")) ? localStorage.getItem("np-theme") : "emerald");
$("b-colours").onclick = () => setTheme(THEMES[(THEMES.indexOf(document.body.dataset.theme) + 1) % THEMES.length]);

document.querySelectorAll("#dfilter .cb").forEach(b => b.onclick = () => { devFilter = b.dataset.f; localStorage.setItem("np-filter", devFilter); tickDevices(); });

// ---- block / unblock on the router (Wi-Fi MAC filter): always shows the plan first, changes nothing until you confirm ----
async function tickBlocked() {
  if (!routerOn) { blockedSet = new Set(); return; }
  try { blockedSet = new Set((await j("/api/router/blocked")).blocked); } catch { /* router busy */ }
}
const bdlg = $("bdlg"), say = (t, cls) => { const p = el("p", t, cls); $("bbody").append(p); return p; };
const bullets = items => { const ul = el("ul"); items.forEach(t => ul.append(el("li", t))); $("bbody").append(ul); };
$("bclose").onclick = () => bdlg.close();
async function openBlock(x) {
  if (!routerOn) return showBlock(x);                       // router not connected: manual steps only
  const un = blockedSet.has(x.mac), name = x.custom_name || x.router_name || x.name || "Unknown device";
  const call = async confirm => { const r = await fetch(`/api/router/${un ? "unblock" : "block"}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ mac: x.mac, confirm }) }); return { ok: r.ok, d: await r.json() }; };
  const done = (msg, tone) => { $("bbody").replaceChildren(); say(msg, tone); $("bconfirm").classList.add("hidden"); };
  $("btitle").textContent = (un ? "Unblock " : "Block ") + name + "?"; $("bbody").replaceChildren(); say("Checking your router…", "note");
  $("bconfirm").classList.add("hidden"); $("bmanual").classList.add("hidden"); $("bmanual").onclick = () => { bdlg.close(); showBlock(x); }; bdlg.showModal();
  let r; try { r = await call(false); } catch { return done("Could not reach NetPulse.", "bad"); }
  if (!r.ok) { done(r.d.detail || "Not possible right now.", "bad"); $("bmanual").classList.remove("hidden"); return; }
  const d = r.d; $("bbody").replaceChildren();
  say(`${name}  ·  MAC ${x.mac.toUpperCase().replaceAll("-", ":")}`, "nm");
  if (un) { if (!d.rules) return done("This device is not on the router's block list.", "note"); say(`NetPulse will remove this device from the block list of ${d.rules} Wi-Fi network${d.rules > 1 ? "s" : ""}. It can then join again.`); }
  else {
    const p = d.plan, nm = ids => ids.map(i => p.names[i] || i).join(", ");
    if (d.already) return done("This device is already blocked on all your Wi-Fi networks.", "ok");
    say("NetPulse will change your router's Wi-Fi MAC filter like this:");
    bullets([p.add_rule.length ? `Add this device to the block list of: ${nm(p.add_rule)}` : null, p.set_ban.length ? `Switch the filter to Black List (block only listed devices) on: ${nm(p.set_ban)}` : null,
             p.skipped_allow.length ? `Not touched, because they use a white list (could lock people out): ${p.skipped_allow.join(", ")}` : null].filter(Boolean));
    say("Your Wi-Fi may restart for a few seconds, which briefly disconnects every device, including this PC. This blocks one address only: a phone with a private Wi-Fi address can get round it by changing address. Changing the Wi-Fi password is stronger.", "note");
  }
  $("bconfirm").textContent = un ? "Unblock this device" : "Block this device"; $("bconfirm").classList.remove("hidden"); $("bconfirm").disabled = false;
  $("bconfirm").onclick = async () => {
    $("bconfirm").disabled = true; $("bbody").replaceChildren(); say("Applying… your Wi-Fi may restart for a few seconds.", "note");
    let f; try { f = await call(true); } catch { f = { ok: false, d: { detail: "Lost contact while applying. Check the router." } }; }
    const e = !f.ok ? f.d.detail : f.d.error;
    if (e) { done("Not applied: " + e, "bad"); $("bmanual").classList.remove("hidden"); }
    else done(f.d.done ? (un ? "Unblocked. The device can join your Wi-Fi again." : "Blocked and checked on the router. The device can no longer join your Wi-Fi.") : "The router accepted the change but it could not be confirmed. Check the router's MAC filter page.", f.d.done ? "ok" : "bad");
    await tickBlocked(); tickDevices();
  };
}

// ---- Quit: stops NetPulse (useful when it runs without a console window) ----
$("b-quit").onclick = async () => {
  if (!confirm("Stop NetPulse? The dashboard will close and checks will stop until you start it again.")) return;
  try { await fetch("/api/quit", { method: "POST" }); } catch { /* it is already going down */ }
  document.body.replaceChildren(Object.assign(document.createElement("p"), { textContent: "NetPulse has stopped. You can close this tab. Start it again from the Start Menu.", style: "padding:40px;font:18px sans-serif;color:#d8f5e3" }));
};
