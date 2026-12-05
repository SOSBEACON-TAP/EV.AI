// Page safety check. Everything is worked out inside this page on this computer: nothing is sent anywhere.
(() => {
  const found = [];
  const host = location.hostname;
  const add = (level, text) => found.push({ level, text });          // level: 2 = serious, 1 = be careful
  if (location.protocol !== "https:") add(2, "This page is not encrypted (no https). Do not type passwords or card numbers here.");
  if (/^\d{1,3}(\.\d{1,3}){3}$/.test(host)) add(2, "The address is a bare number instead of a name, which real shops and banks almost never use.");
  if (host.split(".").some((p) => p.startsWith("xn--"))) add(2, "The address uses look-alike characters (it may imitate another site).");
  if (host.split(".").length > 4) add(1, "The address has many parts before the real name. Check what comes right before the last two words.");
  if (/(paypal|google|microsoft|apple|amazon|netflix|facebook|instagram|whatsapp|bank)/i.test(host.split(".").slice(0, -2).join(".")))
    add(2, "A well-known brand name is in the front part of the address, not the real site name. This is a common trick.");
  const pw = document.querySelector("input[type=password]");
  if (pw && location.protocol !== "https:") add(2, "There is a password box on an unencrypted page.");
  let cross = 0;
  for (const f of document.forms) {
    try { if (f.action && new URL(f.action, location.href).hostname !== host && (f.querySelector("input[type=password],input[name*=card i],input[name*=cvv i]"))) cross++; } catch (e) {}
  }
  if (cross) add(2, "A form asking for a password or card sends it to a different website than this one.");
  const hidden = [...document.querySelectorAll("iframe")].filter((f) => { const r = f.getBoundingClientRect(); return r.width < 3 || r.height < 3; }).length;
  if (hidden) add(1, hidden + " invisible frame(s) are loaded on this page.");
  const text = (document.body ? document.body.innerText : "").slice(0, 6000);
  if (/(your (account|computer|device) (has been|is) (locked|suspended|infected|hacked)|call (us )?(now|immediately)|verify your (account|identity) (now|immediately)|you have won|claim your prize)/i.test(text))
    add(1, "The page uses urgent or scary wording, a common scam signal.");
  const score = found.reduce((a, f) => a + f.level, 0);
  return { host, verdict: score >= 3 ? "risky" : score >= 1 ? "careful" : "ok", findings: found };
})();
