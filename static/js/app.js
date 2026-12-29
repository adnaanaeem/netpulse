"use strict";
// All dynamic text goes through textContent (device names are untrusted network data).
const $ = id => document.getElementById(id);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; };
const j = (url, body) => fetch(url, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {}).then(r => r.json());
const mbps = b => { const m = b * 8 / 1e6; return m >= 1 ? m.toFixed(1) + " Mbps" : (m * 1000).toFixed(0) + " kbps"; };
const ago = s => { s = Math.max(0, Math.round(s)); return s < 60 ? s + "s" : s < 3600 ? Math.round(s / 60) + " min" : (s / 3600).toFixed(1) + " h"; };
const hhmm = t => new Date(t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
let editMode = false;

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
  fill($("alerts"), s.alerts.map(a => { const li = el("li"); li.append(el("span", a.text, a.kind === "new_device" || a.kind === "outage" ? "bad" : "")); li.append(el("small", hhmm(a.ts))); return li; }));
  $("dcount").textContent = `${s.devices_online} online`;
  $("scannote").textContent = s.scan.note || (s.scan.scanning ? "Scanning…" : s.scan.last ? `Last scan ${ago(s.now - s.scan.last)} ago` : "");
}

async function tickConns() {
  try {
    const c = await j("/api/connections");
    $("pcount").textContent = `${c.rows.length} connections`;
    fill($("groups"), c.groups.slice(0, 12).map(g => { const li = el("li"); li.append(el("span", g.name, g.name.startsWith("Needs") ? "note" : ""));
      li.append(el("span", `${g.count} conn · ${g.remote}:${g.port}`, "mono")); return li; }));
    $("raw").querySelector("tbody").replaceChildren(...c.rows.map(r => { const tr = el("tr");
      [r.name, r.pid, r.remote, r.port, r.state].forEach(v => tr.append(el("td", v))); return tr; }));
    $("adminnote").classList.toggle("hidden", !c.restricted);
  } catch { /* server restarting */ }
}

async function tickDevices() {
  if (editMode && document.activeElement?.classList.contains("rn")) return; // do not clobber typing
  try {
    const d = await j("/api/devices");
    fill($("devices"), d.map(x => {
      const li = el("li"), left = el("span");
      left.style.display = "block";
      if (editMode) {
        const i = el("input", null, "rn"); i.value = x.custom_name || ""; i.placeholder = x.name || "Unknown";
        i.onchange = async () => { await j(`/api/devices/${x.mac}/rename`, { name: i.value }); tickDevices(); }; left.append(i);
      } else left.append(el("span", x.custom_name || x.name || "Unknown device", "nm"));
      left.append(el("small", `  ${x.ip}`));
      const detail = [x.kind && x.kind !== "Unknown" ? x.kind : null, x.vendor, x.model].filter(Boolean).join(" · ");
      left.append(el("span", detail || "Type unknown (device doesn't announce itself)", "kind nm"));
      const t = el("span", x.trusted ? "trusted" : "trust?", "tag" + (x.trusted ? " t" : ""));
      t.onclick = async () => { await j(`/api/devices/${x.mac}/trust`, { trusted: !x.trusted }); tickDevices(); };
      li.append(left, t); return li;
    }));
  } catch { }
}

function tickClock() { const n = new Date(); $("clock").textContent = n.toLocaleTimeString([], { hour12: false }); $("date").textContent = n.toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" }); }

const toggle = (id, fn) => $(id).onclick = e => fn(e.currentTarget);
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
async function tickMap() {
  const rows = await j("/api/latency"), m = $("map");
  m.querySelectorAll(".pt").forEach(n => n.remove());
  for (const r of rows) {
    const x = r.lon + 180, y = 90 - r.lat, g = svg("g", { class: "pt" });
    g.append(svg("circle", { cx: x, cy: y, r: 1.6, fill: colour(r.ms) }));
    const t = svg("text", { x: x + 2.5, y: y + 1 }); t.textContent = `${r.city} ${r.ms == null ? "–" : Math.round(r.ms) + " ms"}`; g.append(t); m.append(g);
  }
}

async function tickProt() {
  const p = await j("/api/protection"); if (!p.at) return;
  const row = (label, val, good) => { const li = el("li"); li.append(el("span", label)); li.append(el("span", val, good == null ? "note" : good ? "ok" : "bad")); return li; };
  const rows = p.antivirus.length ? p.antivirus.map(a => row("Antivirus", a.on ? (a.up_to_date ? "On, up to date" : "On, out of date") : "OFF", a.on && a.up_to_date))
    : [row("Antivirus", "None found", false)];
  const off = p.firewall && Object.entries(p.firewall).filter(([, v]) => !v).map(([k]) => k);
  rows.push(row("Firewall", !p.firewall ? "Can't read" : off.length ? "Off: " + off.join(", ") : "On", !p.firewall ? null : !off.length));
  rows.push(row("Windows update", p.update_days == null ? "Can't read" : p.update_days + " days ago", p.update_days == null ? null : p.update_days < 45));
  rows.push(row("Remote Desktop", p.rdp_on == null ? "Can't read" : p.rdp_on ? "On" : "Off", p.rdp_on == null ? null : !p.rdp_on));
  fill($("prot"), rows);
}

async function tickSpeed() {
  const r = await j("/api/tools/speedtest"), run = r.job && r.job.state === "running";
  $("b-speed").disabled = run; $("b-speed").textContent = run ? "Testing…" : "Test speed";
  if (r.job && r.job.state === "error") $("sat").textContent = "Speed test failed: " + r.job.result;
  else if (r.last) { $("sdl").textContent = r.last.down.toFixed(0) + " Mbps"; $("sul").textContent = r.last.up.toFixed(0) + " Mbps"; $("sat").textContent = "Tested at " + hhmm(r.last.at); }
  if (run) $("sat").textContent = "Testing… about 15 seconds";
}
$("b-speed").onclick = async () => { await j("/api/tools/speedtest", {}); tickSpeed(); const t = setInterval(async () => { await tickSpeed(); if (!$("b-speed").disabled) clearInterval(t); }, 1500); };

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
