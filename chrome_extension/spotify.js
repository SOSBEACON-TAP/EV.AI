// Spotify Web Player (open.spotify.com): mutes only this tab while an ad plays and brings the sound back when the music returns.
// It does not touch Spotify's audio, files or requests; the ad still plays, you just do not hear it. Off with the "Block ads" switch.
// An ad is recognised by the page title ("Advertisement") or Spotify's own ad marker in the now-playing bar.
(() => {
  let on = true, ad = false;
  const isAd = () => {
    const t = (document.title || "").trim().toLowerCase();
    if (t === "advertisement" || t.startsWith("advertisement ")) return true;
    return !!document.querySelector("[data-testid='context-item-info-ad-title'], [data-testid='ad-type-ad'], [data-testid='now-playing-widget'][aria-label*='Advertisement' i]");
  };
  const tick = () => {
    const now = on && isAd();
    if (now !== ad) { ad = now; try { chrome.runtime.sendMessage({ type: "spotifyad", ad }); } catch (e) {} }
  };
  const load = () => chrome.storage.local.get(["adsOn", "adAllow"]).then((r) => {
    on = r.adsOn !== false && !(r.adAllow || []).includes("open.spotify.com");
    tick();
  }).catch(() => {});
  load();
  chrome.storage.onChanged.addListener(load);
  setInterval(tick, 1000);
})();
