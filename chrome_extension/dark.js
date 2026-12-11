// Dark mode for any website (turned on from the EV popup; remembered per website).
(() => {
  const ID = "__ev_dark_style";
  const CSS = "html{filter:invert(1) hue-rotate(180deg)!important;background:#fff!important}" +
    "img,picture,video,canvas,svg image,[style*='background-image']{filter:invert(1) hue-rotate(180deg)!important}";
  const isOn = () => !!document.getElementById(ID);
  function set(on) {
    const el = document.getElementById(ID);
    if (on && !el) { const s = document.createElement("style"); s.id = ID; s.textContent = CSS; (document.head || document.documentElement).appendChild(s); }
    else if (!on && el) el.remove();
  }
  try { chrome.storage.local.get("darkHosts").then((r) => { if ((r.darkHosts || []).includes(location.hostname)) set(true); }); } catch (e) {}
  chrome.runtime.onMessage.addListener((m, s, send) => {
    if (!m) return;
    if (m.type === "dark_set") { set(!!m.on); send({ on: isOn() }); }
    else if (m.type === "dark_get") send({ on: isOn() });
  });
})();
