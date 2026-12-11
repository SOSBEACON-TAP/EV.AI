// Drag a box over part of the page; EV AI on this computer reads the text inside it. Nothing is sent until you let go of the mouse.
(() => {
  if (window.__evArea) { window.__evArea.cancel(); return; }
  const box = document.createElement("div");
  box.style.cssText = "all:initial;position:fixed;inset:0;z-index:2147483647;cursor:crosshair;background:rgba(5,12,20,.35);";
  const hint = document.createElement("div");
  hint.textContent = "EV: drag a box over the text to read  (Esc cancels)";
  hint.style.cssText = "all:initial;position:fixed;top:14px;left:50%;transform:translateX(-50%);padding:6px 14px;border-radius:99px;background:rgba(9,16,28,.92);color:#e6f6ff;border:1px solid #4cc9f0;font:13px 'Segoe UI',system-ui,sans-serif;pointer-events:none;";
  const sel = document.createElement("div");
  sel.style.cssText = "all:initial;position:fixed;border:2px solid #4cc9f0;background:rgba(76,201,240,.12);display:none;pointer-events:none;";
  box.append(hint, sel);
  document.documentElement.appendChild(box);
  let x0 = 0, y0 = 0, drag = false;
  const rect = (e) => ({ x: Math.min(x0, e.clientX), y: Math.min(y0, e.clientY), w: Math.abs(e.clientX - x0), h: Math.abs(e.clientY - y0) });
  function cancel() { box.remove(); document.removeEventListener("keydown", onKey, true); delete window.__evArea; }
  function onKey(e) { if (e.key === "Escape") { e.preventDefault(); cancel(); } }
  document.addEventListener("keydown", onKey, true);
  box.addEventListener("mousedown", (e) => { e.preventDefault(); drag = true; x0 = e.clientX; y0 = e.clientY; sel.style.display = "block"; });
  box.addEventListener("mousemove", (e) => {
    if (!drag) return;
    const r = rect(e);
    Object.assign(sel.style, { left: r.x + "px", top: r.y + "px", width: r.w + "px", height: r.h + "px" });
  });
  box.addEventListener("mouseup", (e) => {
    if (!drag) return;
    drag = false;
    const r = rect(e);
    cancel();
    if (r.w < 8 || r.h < 8) return;
    // let the page repaint without our overlay before the screenshot is taken
    requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(() =>
      chrome.runtime.sendMessage({ type: "area_done", rect: r, dpr: window.devicePixelRatio || 1 }), 60)));
  });
  window.__evArea = { cancel };
})();
