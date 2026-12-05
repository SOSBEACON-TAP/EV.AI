// Reader view: a clean, distraction-free copy of the article on this page. It only reads this page's text on this computer.
(() => {
  if (window.__evReader) { window.__evReader.toggle(); return; }
  const host = document.createElement("div");
  host.style.cssText = "all:initial;position:fixed;inset:0;z-index:2147483646;";
  const root = host.attachShadow({ mode: "closed" });
  root.innerHTML = `
    <style>
      .bg { position: absolute; inset: 0; overflow: auto; background: #f6f1e7; color: #222; font-family: Georgia, "Times New Roman", serif; }
      .bg.dark { background: #0d1117; color: #d6dde5; }
      .bar { position: sticky; top: 0; display: flex; gap: 8px; align-items: center; justify-content: flex-end; padding: 10px 18px;
        background: inherit; border-bottom: 1px solid rgba(128,128,128,.25); font: 13px "Segoe UI", system-ui, sans-serif; }
      .bar span { margin-right: auto; opacity: .65; }
      button { all: unset; cursor: pointer; padding: 4px 10px; border-radius: 8px; border: 1px solid rgba(128,128,128,.5); }
      button:hover { background: rgba(128,128,128,.18); }
      article { max-width: 700px; margin: 0 auto; padding: 28px 22px 80px; }
      h1 { font-size: 2em; line-height: 1.2; margin: 0 0 6px; }
      .meta { font: 13px "Segoe UI", system-ui, sans-serif; opacity: .6; margin-bottom: 26px; }
      p { line-height: 1.75; margin: 0 0 1.1em; }
    </style>
    <div class="bg" id="bg"><div class="bar"><span id="meta"></span>
      <button id="smaller">A−</button><button id="bigger">A+</button><button id="theme">Dark</button><button id="close">Close (Esc)</button></div>
      <article><h1 id="title"></h1><div class="meta" id="by"></div><div id="body"></div></article></div>`;
  const $ = (id) => root.getElementById(id);
  let open = false, size = 19;

  function pickBlocks() {
    const roots = [...document.querySelectorAll("article, main, [role=main], .post, .article, .entry-content, #content")];
    let best = null, bestLen = 0;
    for (const r of [...roots, document.body]) {
      const len = [...r.querySelectorAll("p")].reduce((a, p) => a + p.innerText.length, 0);
      if (len > bestLen * (r === document.body ? 1.6 : 1)) { best = r; bestLen = len; }
    }
    const out = [];
    for (const el of (best || document.body).querySelectorAll("p, h2, h3, li, blockquote")) {
      if (el.closest("nav, footer, aside, header, form, [role=navigation], [aria-hidden=true]")) continue;
      const t = el.innerText.trim();
      if (t.length > (el.tagName === "P" ? 40 : 3)) out.push([el.tagName, t]);
    }
    return out;
  }

  function build() {
    const blocks = pickBlocks();
    $("title").textContent = document.title;
    $("body").textContent = "";
    let words = 0;
    for (const [tag, t] of blocks) {
      const e = document.createElement(tag === "H2" || tag === "H3" ? "h3" : "p");
      e.textContent = (tag === "LI" ? "• " : "") + t;
      $("body").appendChild(e);
      words += t.split(/\s+/).length;
    }
    if (!blocks.length) { const e = document.createElement("p"); e.textContent = "I could not find an article on this page."; $("body").appendChild(e); }
    $("by").textContent = location.hostname;
    $("meta").textContent = words ? words + " words, about " + Math.max(1, Math.round(words / 220)) + " min read" : "";
    $("body").style.fontSize = size + "px";
  }
  function show() { build(); document.documentElement.appendChild(host); open = true; document.documentElement.style.overflow = "hidden"; }
  function hide() { host.remove(); open = false; document.documentElement.style.overflow = ""; }
  $("close").onclick = hide;
  $("bigger").onclick = () => { size = Math.min(30, size + 2); $("body").style.fontSize = size + "px"; };
  $("smaller").onclick = () => { size = Math.max(14, size - 2); $("body").style.fontSize = size + "px"; };
  $("theme").onclick = () => { const d = $("bg").classList.toggle("dark"); $("theme").textContent = d ? "Light" : "Dark"; };
  window.addEventListener("keydown", (e) => { if (open && e.key === "Escape") hide(); }, true);
  window.__evReader = { toggle: () => (open ? hide() : show()) };
  show();
})();
