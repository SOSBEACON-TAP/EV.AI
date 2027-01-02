// EV AI for Chrome: waits for commands from EV AI running on this computer (127.0.0.1 only)
// and carries them out in the browser. It never reads a page unless you ask.
const BASE = "http://127.0.0.1:47615";
let running = false;

async function token() {
  return (await chrome.storage.local.get("token")).token || "";
}

function grabPage() {   // runs inside the page
  return { title: document.title, url: location.href, text: (document.body ? document.body.innerText : "").slice(0, 12000) };
}

function clickText(text) {   // runs inside the page
  const want = text.toLowerCase();
  const els = [...document.querySelectorAll("a, button, [role=button], input[type=submit], input[type=button], summary")];
  const label = (e) => (e.innerText || e.value || e.getAttribute("aria-label") || e.title || "").trim().toLowerCase();
  const hit = els.find((e) => label(e) === want) || els.find((e) => label(e).includes(want));
  if (!hit) return false;
  hit.scrollIntoView({ block: "center" });
  hit.click();
  return true;
}

function scrollPage(dir) {   // runs inside the page
  const h = Math.max(200, window.innerHeight * 0.8);
  if (dir === "down") window.scrollBy({ top: h, behavior: "smooth" });
  else if (dir === "up") window.scrollBy({ top: -h, behavior: "smooth" });
  else if (dir === "top") window.scrollTo({ top: 0, behavior: "smooth" });
  else window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" });
}

async function activeTab() {
  const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
  return tab;
}


// ---- 1.9 helpers: reader view, page check, freeze / restore tabs, read later, command bar prefill
async function injectFile(tabId, file) {
  const [r] = await chrome.scripting.executeScript({ target: { tabId }, files: [file] });
  return r && r.result;
}
function checkText(res) {
  if (!res) return "I can't check this kind of page.";
  const head = res.verdict === "risky" ? "Be careful with " : res.verdict === "careful" ? "A few things to watch on " : "No warning signs found on ";
  const lines = res.findings.map((f) => (f.level >= 2 ? "• SERIOUS: " : "• ") + f.text);
  return head + res.host + "." + (lines.length ? "\n" + lines.join("\n") : "\nIt uses https and nothing odd stood out. This is a quick local check, not a guarantee.");
}
async function checkPage(tab) {
  if (!tab || !/^https?:/.test(tab.url || "")) return "I can only check normal web pages.";
  try { return checkText(await injectFile(tab.id, "check.js")); } catch (e) { return "I can't check this page."; }
}
async function freezeTabs(closeThem) {
  const win = await chrome.windows.getLastFocused();
  const tabs = (await chrome.tabs.query({ windowId: win.id })).filter((t) => /^https?:/.test(t.url || "") && !t.pinned);
  if (!tabs.length) return 0;
  const { frozen = [] } = await chrome.storage.local.get("frozen");
  frozen.unshift({ id: Date.now(), at: Date.now(), tabs: tabs.map((t) => ({ title: (t.title || t.url).slice(0, 120), url: t.url })) });
  await chrome.storage.local.set({ frozen: frozen.slice(0, 10) });
  if (closeThem) {
    const rest = await chrome.tabs.query({ windowId: win.id });
    if (rest.length === tabs.length) await chrome.tabs.create({ windowId: win.id });   // keep the window alive
    await chrome.tabs.remove(tabs.map((t) => t.id));
  }
  return tabs.length;
}
async function restoreFrozen(id) {
  const { frozen = [] } = await chrome.storage.local.get("frozen");
  const set = id ? frozen.find((f) => f.id === id) : frozen[0];
  if (!set) return 0;
  await chrome.windows.create({ url: set.tabs.map((t) => t.url) });
  await chrome.storage.local.set({ frozen: frozen.filter((f) => f.id !== set.id) });
  return set.tabs.length;
}
async function readLater(tab) {
  if (!tab || !/^https?:/.test(tab.url || "")) return false;
  const { later = [] } = await chrome.storage.local.get("later");
  if (!later.some((x) => x.url === tab.url)) later.unshift({ title: (tab.title || tab.url).slice(0, 120), url: tab.url, at: Date.now() });
  await chrome.storage.local.set({ later: later.slice(0, 50) });
  return true;
}
async function openBarWith(tab, payload) {   // payload: { question } to ask, or { show } to display text
  if (!tab || !/^https?:/.test(tab.url || "")) return;
  await chrome.storage.session.set({ barPrefill: payload || {} });
  try {
    const [r] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: () => !!(window.__evBar && window.__evBar.open && (window.__evBar.open(), true)) });
    if (!r || !r.result) await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["bar.js"] });
  } catch (e) { /* page not allowed */ }
}


// WhatsApp Web opened by EV with the message already typed: wait for the chat, then click Send.
async function waSend() {
  let tab = null;
  for (let i = 0; i < 60 && !tab; i++) {               // the tab may still be opening (up to 30 s)
    const tabs = await chrome.tabs.query({ url: "https://web.whatsapp.com/*" });
    tab = tabs.find((t) => t.active) || tabs.sort((a, b) => b.id - a.id)[0] || null;
    if (!tab) await new Promise((r) => setTimeout(r, 500));
  }
  if (!tab) return;
  const [r] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: async () => {
    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    for (let i = 0; i < 90; i++) {                      // up to 45 s for the chat to load
      const box = document.querySelector("footer [contenteditable='true']") || document.querySelector("div[contenteditable='true'][data-tab]");
      const icon = document.querySelector("footer span[data-icon='send']") || document.querySelector("span[data-icon='send']");
      const btn = (icon && icon.closest("button")) || document.querySelector("footer button[aria-label='Send']");
      if (box && (box.innerText || "").trim() && btn) { await sleep(400); btn.click(); await sleep(800); return "sent"; }
      if (box && (box.innerText || "").trim() && i > 20) {   // no button found: press Enter inside the box instead
        box.focus();
        for (const t of ["keydown", "keypress", "keyup"]) box.dispatchEvent(new KeyboardEvent(t, { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true }));
        await sleep(800); return "enter";
      }
      await sleep(500);
    }
    return "timeout";
  } });
  return r && r.result;
}

async function run(cmd) {
  const tab = await activeTab();
  const inTab = (func, args = []) => chrome.scripting.executeScript({ target: { tabId: tab.id }, func, args });
  switch (cmd.action) {
    case "open_url": {   // a site that is already open is brought to the front instead of opening a duplicate tab
      const norm = (h) => h.replace(/^(www|m)\./, "");
      let u;
      try { u = new URL(cmd.url); } catch (e) { return chrome.tabs.create({ url: cmd.url }); }
      const hit = (await chrome.tabs.query({})).find((t) => { try { return norm(new URL(t.url).hostname) === norm(u.hostname); } catch (e) { return false; } });
      if (!hit) return chrome.tabs.create({ url: cmd.url });
      const bare = (u.pathname === "/" || u.pathname === "") && !u.search;
      await chrome.tabs.update(hit.id, bare ? { active: true } : { active: true, url: cmd.url });
      return chrome.windows.update(hit.windowId, { focused: true });
    }
    case "new_tab": return chrome.tabs.create({});
    case "close_tab": return tab && chrome.tabs.remove(tab.id);
    case "back": return tab && chrome.tabs.goBack(tab.id);
    case "forward": return tab && chrome.tabs.goForward(tab.id);
    case "reload": return tab && chrome.tabs.reload(tab.id);
    case "scroll": return tab && inTab(scrollPage, [cmd.dir]);
    case "click": return tab && inTab(clickText, [cmd.text]);
    case "next_tab":
    case "prev_tab": {
      const tabs = await chrome.tabs.query({ lastFocusedWindow: true });
      const i = tabs.findIndex((t) => t.id === tab.id);
      const j = (i + (cmd.action === "next_tab" ? 1 : tabs.length - 1)) % tabs.length;
      return chrome.tabs.update(tabs[j].id, { active: true });
    }
    case "switch_tab": {
      const want = cmd.text.toLowerCase();
      const hit = (await chrome.tabs.query({})).find((t) => (t.title + " " + t.url).toLowerCase().includes(want));
      if (hit) { await chrome.tabs.update(hit.id, { active: true }); return chrome.windows.update(hit.windowId, { focused: true }); }
      return;
    }
    case "mute_tabs": {   // silence every tab that is playing sound
      for (const t of await chrome.tabs.query({ audible: true })) chrome.tabs.update(t.id, { muted: true });
      return;
    }
    case "unmute_tabs": {
      for (const t of await chrome.tabs.query({ muted: true })) chrome.tabs.update(t.id, { muted: false });
      return;
    }
    case "close_duplicates": {   // keep one tab per address
      const seen = new Set(), drop = [];
      for (const t of await chrome.tabs.query({ lastFocusedWindow: true })) {
        const k = (t.url || "").split("#")[0];
        if (!k || t.pinned) continue;
        if (seen.has(k)) drop.push(t.id); else seen.add(k);
      }
      return drop.length && chrome.tabs.remove(drop);
    }
    case "group_tabs": return groupTabs();
    case "ungroup_tabs": return ungroupTabs();
    case "sort_tabs": return sortTabs();
    case "zoom_in":
    case "zoom_out":
    case "zoom_reset": return tab && zoomTab(tab, cmd.action);
    case "reader_view": return tab && /^https?:/.test(tab.url || "") && injectFile(tab.id, "reader.js");
    case "check_page": return openBarWith(tab, { show: await checkPage(tab) });
    case "freeze_tabs": return freezeTabs(true);
    case "restore_tabs": return restoreFrozen();
    case "read_later": return readLater(tab);
    case "wa_send": return waSend();   // WhatsApp Web has the message typed: click Send (a program pressing Enter is unreliable)
    case "page_text": {   // EV asked about the page: send it back to EV on this PC
      if (!tab || !/^https?:/.test(tab.url || "")) return;
      const [res] = await inTab(grabPage);
      return fetch(BASE + "/page", {
        method: "POST", headers: { "Content-Type": "application/json", "X-EV-Token": await token() },
        body: JSON.stringify({ page: res.result }),
      });
    }
  }
}

// ---- short-video counter: the totals are kept here and sent to EV AI on this PC
const today = () => new Date().toISOString().slice(0, 10);

async function countShort(site) {
  const day = today();
  const { counts = {}, pending = {} } = await chrome.storage.local.get(["counts", "pending"]);
  counts[day] = counts[day] || {};
  counts[day][site] = (counts[day][site] || 0) + 1;
  pending[site] = (pending[site] || 0) + 1;
  for (const d of Object.keys(counts).sort().slice(0, -14)) delete counts[d];
  await chrome.storage.local.set({ counts, pending });
  flush();
}

async function flush() {   // tell EV AI about shorts it has not heard of yet
  const t = await token();
  if (!t) return;
  const { pending = {} } = await chrome.storage.local.get("pending");
  for (const [site, n] of Object.entries(pending)) {
    if (!n) continue;
    try {
      const r = await fetch(BASE + "/count", { method: "POST", headers: { "Content-Type": "application/json", "X-EV-Token": t },
        body: JSON.stringify({ site, n: Math.min(n, 50) }) });
      if (!r.ok) return;
      pending[site] = n - Math.min(n, 50);
      await chrome.storage.local.set({ pending });
    } catch (e) { return; }
  }
}

async function countVideo() {   // regular YouTube videos watched today (kept in this browser only)
  const day = today();
  const { videos = {} } = await chrome.storage.local.get("videos");
  videos[day] = (videos[day] || 0) + 1;
  for (const d of Object.keys(videos).sort().slice(0, -30)) delete videos[d];
  const { pending = {} } = await chrome.storage.local.get("pending");
  pending.video = (pending.video || 0) + 1;       // EV AI keeps the count too, for the Insights report
  await chrome.storage.local.set({ videos, pending });
  flush();
}

async function countWatched() {   // a short that stayed on screen 10 seconds or more (EV AI keeps the count for the Insights report)
  const day = today();
  const { watched = {}, pending = {} } = await chrome.storage.local.get(["watched", "pending"]);
  watched[day] = (watched[day] || 0) + 1;
  for (const d of Object.keys(watched).sort().slice(0, -30)) delete watched[d];
  pending.watched = (pending.watched || 0) + 1;
  await chrome.storage.local.set({ watched, pending });
  flush();
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (!msg) return;
  if (msg.type === "short") countShort(msg.site);
  else if (msg.type === "watched") countWatched();
  else if (msg.type === "video") countVideo();
  else if (msg.type === "state") { isPaused().then((paused) => sendResponse({ paused })); return true; }
  else if (msg.type === "pause") { setPaused(!!msg.on).then(() => sendResponse({ paused: !!msg.on })); return true; }
  else if (msg.type === "ask") { askEV(msg.question, msg.page).then(sendResponse); return true; }
  else if (msg.type === "ev_meet") { meetEV(msg.payload).then(sendResponse); return true; }
  else if (msg.type === "check") { activeTab().then(checkPage).then((text) => sendResponse({ text })); return true; }
  else if (msg.type === "reader") { activeTab().then((t) => t && injectFile(t.id, "reader.js")).then(() => sendResponse({})).catch(() => sendResponse({})); return true; }
  else if (msg.type === "openbar") { openBarWith(sender.tab, { question: String(msg.prefill || "").slice(0, 3000) }); }
  else if (msg.type === "prefill") { chrome.storage.session.get("barPrefill").then(async (r) => { await chrome.storage.session.remove("barPrefill"); sendResponse(r.barPrefill || {}); }); return true; }
  else if (msg.type === "freeze") { freezeTabs(!!msg.close).then((n) => sendResponse({ n })); return true; }
  else if (msg.type === "restore") { restoreFrozen(msg.id).then((n) => sendResponse({ n })); return true; }
  else if (msg.type === "later") { activeTab().then(readLater).then((ok) => sendResponse({ ok })); return true; }
});


// ---- 1.12: read text from pictures (EV AI's vision does the reading), dark mode, screenshots
const IMG_OK = ["image/png", "image/jpeg", "image/webp", "image/gif"];
function toBase64(buf) {
  const bytes = new Uint8Array(buf); let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}
async function prepImage(blob) {   // small enough and a type EV accepts: send as is; otherwise redraw smaller as JPEG
  if (IMG_OK.includes(blob.type) && blob.size <= 3500000) return { blob, mime: blob.type };
  const bmp = await createImageBitmap(blob);
  const k = Math.min(1, 1800 / Math.max(bmp.width, bmp.height));
  const c = new OffscreenCanvas(Math.max(1, Math.round(bmp.width * k)), Math.max(1, Math.round(bmp.height * k)));
  const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(bmp, 0, 0, c.width, c.height);
  return { blob: await c.convertToBlob({ type: "image/jpeg", quality: 0.85 }), mime: "image/jpeg" };
}
async function sendImage(blob, mode) {
  const t = await token();
  if (!t) return "EV AI is not paired with Chrome yet. Click the EV icon in the toolbar and pair it.";
  let prep;
  try { prep = await prepImage(blob); } catch (e) { return "I can't open this kind of picture. Try 'Read text from an area' and drag a box over it."; }
  try {
    const r = await fetch(BASE + "/image", { method: "POST", headers: { "Content-Type": "application/json", "X-EV-Token": t },
      body: JSON.stringify({ image: toBase64(await prep.blob.arrayBuffer()), mime: prep.mime, mode }), signal: AbortSignal.timeout(120000) });
    if (r.status === 401) { await chrome.storage.local.remove("token"); return "Pairing expired. Pair EV AI again from the toolbar icon."; }
    if (!r.ok) return "EV AI could not read that picture.";
    return (await r.json()).text || "No text found.";
  } catch (e) { return "Couldn't reach EV AI. Is it running?"; }
}
async function readPicture(tab, blobPromise, mode) {
  await openBarWith(tab, { show: mode === "read" ? "EV is reading the text in the picture…" : "EV is looking at the picture…" });
  let text;
  try { text = await sendImage(await blobPromise, mode); } catch (e) { text = "I couldn't get that picture. Use 'Read text from an area' and drag a box over it."; }
  await openBarWith(tab, { show: text });
}
async function startArea(tab) {
  if (!tab || !/^https?:/.test(tab.url || "")) return false;
  try { await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["area.js"] }); return true; } catch (e) { return false; }
}
async function shotBlob(tab) {
  return (await fetch(await chrome.tabs.captureVisibleTab(tab.windowId, { format: "png" }))).blob();
}
async function cropShot(tab, r, dpr) {
  const bmp = await createImageBitmap(await shotBlob(tab));
  const sx = Math.max(0, Math.round(r.x * dpr)), sy = Math.max(0, Math.round(r.y * dpr));
  const sw = Math.min(bmp.width - sx, Math.round(r.w * dpr)), sh = Math.min(bmp.height - sy, Math.round(r.h * dpr));
  const c = new OffscreenCanvas(Math.max(1, sw), Math.max(1, sh));
  c.getContext("2d").drawImage(bmp, sx, sy, sw, sh, 0, 0, sw, sh);
  return c.convertToBlob({ type: "image/png" });
}
async function saveShot(tab) {
  const url = await chrome.tabs.captureVisibleTab(tab.windowId, { format: "png" });
  const stamp = new Date().toISOString().replace(/[:T]/g, "-").slice(0, 19);
  await chrome.downloads.download({ url, filename: "EV-screenshot-" + stamp + ".png" });
}
function makeMenus() {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({ id: "ev_read_image", title: "EV: read the text in this image", contexts: ["image"] });
    chrome.contextMenus.create({ id: "ev_explain_image", title: "EV: explain this image", contexts: ["image"] });
    chrome.contextMenus.create({ id: "ev_read_area", title: "EV: read text from an area of this page", contexts: ["page", "frame"] });
  });
}
chrome.runtime.onInstalled.addListener(makeMenus);
chrome.runtime.onStartup.addListener(makeMenus);
chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (!tab) return;
  if (info.menuItemId === "ev_read_area") return startArea(tab);
  if (info.menuItemId === "ev_read_image" || info.menuItemId === "ev_explain_image") {
    const mode = info.menuItemId === "ev_read_image" ? "read" : "explain";
    readPicture(tab, fetch(info.srcUrl).then((r) => { if (!r.ok) throw new Error("fetch"); return r.blob(); }), mode);
  }
});
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (!msg) return;
  if (msg.type === "area") { activeTab().then(startArea).then((ok) => sendResponse({ ok })); return true; }
  if (msg.type === "area_done" && sender.tab) { readPicture(sender.tab, cropShot(sender.tab, msg.rect, msg.dpr || 1), "read"); return; }
  if (msg.type === "visible_ocr") { activeTab().then((tab) => { if (tab) readPicture(tab, shotBlob(tab), "read"); sendResponse({ ok: !!tab }); }); return true; }
  if (msg.type === "shot") { activeTab().then(saveShot).then(() => sendResponse({ ok: true })).catch(() => sendResponse({ ok: false })); return true; }
});

// ---- command bar: the question goes to EV AI on this PC and the answer comes back (only when you press Enter)
async function askEV(question, page) {
  const t = await token();
  if (!t) return { error: "EV AI is not paired with Chrome yet. Click the EV icon in the toolbar and pair it." };
  try {
    const r = await fetch(BASE + "/ask", { method: "POST", headers: { "Content-Type": "application/json", "X-EV-Token": t },
      body: JSON.stringify({ question: String(question || "").slice(0, 1000), page: page || {} }), signal: AbortSignal.timeout(120000) });
    if (r.status === 401) { await chrome.storage.local.remove("token"); return { error: "Pairing expired. Pair EV AI again from the toolbar icon." }; }
    return { answer: (await r.json()).answer };
  } catch (e) { return { error: "Couldn't reach EV AI. Is it running?" }; }
}

// ---- Meet panel: a caption line to translate, or a maths question (text only, to EV AI on this PC)
async function meetEV(payload) {
  const t = await token();
  if (!t) return { error: "EV AI is not paired with Chrome yet. Click the EV icon in the toolbar and pair it." };
  const p = payload || {};
  try {
    const r = await fetch(BASE + "/meet", { method: "POST", headers: { "Content-Type": "application/json", "X-EV-Token": t },
      body: JSON.stringify({ kind: String(p.kind || ""), text: String(p.text || "").slice(0, 900), question: String(p.question || "").slice(0, 3000),
        target: String(p.target || "English"), source: String(p.source || "auto"), mode: String(p.mode || "steps"),
        audio: p.kind === "listen" ? String(p.audio || "").slice(0, 1200000) : undefined, mime: String(p.mime || "") }), signal: AbortSignal.timeout(120000) });
    if (r.status === 401) { await chrome.storage.local.remove("token"); return { error: "Pairing expired. Pair EV AI again from the toolbar icon." }; }
    return await r.json();
  } catch (e) { return { error: "Couldn't reach EV AI. Is it running?" }; }
}

chrome.commands.onCommand.addListener(async (name) => {
  if (name !== "toggle-bar") return;
  const tab = await activeTab();
  if (!tab || !/^https?:/.test(tab.url || "")) return;          // Chrome does not allow pages like chrome:// or the web store
  try { await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["bar.js"] }); } catch (e) { /* page not allowed */ }
});

// ---- instant kill switch: while paused, EV AI cannot control the browser (it still answers questions)
async function isPaused() { return !!(await chrome.storage.local.get("paused")).paused; }
async function setPaused(on) {
  await chrome.storage.local.set({ paused: on });
  chrome.action.setBadgeText({ text: on ? "II" : "" });
  chrome.action.setBadgeBackgroundColor({ color: "#ff3b3b" });
  await logActivity(on ? "PAUSED: EV control switched off" : "RESUMED: EV control switched on", "");
}
isPaused().then((on) => { if (on) { chrome.action.setBadgeText({ text: "II" }); chrome.action.setBadgeBackgroundColor({ color: "#ff3b3b" }); } });

// ---- what EV did in the browser (action and site only; never page text), newest first, last 40
async function activeHost() {
  try { const t = await activeTab(); return t && t.url ? new URL(t.url).hostname : ""; } catch (e) { return ""; }
}
async function logActivity(action, host) {
  const { activity = [] } = await chrome.storage.local.get("activity");
  activity.unshift({ at: Date.now(), action, host });
  await chrome.storage.local.set({ activity: activity.slice(0, 40) });
}

// ---- tab time machine: tabs you closed lately, so one click brings them back (title and address only)
const live = new Map();
async function snapshotTabs() { for (const t of await chrome.tabs.query({})) if (t.url) live.set(t.id, { title: t.title || t.url, url: t.url }); }
snapshotTabs();
chrome.tabs.onCreated.addListener((t) => { if (t.url) live.set(t.id, { title: t.title || t.url, url: t.url }); });
chrome.tabs.onUpdated.addListener((id, change, t) => { if (t.url && (change.url || change.title || change.status === "complete")) live.set(id, { title: t.title || t.url, url: t.url }); });
chrome.tabs.onRemoved.addListener(async (id) => {
  const t = live.get(id);
  live.delete(id);
  if (!t || !/^https?:/.test(t.url)) return;
  const { closed = [] } = await chrome.storage.local.get("closed");
  const next = [{ ...t, at: Date.now() }, ...closed.filter((x) => x.url !== t.url)].slice(0, 30);
  await chrome.storage.local.set({ closed: next });
});

async function syncRules() {   // Karen mode: block the websites EV AI lists (rules stay even if EV AI is closed)
  try {
    const r = await fetch(BASE + "/rules", { headers: { "X-EV-Token": await token() }, signal: AbortSignal.timeout(5000) });
    if (!r.ok) return;
    const { blocked_sites, allow_only, allowed_sites } = await r.json();
    const redirect = { type: "redirect", redirect: { extensionPath: "/blocked.html" } };
    let rules = blocked_sites.slice(0, 100).map((d, i) => ({
      id: i + 1, priority: 1, action: redirect,
      condition: { requestDomains: [d], resourceTypes: ["main_frame"] },
    }));
    if (allow_only) {   // allow-list: everything is blocked except the listed sites (and EV AI itself)
      const ok = ["127.0.0.1", "localhost", ...(allowed_sites || []).slice(0, 100)];
      rules = [
        { id: 1, priority: 1, action: redirect, condition: { regexFilter: "^https?://", resourceTypes: ["main_frame"] } },
        { id: 2, priority: 2, action: { type: "allow" }, condition: { requestDomains: ok, resourceTypes: ["main_frame"] } },
      ];
    }
    const old = await chrome.declarativeNetRequest.getDynamicRules();
    await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: old.filter((x) => x.id < 10000).map((x) => x.id), addRules: rules });   // ids 10000+ belong to the ad blocker's allow-list
  } catch (e) { /* EV AI not running: keep the last rules */ }
}

// EV AI is not running: ask Chrome to start it quietly (hidden, in the tray). At most once a minute.
let lastWake = 0;
function wakeEV() {
  if (Date.now() - lastWake < 60000) return;
  lastWake = Date.now();
  try {
    const port = chrome.runtime.connectNative("com.sosbeacon.evai");
    port.onDisconnect.addListener(() => { void chrome.runtime.lastError; });
  } catch (e) { /* the helper is not registered yet: open EV AI once */ }
}

// ---- time per website (only the site in the focused Chrome window; sent to EV AI on this computer, never anywhere else)
let lastTick = 0;
async function trackSites() {
  const now = Date.now();
  const dt = lastTick ? Math.min((now - lastTick) / 1000, 40) : 0;     // a long gap (computer asleep) counts as nothing
  lastTick = now;
  if (dt < 1) return;
  try {
    if ((await chrome.storage.local.get("sitesOn")).sitesOn === false) return;
    const w = await chrome.windows.getLastFocused();
    if (!w.focused) return;
    const [tab] = await chrome.tabs.query({ active: true, windowId: w.id });
    if (!tab || tab.incognito || !/^https?:/.test(tab.url || "")) return;
    const host = new URL(tab.url).hostname.replace(/^www\./, "");
    const { siteTime = {} } = await chrome.storage.local.get("siteTime");
    siteTime[host] = (siteTime[host] || 0) + dt;
    await chrome.storage.local.set({ siteTime });
  } catch (e) { /* no window, or a page Chrome does not describe */ }
}
async function flushSites(t) {
  const { siteTime = {} } = await chrome.storage.local.get("siteTime");
  const send = Object.entries(siteTime).filter(([, v]) => v >= 5).slice(0, 40);
  if (!send.length) return;
  try {
    const r = await fetch(BASE + "/sites", { method: "POST", headers: { "Content-Type": "application/json", "X-EV-Token": t },
      body: JSON.stringify({ sites: Object.fromEntries(send.map(([h, v]) => [h, Math.round(v)])) }) });
    if (!r.ok) return;
    const cur = (await chrome.storage.local.get("siteTime")).siteTime || {};
    for (const [h, v] of send) { cur[h] = (cur[h] || 0) - Math.round(v); if (cur[h] < 1) delete cur[h]; }
    await chrome.storage.local.set({ siteTime: cur });
  } catch (e) { /* EV AI is not running: keep the seconds and send them later */ }
}

async function loop() {
  if (running) return;
  running = true;
  try {
    for (;;) {
      const t = await token();
      if (!t) break;
      try {
        const r = await fetch(BASE + "/poll", { headers: { "X-EV-Token": t, "X-EV-Ext-Version": chrome.runtime.getManifest().version }, signal: AbortSignal.timeout(30000) });
        if (r.status === 401) { await chrome.storage.local.remove("token"); break; }
        flush();
        syncRules();
        await trackSites();
        flushSites(t);
        const { command } = await r.json();
        if (command && command.action === "reload_extension") { chrome.runtime.reload(); break; }
        if (command) {
          if (await isPaused()) { await logActivity("ignored (paused): " + command.action, ""); }   // the kill switch is on
          else { try { await run(command); await logActivity(command.action, await activeHost()); } catch (e) { console.warn("EV command failed", e); } }
        }
      } catch (e) {
        wakeEV();
        await new Promise((ok) => setTimeout(ok, 5000));   // EV AI isn't running: try again soon
      }
    }
  } finally { running = false; }
}

chrome.alarms.create("keepalive", { periodInMinutes: 0.5 });
chrome.alarms.onAlarm.addListener(() => { trackSites(); loop(); });
chrome.runtime.onStartup.addListener(loop);
chrome.runtime.onInstalled.addListener(loop);
chrome.storage.onChanged.addListener((c) => { if (c.token) loop(); });
loop();


// ---- 1.13.0: tab groups, sorting and zoom (Tab tools in the popup, and "group my tabs" by voice)
const _siteOf = (u) => { try { return new URL(u).hostname.replace(/^(www|m)\./, ""); } catch (e) { return ""; } };
async function groupTabs() {
  const tabs = (await chrome.tabs.query({ currentWindow: true })).filter((t) => /^https?:/.test(t.url || "") && !t.pinned);
  const by = {};
  for (const t of tabs) (by[_siteOf(t.url)] = by[_siteOf(t.url)] || []).push(t.id);
  const colors = ["blue", "red", "yellow", "green", "pink", "purple", "cyan", "orange", "grey"];
  let groups = 0, n = 0;
  for (const [site, ids] of Object.entries(by)) {
    if (ids.length < 2) continue;
    const g = await chrome.tabs.group({ tabIds: ids });
    await chrome.tabGroups.update(g, { title: site.replace(/\.[a-z.]+$/, ""), color: colors[groups % colors.length] });
    groups++; n += ids.length;
  }
  return { ok: true, n, groups };
}
async function ungroupTabs() {
  const tabs = await chrome.tabs.query({ currentWindow: true });
  const ids = tabs.filter((t) => t.groupId !== -1).map((t) => t.id);
  if (ids.length) await chrome.tabs.ungroup(ids);
  return { ok: true, n: ids.length };
}
async function sortTabs() {
  const tabs = (await chrome.tabs.query({ currentWindow: true })).filter((t) => !t.pinned);
  const sorted = tabs.slice().sort((a, b) => _siteOf(a.url).localeCompare(_siteOf(b.url)) || (a.title || "").localeCompare(b.title || ""));
  const first = tabs.length ? Math.min(...tabs.map((t) => t.index)) : 0;
  for (let i = 0; i < sorted.length; i++) { try { await chrome.tabs.move(sorted[i].id, { index: first + i }); } catch (e) {} }
  return { ok: true, n: sorted.length };
}
async function zoomTab(tab, how) {
  const z = await chrome.tabs.getZoom(tab.id);
  const next = how === "zoom_reset" ? 1 : Math.max(0.25, Math.min(5, +(z + (how === "zoom_in" ? 0.1 : -0.1)).toFixed(2)));
  await chrome.tabs.setZoom(tab.id, next);
  return { ok: true, zoom: next };
}
chrome.runtime.onMessage.addListener((m, _s, send) => {
  if (!m || m.type !== "tabcmd") return;
  const f = { group_tabs: groupTabs, ungroup_tabs: ungroupTabs, sort_tabs: sortTabs }[m.action];
  (async () => {
    try {
      if (f) return send(await f());
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      send(tab ? await zoomTab(tab, m.action) : { ok: false });
    } catch (e) { send({ ok: false, error: String(e) }); }
  })();
  return true;
});


// ---- ad blocker: Chrome forgets which static rulesets were on after an extension update, so the switch and the allow-list are re-applied
// whenever the browser starts, the extension is installed or updated, and the settings change (not only when the popup is opened).
async function adsSync() {
  try {
    const { adsOn = true, adAllow = [] } = await chrome.storage.local.get(["adsOn", "adAllow"]);
    await chrome.declarativeNetRequest.updateEnabledRulesets(adsOn ? { enableRulesetIds: ["ads"] } : { disableRulesetIds: ["ads"] });
    const old = (await chrome.declarativeNetRequest.getDynamicRules()).filter((r) => r.id >= 10000).map((r) => r.id);
    await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: old, addRules: adAllow.slice(0, 200).map((h, i) => ({
      id: 10000 + i, priority: 5, action: { type: "allowAllRequests" }, condition: { requestDomains: [h], resourceTypes: ["main_frame", "sub_frame"] } })) });
  } catch (e) { /* retried at the next start */ }
}
chrome.runtime.onInstalled.addListener(adsSync);
chrome.runtime.onStartup.addListener(adsSync);
chrome.storage.onChanged.addListener((c) => { if (c.adsOn || c.adAllow) adsSync(); });
chrome.runtime.onMessage.addListener((m, _s, reply) => { if (m && m.type === "adsync") { adsSync().then(() => reply(true)); return true; } });

// ---- Spotify Web Player: the tab is muted while an ad plays (and only if this code muted it)
const _spotMuted = new Set();
chrome.runtime.onMessage.addListener((m, sender) => {
  if (!m || m.type !== "spotifyad" || !sender.tab) return;
  const id = sender.tab.id;
  if (m.ad) {
    if (!sender.tab.mutedInfo || !sender.tab.mutedInfo.muted) { _spotMuted.add(id); chrome.tabs.update(id, { muted: true }).catch(() => {}); }
  } else if (_spotMuted.has(id)) { _spotMuted.delete(id); chrome.tabs.update(id, { muted: false }).catch(() => {}); }
});
chrome.tabs.onRemoved.addListener((id) => _spotMuted.delete(id));
