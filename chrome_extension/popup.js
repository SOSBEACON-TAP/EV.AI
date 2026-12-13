const BASE = "http://127.0.0.1:47615";
const $ = (id) => document.getElementById(id);

async function token() { return (await chrome.storage.local.get("token")).token || ""; }

async function refresh() {
  const t = await token();
  $("pairBox").hidden = !!t;
  $("askBox").hidden = !t;
  let up = false;
  try { up = (await fetch(BASE + "/ping", { signal: AbortSignal.timeout(2000) })).ok; } catch (e) {}
  $("status").className = "chip " + (up ? "ok" : "bad");
  $("status").textContent = up ? (t ? "Connected to EV AI" : "EV AI is running, not paired") : "EV AI is not running";
}

$("pair").onclick = async () => {
  try {
    const r = await fetch(BASE + "/pair", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code: $("code").value.trim() }) });
    const d = await r.json();
    if (d.token) { await chrome.storage.local.set({ token: d.token }); $("code").value = ""; }
    else { $("status").className = "chip bad"; $("status").textContent = "Wrong code (5 wrong tries lock it)"; }
  } catch (e) { { $("status").className = "chip bad"; $("status").textContent = "Cannot reach EV AI"; } }
  refresh();
};

$("unpair").onclick = async () => { await chrome.storage.local.remove("token"); refresh(); };

$("ask").onclick = async () => {
  $("answer").textContent = "EV is reading the page…";
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!/^https?:/.test(tab.url || "")) { $("answer").textContent = "Open a normal web page first."; return; }
    const [res] = await chrome.scripting.executeScript({ target: { tabId: tab.id },
      func: () => ({ title: document.title, url: location.href, text: (document.body ? document.body.innerText : "").slice(0, 12000) }) });
    const r = await fetch(BASE + "/ask", { method: "POST",
      headers: { "Content-Type": "application/json", "X-EV-Token": await token() },
      body: JSON.stringify({ question: $("q").value.trim() || "What is this page about?", page: res.result }) });
    if (r.status === 401) { await chrome.storage.local.remove("token"); refresh(); return; }
    $("answer").textContent = (await r.json()).answer;
  } catch (e) { $("answer").textContent = "Couldn't reach EV AI. Is it running?"; }
};

async function showShorts() {
  const { counts = {} } = await chrome.storage.local.get("counts");
  const day = counts[new Date().toISOString().slice(0, 10)] || {};
  const n = Object.values(day).reduce((a, b) => a + b, 0);
  const names = { youtube: "YouTube", instagram: "Instagram", tiktok: "TikTok" };
  const parts = Object.entries(day).filter(([, v]) => v > 0).map(([k, v]) => `${names[k] || k} ${v}`);
  const { videos = {} } = await chrome.storage.local.get("videos");
  const v = videos[new Date().toISOString().slice(0, 10)] || 0;
  $("shorts").innerHTML = "YouTube videos watched today: <b>" + v + "</b><br>Shorts scrolled today: " + n + (parts.length ? " (" + parts.join(", ") + ")" : "");
}

refresh();
showShorts();


// Focus this page: hide sidebars, comments, recommendations and ads on the current tab. Click again to undo.
$("focus").addEventListener("click", async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !/^https?:/.test(tab.url || "")) { $("focus").textContent = "Open a normal web page first"; return; }
  const key = "focus_" + tab.id;
  const on = !!(await chrome.storage.session.get(key))[key];
  const target = { tabId: tab.id };
  try {
    if (on) { await chrome.scripting.removeCSS({ target, files: ["focus.css"] }); await chrome.storage.session.remove(key); $("focus").textContent = "Focus page"; }
    else { await chrome.scripting.insertCSS({ target, files: ["focus.css"] }); await chrome.storage.session.set({ [key]: true }); $("focus").textContent = "Focus ON (undo)"; }
  } catch (e) { $("focus").textContent = "Can't focus this page"; }
});

// Tab tools
$("mute").onclick = async () => {
  const tabs = await chrome.tabs.query({ audible: true });
  const muted = await chrome.tabs.query({ muted: true });
  if (tabs.length) tabs.forEach((t) => chrome.tabs.update(t.id, { muted: true }));
  else muted.forEach((t) => chrome.tabs.update(t.id, { muted: false }));
  $("mute").textContent = tabs.length ? "Tabs muted (click to unmute)" : "Mute all noisy tabs";
};
$("dupes").onclick = async () => {
  const seen = new Set(), drop = [];
  for (const t of await chrome.tabs.query({ currentWindow: true })) {
    const k = (t.url || "").split("#")[0];
    if (!k || t.pinned) continue;
    if (seen.has(k)) drop.push(t.id); else seen.add(k);
  }
  if (drop.length) await chrome.tabs.remove(drop);
  $("dupes").textContent = drop.length ? "Closed " + drop.length + " duplicate tab(s)" : "No duplicate tabs";
};
$("copylink").onclick = async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  try {
    const u = new URL(tab.url);
    for (const k of [...u.searchParams.keys()]) if (/^(utm_|fbclid|gclid|igshid|si$|feature$)/.test(k)) u.searchParams.delete(k);
    await navigator.clipboard.writeText(u.href);
    $("copylink").textContent = "Clean link copied";
  } catch (e) { $("copylink").textContent = "Can't copy this page's link"; }
};


// Kill switch: while paused, EV AI cannot click, switch tabs or open pages in this browser.
async function showPause() { $("pauseSw").checked = !!(await chrome.storage.local.get("paused")).paused; }
$("pauseSw").onchange = async () => { await chrome.runtime.sendMessage({ type: "pause", on: $("pauseSw").checked }); showActivity(); };
showPause();

// Tab time machine: click a closed tab to open it again.
function ago(ms) {
  const m = Math.round((Date.now() - ms) / 60000);
  return m < 1 ? "just now" : m < 60 ? m + " min ago" : m < 1440 ? Math.round(m / 60) + " h ago" : Math.round(m / 1440) + " d ago";
}
async function showClosed() {
  const { closed = [] } = await chrome.storage.local.get("closed");
  const box = $("closed");
  box.textContent = "";
  if (!closed.length) { box.textContent = "Nothing closed yet."; return; }
  for (const t of closed.slice(0, 12)) {
    const b = document.createElement("button");
    b.className = "row";
    b.textContent = t.title;
    const s = document.createElement("small");
    s.textContent = new URL(t.url).hostname + " - " + ago(t.at);
    b.appendChild(s);
    b.onclick = () => chrome.tabs.create({ url: t.url });
    box.appendChild(b);
  }
}
async function showActivity() {
  const { activity = [] } = await chrome.storage.local.get("activity");
  const box = $("activity");
  box.textContent = "";
  if (!activity.length) { box.textContent = "EV has not done anything in Chrome yet."; return; }
  for (const a of activity.slice(0, 15)) {
    const d = document.createElement("div");
    d.className = "log";
    d.textContent = ago(a.at) + ": " + a.action.replace(/_/g, " ") + (a.host ? " on " + a.host : "");
    box.appendChild(d);
  }
}
showClosed();
showActivity();


// ---- tabs (Control / Tabs / Activity)
for (const n of ["control", "tabs", "log"]) {
  $("t_" + n).onclick = () => {
    for (const m of ["control", "tabs", "log"]) { $("p_" + m).hidden = m !== n; $("t_" + m).classList.toggle("on", m === n); }
    if (n === "tabs") { showFrozen(); showLater(); showClosed(); } else if (n === "log") showActivity();
  };
}

// ---- Ask EV button on selected text
chrome.storage.local.get("pillOn").then((r) => { $("pillSw").checked = !!r.pillOn; });
$("pillSw").onchange = () => chrome.storage.local.set({ pillOn: $("pillSw").checked });

// ---- this page: reader view and safety check
$("reader").onclick = async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !/^https?:/.test(tab.url || "")) { $("checkOut").textContent = "Open a normal web page first."; return; }
  await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["reader.js"] });
  window.close();
};
$("check").onclick = async () => {
  $("checkOut").textContent = "Checking…";
  const r = await chrome.runtime.sendMessage({ type: "check" });
  $("checkOut").textContent = (r && r.text) || "I can't check this page.";
};

// ---- tab tools: read later, freeze / restore a whole window
const ago2 = (ms) => ago(ms);
$("later").onclick = async () => { const r = await chrome.runtime.sendMessage({ type: "later" }); $("tabNote").textContent = r && r.ok ? "Saved to Read later." : "Open a normal web page first."; showLater(); };
$("freeze").onclick = async () => {
  const r = await chrome.runtime.sendMessage({ type: "freeze", close: true });
  $("tabNote").textContent = r && r.n ? "Froze " + r.n + " tab(s). Restore them below." : "No normal tabs to freeze.";
  showFrozen();
};
function listRow(box, title, sub, onclick, onremove) {
  const b = document.createElement("button");
  b.className = "row"; b.textContent = title;
  const s = document.createElement("small"); s.textContent = sub; b.appendChild(s);
  b.onclick = onclick;
  box.appendChild(b);
}
async function showFrozen() {
  const { frozen = [] } = await chrome.storage.local.get("frozen");
  const box = $("frozen"); box.textContent = "";
  if (!frozen.length) { box.textContent = "No frozen windows."; return; }
  for (const f of frozen) listRow(box, f.tabs.length + " tabs: " + f.tabs[0].title, ago(f.at) + " - click to restore",
    async () => { await chrome.runtime.sendMessage({ type: "restore", id: f.id }); showFrozen(); });
}
async function showLater() {
  const { later = [] } = await chrome.storage.local.get("later");
  const box = $("laterList"); box.textContent = "";
  if (!later.length) { box.textContent = "Nothing saved."; return; }
  for (const t of later.slice(0, 15)) listRow(box, t.title, new URL(t.url).hostname + " - click to open and remove",
    async () => {
      const { later: cur = [] } = await chrome.storage.local.get("later");
      await chrome.storage.local.set({ later: cur.filter((x) => x.url !== t.url) });
      chrome.tabs.create({ url: t.url }); showLater();
    });
}

chrome.storage.local.get("sitesOn").then((r) => { $("sitesSw").checked = r.sitesOn !== false; });
$("sitesSw").onchange = () => chrome.storage.local.set({ sitesOn: $("sitesSw").checked });

// ---- ad blocker: the switch turns Chrome's ad-domain rules on or off; "allow on this site" adds an exception for the open page
async function adsRefresh() {
  const { adsOn = true, adAllow = [] } = await chrome.storage.local.get(["adsOn", "adAllow"]);
  $("adsSw").checked = adsOn;
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  let host = "";
  try { if (tab && /^https?:/.test(tab.url || "")) host = new URL(tab.url).hostname.replace(/^www\./, ""); } catch (e) {}
  $("adSite").hidden = !adsOn || !host;
  $("adSite").dataset.host = host;
  $("adSite").textContent = adAllow.includes(host) ? "Block ads again on " + host : "Allow ads on " + host;
}
async function adsSyncRules() {
  const { adsOn = true, adAllow = [] } = await chrome.storage.local.get(["adsOn", "adAllow"]);
  await chrome.declarativeNetRequest.updateEnabledRulesets(adsOn ? { enableRulesetIds: ["ads"] } : { disableRulesetIds: ["ads"] });
  const old = (await chrome.declarativeNetRequest.getDynamicRules()).filter((r) => r.id >= 10000).map((r) => r.id);
  await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: old, addRules: adAllow.slice(0, 200).map((h, i) => ({
    id: 10000 + i, priority: 5, action: { type: "allowAllRequests" }, condition: { requestDomains: [h], resourceTypes: ["main_frame", "sub_frame"] } })) });
}
$("adsSw").onchange = async () => { await chrome.storage.local.set({ adsOn: $("adsSw").checked }); await adsSyncRules(); adsRefresh(); };
$("adSite").onclick = async () => {
  const host = $("adSite").dataset.host; if (!host) return;
  const { adAllow = [] } = await chrome.storage.local.get("adAllow");
  await chrome.storage.local.set({ adAllow: adAllow.includes(host) ? adAllow.filter((h) => h !== host) : [...adAllow, host] });
  await adsSyncRules(); adsRefresh();
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true }); if (tab) chrome.tabs.reload(tab.id);
};
adsRefresh();


// ---- 1.12: read text from the screen, dark mode, screenshot
$("ocr").onclick = async () => {
  const r = await chrome.runtime.sendMessage({ type: "area" });
  if (r && r.ok) window.close(); else $("checkOut").textContent = "Open a normal web page first.";
};
$("ocrAll").onclick = async () => { await chrome.runtime.sendMessage({ type: "visible_ocr" }); window.close(); };
$("shot").onclick = async () => {
  const r = await chrome.runtime.sendMessage({ type: "shot" });
  $("shot").textContent = r && r.ok ? "Saved to Downloads" : "Can't capture this page";
};
async function darkHostOf(tab) { try { return new URL(tab.url).hostname; } catch (e) { return ""; } }
async function darkRefresh() {
  const tab = await activeTabP(); if (!tab) return;
  try { const r = await chrome.tabs.sendMessage(tab.id, { type: "dark_get" }); $("dark").textContent = r && r.on ? "Dark mode ON (undo)" : "Dark mode"; }
  catch (e) { $("dark").disabled = true; $("dark").title = "Not available on this page"; }
}
async function activeTabP() { const [t] = await chrome.tabs.query({ active: true, currentWindow: true }); return t; }
$("dark").onclick = async () => {
  const tab = await activeTabP(); if (!tab) return;
  try {
    const now = await chrome.tabs.sendMessage(tab.id, { type: "dark_get" });
    const want = !(now && now.on);
    await chrome.tabs.sendMessage(tab.id, { type: "dark_set", on: want });
    const host = await darkHostOf(tab);
    const { darkHosts = [] } = await chrome.storage.local.get("darkHosts");
    const next = darkHosts.filter((h) => h !== host); if (want && host) next.push(host);
    await chrome.storage.local.set({ darkHosts: next.slice(-200) });
    $("dark").textContent = want ? "Dark mode ON (undo)" : "Dark mode";
  } catch (e) { $("dark").textContent = "Can't change this page"; }
};
darkRefresh();

// ---- 1.13.0: cookie pop-ups, tab grouping / sorting / copying, text size
chrome.storage.local.get("cookiesOn").then((r) => { $("cookSw").checked = r.cookiesOn !== false; });
$("cookSw").onchange = () => chrome.storage.local.set({ cookiesOn: $("cookSw").checked });
const tabNote = (t) => { $("tabNote").textContent = t; };
$("group").onclick = async () => { const r = await chrome.runtime.sendMessage({ type: "tabcmd", action: "group_tabs" }); tabNote(r && r.ok ? "Grouped " + r.n + " tabs into " + r.groups + " group(s)" : "Could not group tabs"); };
$("ungroup").onclick = async () => { await chrome.runtime.sendMessage({ type: "tabcmd", action: "ungroup_tabs" }); tabNote("Tabs ungrouped"); };
$("sortTabs").onclick = async () => { const r = await chrome.runtime.sendMessage({ type: "tabcmd", action: "sort_tabs" }); tabNote(r && r.ok ? "Sorted " + r.n + " tabs by site" : "Could not sort tabs"); };
$("zoomIn").onclick = () => chrome.runtime.sendMessage({ type: "tabcmd", action: "zoom_in" });
$("zoomOut").onclick = () => chrome.runtime.sendMessage({ type: "tabcmd", action: "zoom_out" });
$("copyTabs").onclick = async () => {
  const tabs = (await chrome.tabs.query({ currentWindow: true })).filter((t) => /^https?:/.test(t.url || ""));
  try { await navigator.clipboard.writeText(tabs.map((t) => (t.title || t.url) + "\n" + t.url).join("\n\n")); tabNote("Copied " + tabs.length + " links"); }
  catch (e) { tabNote("Could not copy"); }
};

// ---- 1.14.0: reading time and "copy this page as a Markdown link"
async function pageWords() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !/^https?:/.test(tab.url || "")) return null;
  const [r] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: () => {
    const root = document.querySelector("article, main") || document.body;
    return { words: ((root && root.innerText) || "").trim().split(/\s+/).filter(Boolean).length, title: document.title, url: location.href, sel: String(getSelection() || "").trim() };
  } });
  return r && r.result;
}
$("readTime").onclick = async () => {
  const r = await pageWords();
  tabNote(r ? r.words + " words, about " + Math.max(1, Math.round(r.words / 230)) + " min to read" : "Open a normal web page first");
};
$("copyMd").onclick = async () => {
  const r = await pageWords();
  if (!r) { tabNote("Open a normal web page first"); return; }
  const t = (r.title || r.url).replace(/([\[\]])/g, "\\$1");
  try { await navigator.clipboard.writeText("[" + t + "](" + r.url + ")" + (r.sel ? "\n\n> " + r.sel.replace(/\n+/g, "\n> ") : "")); tabNote("Copied as a Markdown link" + (r.sel ? " with your selection" : "")); }
  catch (e) { tabNote("Could not copy"); }
};
