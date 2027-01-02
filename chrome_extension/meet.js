// EV Meet panel (Google Meet): live translated captions and a Math Solver, inside the meeting page.
// Live translation has two inputs. "What I hear" (default): after you pick "This tab" and tick "Also share tab audio" in Chrome's
// own share box, short pieces of the meeting's audio go to EV AI on THIS computer, which turns them into text with EV's free
// speech service and translates them; nothing is saved. "Meet's captions": only the caption TEXT Meet shows (turn on CC) is read.
(() => {
  if (window.__evMeet) return;
  window.__evMeet = true;

  const LANGS = ["English", "Tamil", "Hindi", "Malayalam", "Telugu", "Kannada", "Bengali", "Marathi", "Gujarati", "Punjabi", "Urdu",
    "French", "Spanish", "German", "Portuguese", "Italian", "Russian", "Arabic", "Japanese", "Korean", "Chinese (Simplified)",
    "Indonesian", "Turkish"];
  const SPEED = { fast: { settle: 900, gap: 900 }, normal: { settle: 1500, gap: 1800 }, slow: { settle: 2600, gap: 3200 } };
  const DEF = { open: false, tab: "tr", on: false, target: "English", source: "auto", size: 22, pos: "bottom",
    color: "#ffffff", speed: "normal", showOrig: true, showTrans: true, speak: false, voice: "", rate: 1, volume: 1, mathMode: "steps", fx: "mix", leaveFx: "snap", input: "audio" };
  let S = { ...DEF };
  const store = {
    load: () => new Promise((r) => { try { chrome.storage.local.get("evMeet", (v) => r((v && v.evMeet) || {})); } catch (e) { r({}); } }),
    save: () => { try { chrome.storage.local.set({ evMeet: S }); } catch (e) { /* page without storage */ } },
  };
  const call = (payload) => new Promise((resolve) => {
    try {
      chrome.runtime.sendMessage({ type: "ev_meet", payload }, (r) => {
        if (chrome.runtime.lastError || !r) return resolve({ error: "Couldn't reach EV AI. Is it running and paired?" });
        resolve(r);
      });
    } catch (e) { resolve({ error: "Couldn't reach EV AI. Is it running and paired?" }); }
  });

  // ------------------------------------------------------------------ the panel
  const host = document.createElement("div");
  host.id = "ev-meet-host";
  host.style.cssText = "all:initial;position:fixed;top:0;left:0;width:0;height:0;z-index:2147483647;";
  const root = host.attachShadow({ mode: "open" });
  root.innerHTML = `
  <style>
    * { box-sizing: border-box; }
    .pill { position: fixed; right: 0; top: 42%; background: #0d1c30; color: #4da3ff; border: 1px solid #1d4f86; border-right: 0;
      border-radius: 10px 0 0 10px; padding: 10px 8px; font: 700 12px "Segoe UI", system-ui, sans-serif; letter-spacing: 2px;
      cursor: pointer; writing-mode: vertical-rl; box-shadow: 0 4px 18px rgba(0,0,0,.45); }
    .pill:hover { background: #14304f; color: #fff; }
    .panel { position: fixed; right: 14px; top: 70px; width: 372px; max-height: calc(100vh - 100px); display: none; flex-direction: column;
      background: rgba(8, 14, 24, .96); color: #dcecff; border: 1px solid #1d4f86; border-radius: 14px; overflow: hidden;
      font: 13px/1.45 "Segoe UI", system-ui, sans-serif; box-shadow: 0 12px 44px rgba(0,0,0,.6); }
    .panel.open, .panel.closing { display: flex; transform-origin: 100% 0; }
    /* open / close effects: slide (simple), portal (a fiery ring opens), snap (it turns to dust), suit (it assembles with a scan) */
    .panel.open.in-slide { animation: evin .24s cubic-bezier(.2,.8,.3,1); }
    #fxc { position: fixed; left: 0; top: 0; width: 100vw; height: 100vh; pointer-events: none; z-index: 2147483646; display: none; }
    .panel.closing.out-snap, .panel.closing.out-portal, .panel.closing.out-suit { pointer-events: none; }
    .panel.closing.out-slide { animation: evout .2s ease-in forwards; pointer-events: none; }
    @keyframes evin { from { opacity: 0; transform: translateX(28px) scale(.92); } to { opacity: 1; transform: none; } }
    @keyframes evout { from { opacity: 1; transform: none; } to { opacity: 0; transform: translateX(28px) scale(.92); } }
    .panel::after { content: ""; position: absolute; left: 50%; top: 50%; width: 130%; aspect-ratio: 1; margin: -65% 0 0 -65%; border-radius: 50%; opacity: 0;
      border: 6px solid #ff9a2e; box-shadow: 0 0 30px 6px #ff8a1e, inset 0 0 30px 6px #ff8a1e; pointer-events: none; }
    .panel.open.in-portal { animation: portalin .75s cubic-bezier(.2,.7,.2,1); }
    .panel.open.in-portal::after { animation: ringin .75s ease-out; }
    @keyframes portalin { from { clip-path: circle(0% at 50% 50%); } to { clip-path: circle(90% at 50% 50%); } }
    @keyframes portalout { from { clip-path: circle(90% at 50% 50%); } to { clip-path: circle(0% at 50% 50%); } }
    @keyframes ringin { 0% { opacity: 1; transform: scale(.05) rotate(0); } 70% { opacity: 1; } 100% { opacity: 0; transform: scale(1.1) rotate(300deg); } }
    @keyframes ringout { 0% { opacity: 0; transform: scale(1.1) rotate(300deg); } 30% { opacity: 1; } 100% { opacity: 1; transform: scale(.05) rotate(0); } }
    .panel.open.in-snap { filter: url(#evdust); animation: snapin .9s ease-out; }
    @keyframes snapout { from { opacity: 1; transform: none; } 60% { opacity: .7; } to { opacity: 0; transform: translate(60px, -40px) rotate(4deg); } }
    @keyframes snapin { from { opacity: 0; transform: translate(60px, -40px) rotate(4deg); } 40% { opacity: .7; } to { opacity: 1; transform: none; } }
    .panel.open.in-suit { animation: suitin .8s cubic-bezier(.3,.6,.2,1); }
    @keyframes suitin { 0% { clip-path: inset(0 0 100% 0); box-shadow: 0 0 0 #4da3ff; filter: brightness(2.2); } 60% { filter: brightness(1.6); box-shadow: 0 0 60px 8px #4da3ff; }
      100% { clip-path: inset(0); filter: none; box-shadow: 0 12px 44px rgba(0,0,0,.6); } }
    @keyframes suitout { 0% { clip-path: inset(0); filter: brightness(1.6); box-shadow: 0 0 50px 6px #4da3ff; } 100% { clip-path: inset(100% 0 0 0); filter: brightness(2.4); box-shadow: 0 0 0 #4da3ff; } }
    .head { display: flex; align-items: center; gap: 8px; padding: 9px 12px; background: #0d1c30; cursor: move; user-select: none; }
    .head b { letter-spacing: 3px; color: #4da3ff; font-size: 13px; flex: 1; }
    .x { all: unset; cursor: pointer; color: #8fb8c8; padding: 0 6px; font-size: 16px; }
    .x:hover { color: #fff; }
    .tabs { display: flex; border-bottom: 1px solid #16324f; }
    .tab { all: unset; flex: 1; text-align: center; padding: 8px 4px; cursor: pointer; color: #8fb8c8; font-weight: 600; }
    .tab.on { color: #fff; border-bottom: 2px solid #4da3ff; background: #0b1a2e; }
    .body { padding: 12px; overflow: auto; display: none; flex-direction: column; gap: 9px; }
    .body.on { display: flex; }
    label { display: flex; align-items: center; gap: 8px; color: #b9d4ea; }
    label span.n { flex: 1; }
    select, input[type=text], textarea { background: #0b1626; color: #e6f1ff; border: 1px solid #1d4f86; border-radius: 7px; padding: 6px 8px; font: inherit; }
    textarea { width: 100%; min-height: 64px; resize: vertical; }
    input[type=range] { width: 120px; }
    button.b { all: unset; cursor: pointer; background: #0f2238; color: #cfe3f5; border: 1px solid #1d4f86; border-radius: 7px; padding: 6px 11px; }
    button.b:hover { background: #163457; border-color: #4da3ff; }
    button.b.pri { background: #1456a8; color: #fff; font-weight: 700; border-color: #4da3ff; }
    .note { color: #7fa3bb; font-size: 12px; }
    .warn { color: #ffb020; }
    .bad { color: #ff7b7b; }
    .ok { color: #43d17a; }
    .row { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
    .hist { display: flex; flex-direction: column; gap: 7px; max-height: 210px; overflow: auto; border-top: 1px solid #16324f; padding-top: 8px; }
    .it { border-left: 3px solid #1d4f86; padding-left: 8px; }
    .it.unc { border-color: #ffb020; }
    .meta { color: #7fa3bb; font-size: 11px; }
    .orig { color: #9bb7cc; }
    .tr { color: #fff; font-weight: 600; }
    .ans { font-size: 17px; font-weight: 700; color: #43d17a; }
    .st b { color: #4da3ff; }
    .mono { font-family: "Cambria Math", Consolas, monospace; font-size: 14px; margin-left: 10px; color: #fff; }
    .why { color: #8fb8c8; margin-left: 10px; }
    details summary { cursor: pointer; color: #4da3ff; }
  </style>
  <canvas id="fxc"></canvas>
  <svg width="0" height="0" style="position:absolute"><filter id="evdust" x="-30%" y="-30%" width="160%" height="160%"><feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="7" result="n"/><feDisplacementMap id="dmap" in="SourceGraphic" in2="n" scale="0"/></filter></svg>
  <button class="pill" id="pill" title="EV Meet: translate captions, solve maths">EV MEET</button>
  <div class="panel" id="panel">
    <div class="head" id="head"><b>EV MEET</b><button class="x" id="min" title="Hide">–</button></div>
    <div class="tabs"><button class="tab on" id="t_tr">Translator</button><button class="tab" id="t_ma">Math Solver</button><button class="tab" id="t_fx">Exiting visuals</button></div>

    <div class="body on" id="b_tr">
      <label><span class="n">Translate into</span><select id="target"></select></label>
      <label><span class="n">Spoken language</span><select id="source"></select></label>
      <label><span class="n">Translate from</span><select id="input"><option value="audio">What I hear (listens to the meeting)</option><option value="captions">Meet's captions (CC)</option></select></label>
      <label><span class="n"><b>Live translation</b></span><input type="checkbox" id="on"></label>
      <div class="note" id="status">Switch Live translation on. Chrome will ask to share this tab: choose "This tab" and tick "Also share tab audio".</div>
      <div class="note" id="privnote">Listening: short pieces of the meeting's audio go to EV on this computer and on to EV's speech service to become text. Nothing is saved. Other people in the meeting are not told, so follow your meeting's rules about this.</div>
      <details><summary>Caption and voice settings</summary>
        <div class="body on" style="padding:8px 0 0">
          <label><span class="n">Caption size</span><input type="range" id="size" min="14" max="40"></label>
          <label><span class="n">Caption position</span><select id="pos"><option value="bottom">Bottom</option><option value="top">Top</option></select></label>
          <label><span class="n">Text colour</span><input type="color" id="color"></label>
          <label><span class="n">Translation speed</span><select id="speed"><option value="fast">Fast</option><option value="normal">Normal</option><option value="slow">Careful</option></select></label>
          <label><span class="n">Show original text</span><input type="checkbox" id="showOrig"></label>
          <label><span class="n">Show translated text</span><input type="checkbox" id="showTrans"></label>
          <label><span class="n">EV voice reads the translation</span><input type="checkbox" id="speak"></label>
          <label><span class="n">Voice</span><select id="voice"></select></label>
          <label><span class="n">Voice speed</span><input type="range" id="rate" min="0.6" max="1.6" step="0.1"></label>
          <label><span class="n">Voice volume</span><input type="range" id="volume" min="0" max="1" step="0.1"></label>
        </div>
      </details>
      <div class="row"><input type="text" id="manual" placeholder="Or type / paste a line to translate" style="flex:1;min-width:0"><button class="b" id="manualGo">Translate</button></div>
      <div class="row"><b>History</b><span class="meta" id="count"></span><span style="flex:1"></span><button class="b" id="copyAll">Copy</button><button class="b" id="clear">Clear</button></div>
      <div class="hist" id="hist"></div>
    </div>

    <div class="body" id="b_fx">
      <div class="note">What happens on screen when you leave, and when this panel opens and closes.</div>
      <label><span class="n">When I leave the meeting</span><select id="leavefx"><option value="snap">Snap: I turn to dust</option><option value="portal">Portal: I step through</option><option value="suit">Suit up: nano armour, I fly away</option><option value="off">Nothing</option></select></label>
      <div class="row"><button class="b" id="try_snap">Try Snap</button><button class="b" id="try_portal">Try Portal</button><button class="b" id="try_suit">Try Suit</button></div>
      <div class="note" id="fxnote">"Try" plays the effect on your own video tile (or the middle of the screen) without leaving the meeting.</div>
      <label><span class="n">Panel open / close effect</span><select id="fx"><option value="mix">Portal in, Snap out</option><option value="portal">Portal</option><option value="snap">Snap (dust)</option><option value="suit">Suit up</option><option value="simple">Simple slide</option></select></label>
    </div>

    <div class="body" id="b_ma">
      <textarea id="q" placeholder="Type or paste a maths question, e.g.  3x + 7 = 22"></textarea>
      <div class="row">
        <select id="mathMode"><option value="steps">Step-by-step</option><option value="learn">Learn</option><option value="quick">Quick</option><option value="formula">Formula</option></select>
        <button class="b" id="useSel">Use selected text</button>
        <span style="flex:1"></span><button class="b pri" id="solve">SOLVE</button>
      </div>
      <div class="note" id="mstatus">The answer is worked out by EV on this computer and checked where possible.</div>
      <div id="mout"></div>
      <div class="row" id="mact" style="display:none"><button class="b" id="mcopy">Copy</button><button class="b" id="mspeak">Read aloud</button></div>
    </div>
  </div>
  <div id="cap" style="position:fixed;left:50%;transform:translateX(-50%);max-width:72vw;display:none;text-align:center;
    background:rgba(0,0,0,.74);padding:8px 16px;border-radius:10px;font-family:'Segoe UI',system-ui,sans-serif;pointer-events:none"></div>`;
  (document.body || document.documentElement).appendChild(host);
  const $ = (id) => root.getElementById(id);

  // ------------------------------------------------------------------ state <-> controls
  let voices = [];
  function fillVoices() {
    try { voices = speechSynthesis.getVoices(); } catch (e) { voices = []; }
    const sel = $("voice"); sel.textContent = "";
    const d = document.createElement("option"); d.value = ""; d.textContent = "Default voice"; sel.appendChild(d);
    voices.forEach((v) => { const o = document.createElement("option"); o.value = v.name; o.textContent = `${v.name} (${v.lang})`; sel.appendChild(o); });
    sel.value = S.voice;
  }
  function fillLangs() {
    for (const id of ["target", "source"]) {
      const sel = $(id); sel.textContent = "";
      if (id === "source") { const a = document.createElement("option"); a.value = "auto"; a.textContent = "Detect automatically"; sel.appendChild(a); }
      LANGS.forEach((l) => { const o = document.createElement("option"); o.value = l; o.textContent = l; sel.appendChild(o); });
    }
  }

  // ---- full-screen exit effects (drawn on a canvas over the whole page) -------------------------------------------------
  let fxRaf = 0, fxTimer = 0, fxEl = null, fxSaved = null;
  const rnd = (a, b) => a + Math.random() * (b - a);
  function fxCancel() {
    cancelAnimationFrame(fxRaf); clearTimeout(fxTimer); fxRaf = 0;
    const c = $("fxc"); if (c) c.style.display = "none";
    const own = $("panel"); if (own) { own.style.transform = ""; own.style.opacity = ""; own.style.visibility = ""; own.style.transformOrigin = ""; }
    if (fxEl) {                                                // the page's own element (the video tile): put back exactly what it had
      if (fxSaved === null) fxEl.removeAttribute("style"); else fxEl.setAttribute("style", fxSaved);
      fxEl = null;
    }
  }
  function fxRun(ms, frame, done) {                            // calls frame(ctx, seconds) every animation frame for ms milliseconds
    const c = $("fxc"); c.width = innerWidth; c.height = innerHeight; c.style.display = "block";
    const g = c.getContext("2d"); const t0 = performance.now();
    const step = (now) => {
      const t = (now - t0) / 1000;
      g.clearRect(0, 0, c.width, c.height);
      frame(g, t);
      if (t * 1000 < ms) fxRaf = requestAnimationFrame(step); else { fxCancel(); done && done(); }
    };
    fxRaf = requestAnimationFrame(step);
  }
  function rasterize(el, rect) {                               // a picture of the panel, so it can crumble into its own pixels
    return new Promise((resolve) => {
      let finished = false; const fin = (v) => { if (!finished) { finished = true; resolve(v); } };
      setTimeout(() => fin(null), 450);
      try {
        const w = Math.ceil(rect.width), h = Math.ceil(rect.height);
        const clone = el.cloneNode(true);
        clone.setAttribute("style", `position:static;display:flex;width:${w}px;height:${h}px;max-height:none;animation:none;transform:none;filter:none;clip-path:none;opacity:1;`);
        const css = root.querySelector("style").textContent;
        const xml = new XMLSerializer().serializeToString(clone);
        const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}"><foreignObject width="100%" height="100%"><div xmlns="http://www.w3.org/1999/xhtml"><style>${css}</style>${xml}</div></foreignObject></svg>`;
        const img = new Image();
        img.onload = () => {
          try { const cv = document.createElement("canvas"); cv.width = w; cv.height = h; const g = cv.getContext("2d"); g.drawImage(img, 0, 0); fin({ data: g.getImageData(0, 0, w, h).data, w, h }); }
          catch { fin(null); }
        };
        img.onerror = () => fin(null);
        img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
      } catch { fin(null); }
    });
  }
  const FX_MS = { snap: 2500, portal: 1800, suit: 2250 };

  async function exitSnap(pn, r, given) {                      // "I don't feel so good": the panel turns to dust, left to right
    const pic = given !== undefined ? given : await rasterize(pn, r);
    const P = []; const step = 3;
    const pal = ["#0b1322", "#15233d", "#4da3ff", "#ffffff", "#2b3b5c", "#7fc4ff"];
    for (let y = 0; y < r.height; y += step) for (let x = 0; x < r.width; x += step) {
      let css;
      if (pic) { const i = (Math.floor(y) * pic.w + Math.floor(x)) * 4; if (pic.data[i + 3] < 40) continue; css = `rgb(${pic.data[i]},${pic.data[i + 1]},${pic.data[i + 2]})`; }
      else css = pal[(Math.random() * pal.length) | 0];
      P.push({ x: r.left + x, y: r.top + y, css, d: (x / r.width) * 1.0 + (y / r.height) * 0.25 + Math.random() * 0.3,
        vx: rnd(50, 230), vy: rnd(-200, -20), life: rnd(0.8, 1.5), ph: rnd(0, 6.3), s: rnd(2.2, 3.6) });
    }
    let first = true;
    fxRun(FX_MS.snap, (g, t) => {
      for (const p of P) {
        const dt = t - p.d;
        if (dt <= 0) { g.globalAlpha = 1; g.fillStyle = p.css; g.fillRect(p.x, p.y, step, step); continue; }   // not yet touched
        if (dt > p.life) continue;
        const k = dt / p.life;
        g.globalAlpha = (1 - k) * (1 - k);
        g.fillStyle = p.css;
        const x = p.x + p.vx * dt * (0.6 + k) + Math.sin(dt * 4 + p.ph) * 10 * k, y = p.y + p.vy * dt - 40 * dt * dt * 0.3;
        const sz = p.s * (1 - k * 0.6);
        g.fillRect(x, y, sz, sz);
      }
      g.globalAlpha = 1;
      if (first) { first = false; pn.style.visibility = "hidden"; }
    });
  }

  function exitPortal(pn, r) {                                 // a ring of orange sparks opens, the target is pulled through, the ring closes
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2, R0 = Math.min(Math.max(r.width, r.height) * 0.5, 300);
    const N = 520, sparks = [];
    for (let i = 0; i < N; i++) {
      const out = Math.pow(Math.random(), 1.8);                 // most sparks hug the rim, a few fly far out
      sparks.push({ a: rnd(0, 6.283), w: rnd(1.6, 3.4), off: -6 + out * R0 * 0.55, drift: rnd(0, 26) * out, len: rnd(0.12, 0.7) * (1 - out * 0.5),
        th: rnd(0.6, 2.1) * (1 - out * 0.5), hot: 1 - out });
    }
    const ease = (k) => 1 - Math.pow(1 - k, 3);
    const tint = (hot, al) => hot > 0.8 ? `rgba(255,${235 - (1 - hot) * 200 | 0},${170 - (1 - hot) * 400 | 0},${al})` : `rgba(255,${(150 + hot * 90) | 0},${(20 + hot * 40) | 0},${al})`;
    pn.style.transformOrigin = "50% 50%";
    fxRun(FX_MS.portal, (g, t) => {
      const open = Math.min(1, t / 0.55), close = t > 1.25 ? Math.min(1, (t - 1.25) / 0.5) : 0;
      const R = R0 * ease(open) * (1 - close * close);
      const fade = 1 - close;
      const k = Math.max(0, Math.min(1, (t - 0.5) / 0.75));   // pulled in between 0.5 s and 1.25 s
      pn.style.transform = `scale(${1 - 0.98 * k * k}) rotate(${k * k * 240}deg)`;
      pn.style.opacity = String(1 - Math.max(0, k - 0.7) / 0.3);
      if (R > 2) {
        g.globalCompositeOperation = "lighter";
        const halo = g.createRadialGradient(cx, cy, R * 0.85, cx, cy, R * 1.5);                    // the warm glow around the ring
        halo.addColorStop(0, `rgba(255,120,20,${0.45 * fade})`); halo.addColorStop(1, "rgba(255,70,0,0)");
        g.fillStyle = halo; g.beginPath(); g.arc(cx, cy, R * 1.5, 0, 6.283); g.fill();
        g.lineCap = "round";
        for (const s of sparks) {
          const rr = R + s.off + s.drift * t, a = s.a + s.w * t;
          if (rr < R * 0.82) continue;
          const sw = 3;                                          // a curved trail, brighter at its head
          for (let j = 0; j < sw; j++) {
            const a1 = a - s.len * (j + 1) / sw, a0 = a - s.len * j / sw;
            g.strokeStyle = tint(s.hot, fade * (1 - j / sw) * 0.95); g.lineWidth = s.th * (1 - j * 0.25);
            g.beginPath(); g.arc(cx, cy, rr, a1, a0); g.stroke();
          }
        }
        const rim = g.createRadialGradient(cx, cy, R * 0.93, cx, cy, R * 1.04);                    // the bright inner rim
        rim.addColorStop(0, "rgba(255,200,90,0)"); rim.addColorStop(0.5, `rgba(255,235,190,${0.55 * fade})`); rim.addColorStop(1, "rgba(255,120,20,0)");
        g.fillStyle = rim; g.beginPath(); g.arc(cx, cy, R * 1.04, 0, 6.283); g.fill();
        g.globalCompositeOperation = "source-over";
        g.fillStyle = `rgba(2,1,0,${(0.3 + 0.5 * k) * fade * Math.min(1, t / 0.4)})`;                          // the dark hole in the middle
        g.beginPath(); g.arc(cx, cy, R * 0.9, 0, 6.283); g.fill();
      }
    });
  }

  function exitSuit(pn, r) {                                   // a touch on the chest, nano armour spreads over, and it flies away
    const cx = r.left + r.width / 2, cy = r.top + Math.min(r.height * 0.22, 160), diag = Math.hypot(r.width, r.height);
    const HEX = 24, cells = [];
    for (let row = 0, y = r.top; y < r.bottom + HEX; row++, y += HEX * 0.87)
      for (let x = r.left + (row % 2 ? HEX / 2 : 0); x < r.right + HEX; x += HEX) {
        const d = Math.hypot(x - cx, y - cy);
        cells.push({ x, y, at: 0.3 + (d / diag) * 0.9 + Math.random() * 0.12, gold: Math.random() < 0.35 });
      }
    const flames = [];
    const hex = (g, x, y, s) => { g.beginPath(); for (let i = 0; i < 6; i++) { const a = Math.PI / 3 * i + Math.PI / 6; g.lineTo(x + Math.cos(a) * s, y + Math.sin(a) * s); } g.closePath(); };
    pn.style.transformOrigin = "50% 50%";
    fxRun(FX_MS.suit, (g, t) => {
      const fly = Math.max(0, (t - 1.35) / 0.85);
      const off = -(fly * fly) * (innerHeight + r.bottom + 300);
      pn.style.transform = `translateY(${off}px)`;          // straight up, so the armour and the panel stay together
      // 1. the chest lights up
      if (t < 1.4) {
        const pulse = 1 + Math.sin(t * 22) * 0.12, rad = Math.min(1, t / 0.4) * 46 * pulse;
        const gr = g.createRadialGradient(cx, cy, 0, cx, cy, rad * 2.2);
        gr.addColorStop(0, "rgba(255,255,255,0.95)"); gr.addColorStop(0.25, "rgba(120,210,255,0.9)"); gr.addColorStop(1, "rgba(60,140,255,0)");
        g.fillStyle = gr; g.beginPath(); g.arc(cx, cy, rad * 2.2, 0, 6.283); g.fill();
      }
      // 2. the nano plates spread out from the chest, and move with the panel when it flies
      g.save(); g.beginPath(); g.rect(r.left, r.top + off, r.width, r.height); g.translate(0, 0); g.clip();
      g.translate(0, off);
      for (const c of cells) {
        const k = Math.min(1, (t - c.at) / 0.16); if (k <= 0) continue;
        const s = HEX * 0.56 * (0.4 + 0.6 * k);
        hex(g, c.x, c.y, s);
        const gr = g.createLinearGradient(c.x - s, c.y - s, c.x + s, c.y + s);
        if (c.gold) { gr.addColorStop(0, "#ffe27a"); gr.addColorStop(1, "#b8860b"); } else { gr.addColorStop(0, "#e23b3b"); gr.addColorStop(1, "#7a0f16"); }
        g.globalAlpha = 0.92 * k; g.fillStyle = gr; g.fill();
        g.globalAlpha = 0.9 * k; g.strokeStyle = "#7fe3ff"; g.lineWidth = 1; g.stroke();
      }
      g.restore(); g.globalAlpha = 1;
      // 3. thrust flames under the panel while it flies
      if (fly > 0) for (let i = 0; i < 14; i++)
        flames.push({ x: r.left + r.width * rnd(0.3, 0.7), y: r.bottom + off, vx: rnd(-40, 40), vy: rnd(120, 420), l: rnd(0.25, 0.6), b: t, c: ["#ffffff", "#9fe3ff", "#ffb347"][(Math.random() * 3) | 0] });
      for (let i = flames.length - 1; i >= 0; i--) {
        const f = flames[i], dt = t - f.b; if (dt > f.l) { flames.splice(i, 1); continue; }
        g.globalAlpha = 1 - dt / f.l; g.fillStyle = f.c; const sz = 6 * (1 - dt / f.l) + 1;
        g.fillRect(f.x + f.vx * dt, f.y + f.vy * dt, sz, sz);
      }
      g.globalAlpha = 1;
      pn.style.opacity = fly > 0.8 ? String(Math.max(0, 1 - (fly - 0.8) / 0.2)) : "1";
    });
  }

  // ---- leaving the meeting: the person (their own video tile) turns to dust, steps through a portal, or flies away ---------
  function visible(v) { const r = v.getBoundingClientRect(); return r.width > 40 && r.height > 40 && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth && getComputedStyle(v).visibility !== "hidden"; }
  function selfVideo() {
    const vs = [...document.querySelectorAll("video")].filter(visible);
    const mirrored = (v) => { const m = /matrix\(([-\d.]+)/.exec(getComputedStyle(v).transform || ""); return !!m && Number(m[1]) < 0; };
    return vs.find((v) => v.closest("[data-self-name]")) || vs.find(mirrored) || null;
  }
  function snapshotVideo(v, r) {                               // the camera picture, so it can crumble into its own pixels
    try {
      const w = Math.ceil(r.width), h = Math.ceil(r.height), cv = document.createElement("canvas"); cv.width = w; cv.height = h;
      const g = cv.getContext("2d"), m = /matrix\(([-\d.]+)/.exec(getComputedStyle(v).transform || "");
      if (m && Number(m[1]) < 0) { g.translate(w, 0); g.scale(-1, 1); }
      g.drawImage(v, 0, 0, w, h);
      return { data: g.getImageData(0, 0, w, h).data, w, h };
    } catch { return null; }
  }
  let leaving = false;
  function playLeave(kind, done) {                             // the effect on your own video tile (or the middle of the screen)
    const v = selfVideo();
    const r = (v || document.body).getBoundingClientRect();
    const box = v ? r : { left: innerWidth * 0.3, top: innerHeight * 0.2, width: innerWidth * 0.4, height: innerHeight * 0.6, right: innerWidth * 0.7, bottom: innerHeight * 0.8 };
    fxCancel();
    const el = v || document.createElement("div"); fxEl = el; fxSaved = el.getAttribute("style");
    if (kind === "snap") exitSnap(el, box, v ? snapshotVideo(v, r) : null); else if (kind === "portal") exitPortal(el, box); else exitSuit(el, box);
    setTimeout(() => { fxCancel(); done && done(); }, FX_MS[kind] + 80);
  }
  for (const k of ["snap", "portal", "suit"]) $("try_" + k).onclick = () => { if (!leaving) playLeave(k); };
  document.addEventListener("click", (ev) => {
    if (leaving || !ev.isTrusted) return;
    const b = ev.target.closest && ev.target.closest("button, [role=button]");
    if (!b || !/leave (call|meeting)|hang up|end call/i.test((b.getAttribute("aria-label") || "") + " " + (b.getAttribute("data-tooltip") || ""))) return;
    const kind = S.leaveFx;
    if (!FX_MS[kind]) return;                                  // "Nothing": leave at once
    ev.preventDefault(); ev.stopImmediatePropagation();
    leaving = true;
    playLeave(kind, () => { b.click(); setTimeout(() => { leaving = false; }, 1500); });
  }, true);

  function playExit(kind) {
    fxCancel();
    const pn = $("panel"), r = pn.getBoundingClientRect();
    if (!r.width) return;
    if (kind === "snap") exitSnap(pn, r); else if (kind === "portal") exitPortal(pn, r); else exitSuit(pn, r);
  }

  let dustRaf = 0;
  function dust(from, to, ms) {                                // moves the dust filter's strength from one value to another
    const m = $("dmap");
    if (!m) return;
    cancelAnimationFrame(dustRaf);
    const t0 = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - t0) / ms);
      m.setAttribute("scale", String(from + (to - from) * k));
      if (k < 1) dustRaf = requestAnimationFrame(step);
    };
    dustRaf = requestAnimationFrame(step);
  }
  function syncControls() {
    $("target").value = S.target; $("source").value = S.source; $("on").checked = S.on;
    for (const k of ["size", "color", "rate", "volume", "pos", "speed", "fx", "input"]) $(k).value = S[k];
    $("privnote").style.display = S.input === "audio" ? "" : "none";
    $("leavefx").value = S.leaveFx;
    for (const k of ["showOrig", "showTrans", "speak"]) $(k).checked = S[k];
    $("mathMode").value = S.mathMode;
    const pn = $("panel");
    const FX = { mix: ["portal", "snap"], portal: ["portal", "portal"], snap: ["snap", "snap"], suit: ["suit", "suit"], simple: ["slide", "slide"] };
    const OUT_MS = { slide: 230, portal: FX_MS.portal + 60, snap: FX_MS.snap + 60, suit: FX_MS.suit + 60 };
    const [fxIn, fxOut] = FX[S.fx] || FX.mix;
    const isOpen = pn.classList.contains("open");
    if (S.open && !isOpen) {
      fxCancel();
      pn.className = "panel open in-" + fxIn;
      if (fxIn === "snap") dust(320, 0, 900);                 // the dust comes together
    } else if (!S.open && isOpen) {                            // closing: play the exit first, then hide
      pn.className = "panel closing out-" + fxOut;
      if (fxOut !== "slide") playExit(fxOut);                  // the full-screen show
      setTimeout(() => { if (pn.classList.contains("closing")) { pn.className = "panel"; fxCancel(); } }, OUT_MS[fxOut] || 230);
    }
    for (const t of ["tr", "ma", "fx"]) { $("t_" + t).classList.toggle("on", S.tab === t); $("b_" + t).classList.toggle("on", S.tab === t); }
    const cap = $("cap");
    cap.style[S.pos === "top" ? "top" : "bottom"] = S.pos === "top" ? "70px" : "120px";
    cap.style[S.pos === "top" ? "bottom" : "top"] = "auto";
    cap.style.fontSize = S.size + "px"; cap.style.color = S.color;
  }
  function change() { syncControls(); store.save(); }
  const bind = (id, key, num) => $(id).addEventListener("input", () => {
    const el = $(id); S[key] = el.type === "checkbox" ? el.checked : (num ? Number(el.value) : el.value);
    if (key === "on") { S.on ? startWatching() : stopWatching(); }
    if (key === "input" && S.on) startWatching();
    change();
  });
  for (const [id, key, num] of [["target", "target"], ["source", "source"], ["on", "on"], ["size", "size", 1], ["pos", "pos"],
    ["color", "color"], ["speed", "speed"], ["showOrig", "showOrig"], ["showTrans", "showTrans"], ["speak", "speak"], ["voice", "voice"],
    ["rate", "rate", 1], ["volume", "volume", 1], ["mathMode", "mathMode"], ["fx", "fx"], ["leavefx", "leaveFx"], ["input", "input"]]) bind(id, key, num);
  $("pill").onclick = () => { S.open = !S.open; change(); };
  $("min").onclick = () => { S.open = false; change(); };
  $("t_tr").onclick = () => { S.tab = "tr"; change(); };
  $("t_ma").onclick = () => { S.tab = "ma"; change(); };
  $("t_fx").onclick = () => { S.tab = "fx"; change(); };

  // drag the panel by its header
  (() => {
    const head = $("head"), panel = $("panel"); let dx = 0, dy = 0, drag = false;
    head.addEventListener("mousedown", (e) => { if (e.target.tagName === "BUTTON") return; drag = true; const r = panel.getBoundingClientRect(); dx = e.clientX - r.left; dy = e.clientY - r.top; e.preventDefault(); });
    window.addEventListener("mousemove", (e) => { if (!drag) return; panel.style.left = Math.max(0, e.clientX - dx) + "px"; panel.style.top = Math.max(0, e.clientY - dy) + "px"; panel.style.right = "auto"; });
    window.addEventListener("mouseup", () => { drag = false; });
  })();

  // ------------------------------------------------------------------ translator
  const history = [];
  let inflight = false, lastSend = 0, hideTimer = null, gen = 0, errorUntil = 0;
  const queue = [];
  const setStatus = (t, cls) => { const s = $("status"); s.textContent = t; s.className = "note " + (cls || ""); };

  function render() {
    const h = $("hist"); h.textContent = "";
    history.slice(-60).reverse().forEach((it) => {
      const d = document.createElement("div"); d.className = "it" + (it.uncertain ? " unc" : "");
      const m = document.createElement("div"); m.className = "meta";
      m.textContent = `${it.time}${it.speaker ? " · " + it.speaker : ""}${it.lang ? " · " + it.lang : ""}${it.uncertain ? " · ⚠ uncertain translation" : ""}`;
      const o = document.createElement("div"); o.className = "orig"; o.textContent = it.original;
      const t = document.createElement("div"); t.className = "tr"; t.textContent = it.translation;
      d.append(m, o, t); h.appendChild(d);
    });
    $("count").textContent = history.length ? `(${history.length})` : "";
  }

  function showCaption(it) {
    const cap = $("cap"); cap.textContent = "";
    if (S.showOrig) { const o = document.createElement("div"); o.textContent = (it.speaker ? it.speaker + ": " : "") + it.original; o.style.cssText = "opacity:.7;font-size:.72em;margin-bottom:3px"; cap.appendChild(o); }
    if (S.showTrans) { const t = document.createElement("div"); t.textContent = it.translation + (it.uncertain ? "  ⚠" : ""); t.style.fontWeight = "600"; cap.appendChild(t); }
    cap.style.display = cap.childNodes.length ? "block" : "none";
    clearTimeout(hideTimer); hideTimer = setTimeout(() => { cap.style.display = "none"; }, 9000);
  }

  function speakText(text, lang) {
    try {
      const u = new SpeechSynthesisUtterance(text);
      const v = voices.find((x) => x.name === S.voice); if (v) { u.voice = v; u.lang = v.lang; }
      u.rate = S.rate; u.volume = S.volume; speechSynthesis.speak(u);
    } catch (e) { /* no speech on this page */ }
  }

  async function translateLine(speaker, text, manual) {
    const myGen = gen;
    const r = await call({ kind: "translate", text, target: S.target, source: S.source });
    if (!manual && myGen !== gen) return null;          // it was switched off while this was being translated: drop it
    if (r.error) { setStatus(r.error, "bad"); errorUntil = Date.now() + 8000; return null; }
    const sameLang = r.lang && r.lang.toLowerCase().startsWith(S.target.toLowerCase().split(" ")[0]);
    const it = { time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }), speaker, original: text,
      translation: r.translation, lang: r.lang || "", uncertain: !!r.uncertain };
    history.push(it); if (history.length > 200) history.shift();
    render();
    if (!sameLang || manual) { showCaption(it); if (S.speak) speakText(it.translation, S.target); }
    if (Date.now() >= errorUntil) setStatus(S.on ? "Translating live…" : "Done.", "ok");
    return it;
  }

  async function pump() {
    if (inflight || !queue.length) return;
    inflight = true;
    try {
      const wait = Math.max(0, lastSend + SPEED[S.speed].gap - Date.now());
      if (wait) await new Promise((r) => setTimeout(r, wait));
      if (!queue.length) return;                         // switched off while waiting
      // merge everything that piled up from the same speaker into one request
      const first = queue.shift(); let text = first.text;
      while (queue.length && queue[0].speaker === first.speaker && (text + queue[0].text).length < 700) text += " " + queue.shift().text;
      lastSend = Date.now();
      await translateLine(first.speaker, text, false);
    } finally { inflight = false; }
    if (queue.length) pump();
  }

  // Meet's own caption area: find the region, and for each caption block read who is speaking and what was said.
  function findRegion() {
    return document.querySelector('[role="region"][aria-label*="aption" i]') || document.querySelector('[aria-label*="aptions" i][role="region"], [jsname][aria-label*="aption" i]');
  }
  function leaves(el) {
    const out = [];
    const walk = (n) => {
      if (n.nodeType === 3) { const t = n.textContent.replace(/\s+/g, " ").trim(); if (t) out.push(t); return; }
      if (n.nodeType !== 1 || /^(STYLE|SCRIPT|BUTTON|SVG|IMG)$/i.test(n.tagName)) return;
      for (const c of n.childNodes) walk(c);
    };
    walk(el); return out;
  }
  function readBlocks(region) {
    // Each caption block has the speaker's picture, their name and the words. Find the block by climbing up from each picture until
    // the element holds both a name and some text. Without pictures, fall back to the repeated children of the region.
    const els = [];
    for (const img of region.querySelectorAll("img")) {
      let el = img.parentElement;
      while (el && el !== region && leaves(el).length < 2) el = el.parentElement;
      if (el && el !== region && !els.includes(el)) els.push(el);
    }
    if (!els.length) {
      let container = region;
      while (container.children.length === 1 && container.children[0].children.length) container = container.children[0];
      els.push(...container.children);
    }
    const blocks = [];
    for (const b of els) {
      const l = leaves(b);
      if (!l.length) continue;
      let speaker = "", text;
      if (l.length >= 2 && l[0].length <= 40) { speaker = l[0]; text = l.slice(1).join(" "); } else text = l.join(" ");
      if (text.trim().length) blocks.push({ el: b, speaker, text: text.trim() });
    }
    return blocks;
  }

  const seen = new WeakMap();
  let timer = null;
  function scan() {
    const region = findRegion();
    if (!region) { setStatus("I can't see Meet's captions. Turn them on with the CC button at the bottom of the meeting.", "warn"); return; }
    const now = Date.now();
    for (const b of readBlocks(region)) {
      let st = seen.get(b.el);
      if (!st) { st = { text: "", changed: now, sent: "" }; seen.set(b.el, st); }
      if (st.text !== b.text) { st.text = b.text; st.changed = now; continue; }
      if (now - st.changed >= SPEED[S.speed].settle && st.sent !== st.text) {
        let fresh;
        if (st.text.startsWith(st.sent)) fresh = st.text.slice(st.sent.length).trim();
        else {                                           // Meet corrected earlier words: send only what comes after the part that still matches
          let i = 0; while (i < st.sent.length && i < st.text.length && st.sent[i] === st.text[i]) i++;
          fresh = i >= st.sent.length * 0.5 ? st.text.slice(i).trim() : st.text;
        }
        st.sent = st.text;
        if (fresh.length >= 2) { queue.push({ speaker: b.speaker, text: fresh }); }
      }
    }
    if (Date.now() >= errorUntil) setStatus("Translating live…", "ok");
    pump();
  }
  // ---- "What I hear": the meeting tab's own audio, cut into short pieces at pauses, each turned into text and translated
  const L = { stream: null, ctx: null, rec: null, iv: 0, q: [], busy: false, gen: 0 };
  const b64 = (blob) => new Promise((res) => { const f = new FileReader(); f.onloadend = () => res(String(f.result).split(",")[1] || ""); f.onerror = () => res(""); f.readAsDataURL(blob); });
  function stopListening() {
    L.gen++; clearInterval(L.iv); L.iv = 0; L.q.length = 0;
    try { if (L.rec && L.rec.state !== "inactive") { L.rec.ondataavailable = null; L.rec.onstop = null; L.rec.stop(); } } catch (e) { /* done */ }
    L.rec = null;
    try { if (L.stream) L.stream.getTracks().forEach((t) => { t.onended = null; t.stop(); }); } catch (e) { /* done */ }
    L.stream = null;
    try { if (L.ctx) L.ctx.close(); } catch (e) { /* done */ }
    L.ctx = null;
  }
  async function startListening() {
    const myGen = gen; const lg = ++L.gen;
    setStatus("Chrome will ask to share this tab. Choose \"This tab\" and tick \"Also share tab audio\".");
    let st;
    try {
      st = await navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 1 }, audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
        preferCurrentTab: true, selfBrowserSurface: "include", systemAudio: "include", surfaceSwitching: "exclude" });
    } catch (e) {
      if (myGen !== gen) return;
      S.on = false; $("on").checked = false; store.save();
      setStatus("Live translation is off: the share box was closed. Switch it on again, or use Meet's captions.", "warn"); return;
    }
    if (myGen !== gen || lg !== L.gen) { st.getTracks().forEach((t) => t.stop()); return; }
    const at = st.getAudioTracks()[0];
    if (!at) {
      st.getTracks().forEach((t) => t.stop()); S.on = false; $("on").checked = false; store.save();
      setStatus("No audio was shared. Switch it on again and tick \"Also share tab audio\" (choose \"This tab\"), or use Meet's captions.", "warn"); return;
    }
    L.stream = st;
    st.getVideoTracks().forEach((t) => { t.enabled = false; });
    at.onended = () => { if (lg === L.gen) { S.on = false; $("on").checked = false; store.save(); stopWatching(); setStatus("Sharing stopped, so live translation is off."); } };
    const only = new MediaStream([at]);
    const AC = window.AudioContext || window.webkitAudioContext;
    L.ctx = new AC(); try { L.ctx.resume(); } catch (e) { /* running already */ } const an = L.ctx.createAnalyser(); an.fftSize = 1024;
    L.ctx.createMediaStreamSource(only).connect(an);
    const buf = new Uint8Array(an.fftSize);
    const mime = ["audio/webm;codecs=opus", "audio/webm"].find((m) => window.MediaRecorder && MediaRecorder.isTypeSupported(m)) || "";
    let t0 = 0, voiced = 0, lastVoice = 0;
    const begin = () => {
      const chunks = [], heard = { n: 0 }; voiced = 0; t0 = performance.now(); lastVoice = t0; L.heard = heard;   // each piece has its own chunks and its own loudness count
      const rec = new MediaRecorder(only, mime ? { mimeType: mime } : undefined); L.rec = rec;
      rec.ondataavailable = (e) => { if (e.data && e.data.size) chunks.push(e.data); };
      rec.onstop = () => {
        const keep = heard.n >= 3 && lg === L.gen;               // at least ~0.3 s of real sound, and not switched off meanwhile
        const blob = new Blob(chunks, { type: (rec.mimeType || "audio/webm") });
        if (keep && blob.size > 1500) { L.q.push(blob); if (L.q.length > 4) L.q.shift(); drain(); }
      };
      rec.start();
    };
    const cut = () => { try { L.rec.stop(); } catch (e) { /* already stopped */ } if (lg === L.gen) begin(); };
    L.iv = setInterval(() => {
      if (lg !== L.gen) return;
      an.getByteTimeDomainData(buf);
      let sum = 0; for (let i = 0; i < buf.length; i++) { const v = (buf[i] - 128) / 128; sum += v * v; }
      const rms = Math.sqrt(sum / buf.length), now = performance.now();
      let speaking = false; try { speaking = speechSynthesis.speaking; } catch (e) { /* none */ }
      if (rms > 0.012 && !speaking) { voiced++; if (L.heard) L.heard.n++; lastVoice = now; }
      const len = now - t0;
      if ((len > 2500 && now - lastVoice > 450 && voiced) || len > 8000 || (!voiced && len > 4000)) cut();
    }, 100);
    begin();
    setStatus("Listening to the meeting…", "ok");
  }
  async function drain() {
    if (L.busy) return; L.busy = true; const lg = L.gen;
    try {
      while (L.q.length && lg === L.gen) {
        const blob = L.q.shift(); const myGen = gen;
        const audio = await b64(blob);
        if (!audio || lg !== L.gen) continue;
        const r = await call({ kind: "listen", audio, mime: blob.type, target: S.target, source: S.source });
        if (myGen !== gen || lg !== L.gen) return;                    // switched off meanwhile: drop it
        if (r.error) { setStatus(r.error, "bad"); errorUntil = Date.now() + 8000; continue; }
        if (!r.original) continue;                                   // silence or noise
        const sameLang = r.lang && r.lang.toLowerCase().startsWith(S.target.toLowerCase().split(" ")[0]);
        const it = { time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }), speaker: "", original: r.original,
          translation: r.translation, lang: r.lang || "", uncertain: !!r.uncertain };
        history.push(it); if (history.length > 200) history.shift(); render();
        if (!sameLang) { showCaption(it); if (S.speak) speakText(it.translation, S.target); }
        if (Date.now() >= errorUntil) setStatus("Listening to the meeting…", "ok");
      }
    } finally { L.busy = false; }
  }

  function startWatching() {
    stopWatching(); S.on = true; $("on").checked = true;
    if (S.input === "audio") { startListening(); return; }
    setStatus("Looking for Meet's captions…"); timer = setInterval(scan, 600); scan();
  }
  function stopWatching() { gen++; stopListening(); if (timer) clearInterval(timer); timer = null; queue.length = 0; try { speechSynthesis.cancel(); } catch (e) { /* none */ } $("cap").style.display = "none"; setStatus("Live translation is off."); }

  $("manualGo").onclick = async () => { const v = $("manual").value.trim(); if (!v) return; setStatus("Translating…"); await translateLine("", v, true); $("manual").value = ""; };
  $("manual").addEventListener("keydown", (e) => { if (e.key === "Enter") $("manualGo").click(); });
  $("clear").onclick = () => { history.length = 0; render(); };
  $("copyAll").onclick = () => {
    const t = history.map((i) => `[${i.time}]${i.speaker ? " " + i.speaker : ""} (${i.lang || "?"})\n${i.original}\n→ ${i.translation}${i.uncertain ? "  (uncertain)" : ""}`).join("\n\n");
    navigator.clipboard && navigator.clipboard.writeText(t).then(() => setStatus("History copied.", "ok"), () => setStatus("Couldn't copy.", "bad"));
  };

  // ------------------------------------------------------------------ maths
  let lastMath = null;
  $("useSel").onclick = () => { const t = String(getSelection()).trim(); if (t) $("q").value = t; else $("mstatus").textContent = "Select the question on the page first (drag over it), then press this."; };
  $("solve").onclick = async () => {
    const q = $("q").value.trim(); if (!q) { $("mstatus").textContent = "Type a question first."; return; }
    $("mstatus").textContent = "Working it out…"; $("solve").disabled = true;
    const r = await call({ kind: "math", question: q, mode: S.mathMode });
    $("solve").disabled = false;
    const out = $("mout"); out.textContent = "";
    if (r.error) { $("mstatus").textContent = r.error; $("mact").style.display = "none"; return; }
    lastMath = r;
    $("mstatus").textContent = r.method === "solver" ? (r.verified ? "Checked by the solver ✓" : "Solved.") : "Worked out by the AI, not checked by the solver. Double-check the arithmetic.";
    $("mstatus").className = "note " + (r.method === "solver" && r.verified ? "ok" : (r.method === "ai" ? "warn" : ""));
    const head = document.createElement("div"); head.className = "meta"; head.textContent = r.topic || ""; out.appendChild(head);
    (r.steps || []).forEach((s, i) => {
      const d = document.createElement("div"); d.className = "st";
      const t = document.createElement("div"); const b = document.createElement("b"); b.textContent = `Step ${i + 1} — ${s.title}`; t.appendChild(b);
      const m = document.createElement("div"); m.className = "mono"; m.textContent = s.math;
      d.append(t, m);
      if (s.why && S.mathMode !== "quick") { const w = document.createElement("div"); w.className = "why"; w.textContent = s.why; d.appendChild(w); }
      out.appendChild(d);
    });
    const fa = document.createElement("div"); fa.style.marginTop = "8px"; fa.innerHTML = "<b>Final answer</b>";
    const an = document.createElement("div"); an.className = "ans"; an.textContent = r.answer; out.append(fa, an);
    $("mact").style.display = "flex";
  };
  $("mcopy").onclick = () => { if (lastMath) navigator.clipboard && navigator.clipboard.writeText(lastMath.text).then(() => { $("mstatus").textContent = "Copied."; }, () => { $("mstatus").textContent = "Couldn't copy."; }); };
  $("mspeak").onclick = () => { if (lastMath) speakText("The answer is " + lastMath.answer, S.target); };

  // ------------------------------------------------------------------ start
  fillLangs(); fillVoices();
  try { speechSynthesis.onvoiceschanged = fillVoices; } catch (e) { /* no speech */ }
  store.load().then((v) => {
    S = { ...DEF, ...v, on: false };          // live translation never starts by itself: you switch it on each meeting
    syncControls(); render();
  });
  syncControls();
  window.__evMeetApi = { scan, readBlocks, findRegion, get state() { return S; }, history, translateLine };
})();
