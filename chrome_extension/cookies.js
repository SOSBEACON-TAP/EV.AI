// Hides cookie and consent pop-ups. It only injects a style (nothing is clicked, accepted or sent), and gives back page scrolling if the pop-up had locked it.
// Switch it off in the EV popup if a site needs its pop-up.
(() => {
  const sel = ["#onetrust-banner-sdk", "#onetrust-consent-sdk", "#CybotCookiebotDialog", "#cookiebanner", "#cookie-banner", "#cookie-notice", "#cookie-law-info-bar",
    ".cc-window", ".cc-banner", ".cookie-banner", ".cookie-notice", ".cookie-consent", ".cookieconsent", "#cookieConsent", "#gdpr-cookie-message", ".gdpr-banner",
    "#truste-consent-track", ".truste_overlay", "#sp_message_container_", "[id^='sp_message_container']", ".fc-consent-root", "#qc-cmp2-container",
    "[aria-label='Cookie banner']", "[data-testid='cookie-policy-manage-dialog']", "tp-yt-paper-dialog:has(ytd-consent-bump-v2-renderer)", "ytd-consent-bump-v2-lightbox"];
  const css = sel.join(",") + "{display:none !important}";
  let style = null, timer = null;
  function apply(on) {
    if (on && !style) {
      style = document.createElement("style"); style.textContent = css; (document.head || document.documentElement).appendChild(style);
      let n = 0;
      timer = setInterval(() => {   // a pop-up often locks scrolling; undo that only when one of ours is actually on the page
        if (++n > 20) { clearInterval(timer); return; }
        let hit = false; try { hit = !!document.querySelector(sel.join(",")); } catch (e) {}
        if (hit) { document.documentElement.style.setProperty("overflow", "auto", "important"); if (document.body) document.body.style.setProperty("overflow", "auto", "important"); }
      }, 500);
    } else if (!on && style) { style.remove(); style = null; clearInterval(timer); }
  }
  const load = () => chrome.storage.local.get("cookiesOn").then((r) => apply(r.cookiesOn !== false)).catch(() => {});
  load(); chrome.storage.onChanged.addListener(load);
})();
