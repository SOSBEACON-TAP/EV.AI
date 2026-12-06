// Ad blocker, part 2: hides the empty boxes that blocked ads leave behind. The blocking itself is done by Chrome from rules/ads.json.
// Off when you switch "Block ads" off in the EV popup or allow ads on this site. It only injects a style; it reads nothing on the page.
(() => {
  const css = [
    "ins.adsbygoogle", ".adsbygoogle", "[id^='google_ads_iframe']", "[id^='div-gpt-ad']", "iframe[src*='doubleclick.net']",
    "iframe[src*='googlesyndication.com']", "iframe[src*='amazon-adsystem.com']", "[id^='taboola-']", ".trc_rbox_container", ".OUTBRAIN",
    "[id^='outbrain_widget']", "div[data-google-query-id]", "div[data-ad-slot]", ".ad-banner", ".adsbox", ".ad-slot", ".advert",
    "a[href*='doubleclick.net/']", "a[href*='googleadservices.com/']",
  ].join(",") + "{display:none !important}";
  let style = null;
  function apply(on) {
    if (on && !style) {
      style = document.createElement("style");
      style.textContent = css;
      (document.head || document.documentElement).appendChild(style);
    } else if (!on && style) { style.remove(); style = null; }
  }
  const host = location.hostname.replace(/^www\./, "");
  const decide = (r) => apply(r.adsOn !== false && !(r.adAllow || []).some((h) => host === h || host.endsWith("." + h)));
  chrome.storage.local.get(["adsOn", "adAllow"]).then(decide).catch(() => {});
  chrome.storage.onChanged.addListener(() => chrome.storage.local.get(["adsOn", "adAllow"]).then(decide).catch(() => {}));
})();
