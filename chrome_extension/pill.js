// "Ask EV" pill: after you select text on a page, a small button appears next to it. Off unless you turn it on in the EV popup.
// It never reads the page; it only looks at the text YOU selected, and only when you click the pill.
(() => {
  if (window.__evPill) return;
  window.__evPill = true;
  let on = false, host = null;
  chrome.storage.local.get("pillOn").then((r) => { on = !!r.pillOn; });
  chrome.storage.onChanged.addListener((c) => { if (c.pillOn) { on = !!c.pillOn.newValue; if (!on) drop(); } });

  function drop() { if (host) { host.remove(); host = null; } }
  function make(x, y, text) {
    drop();
    host = document.createElement("div");
    host.style.cssText = `all:initial;position:fixed;left:${x}px;top:${y}px;z-index:2147483647;`;
    const root = host.attachShadow({ mode: "closed" });
    root.innerHTML = `<style>
      button { all: unset; cursor: pointer; font: 600 12px "Segoe UI", system-ui, sans-serif; color: #eaffff; padding: 5px 11px; border-radius: 999px;
        background: rgba(9,16,28,.92); border: 1px solid #4cc9f0; box-shadow: 0 4px 16px rgba(0,0,0,.4), 0 0 12px rgba(76,201,240,.3); }
      button:hover { background: #12445a; } </style><button>Ask EV</button>`;
    root.querySelector("button").addEventListener("mousedown", (e) => e.preventDefault());
    root.querySelector("button").addEventListener("click", () => {
      chrome.runtime.sendMessage({ type: "openbar", prefill: "Explain this in simple words: " + text });
      drop();
    });
    document.documentElement.appendChild(host);
    setTimeout(drop, 6000);
  }
  document.addEventListener("mouseup", (e) => {
    if (!on) return;
    setTimeout(() => {
      const sel = window.getSelection();
      const text = sel ? sel.toString().trim() : "";
      if (text.length < 8 || text.length > 3000 || (host && e.composedPath().includes(host))) { if (!text) drop(); return; }
      const r = sel.getRangeAt(0).getBoundingClientRect();
      make(Math.min(window.innerWidth - 90, Math.max(8, r.right - 20)), Math.max(8, r.top - 36), text);
    }, 10);
  }, true);
  document.addEventListener("keydown", drop, true);
  document.addEventListener("scroll", drop, true);
})();
