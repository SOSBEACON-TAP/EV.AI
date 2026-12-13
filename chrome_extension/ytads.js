// Ad blocker, part 3: YouTube video ads can't be blocked by address (they come from youtube.com itself), so while an ad is playing this
// clicks "Skip", mutes it and jumps it to the end, and hides the ad banners. It only touches the player's ad state and reads nothing else.
// Off when you switch "Block ads" off in the EV popup or allow ads on youtube.com.
(() => {
  let on = true, muted = null, style = null;
  const css = ["#player-ads", "#masthead-ad", "ytd-ad-slot-renderer", "ytd-in-feed-ad-layout-renderer", "ytd-banner-promo-renderer", "ytd-promoted-sparkles-web-renderer",
    "ytd-display-ad-renderer", ".ytp-ad-overlay-container", ".ytp-ad-image-overlay", "ytd-companion-slot-renderer", "#related ytd-ad-slot-renderer"].join(",") + "{display:none !important}";
  const decide = (r) => { on = r.adsOn !== false && !(r.adAllow || []).some((h) => h === "youtube.com" || h.endsWith(".youtube.com")); apply(); };
  function apply() {
    if (on && !style) { style = document.createElement("style"); style.textContent = css; (document.head || document.documentElement).appendChild(style); }
    else if (!on && style) { style.remove(); style = null; }
  }
  const load = () => chrome.storage.local.get(["adsOn", "adAllow"]).then(decide).catch(() => {});
  load(); chrome.storage.onChanged.addListener(load);
  setInterval(() => {
    const player = document.querySelector(".html5-video-player");
    const v = document.querySelector("video.html5-main-video, video");
    if (!player || !v) return;
    const ad = on && player.classList.contains("ad-showing");
    if (ad) {
      const skip = document.querySelector(".ytp-skip-ad-button, .ytp-ad-skip-button, .ytp-ad-skip-button-modern, button.ytp-ad-skip-button-container");
      if (skip) { skip.click(); return; }
      if (muted === null) muted = v.muted;
      v.muted = true;
      try { v.playbackRate = 16; if (isFinite(v.duration) && v.duration > 0 && v.currentTime < v.duration - 0.2) v.currentTime = v.duration - 0.1; } catch (e) {}
    } else if (muted !== null) {
      v.muted = muted; muted = null;
      try { v.playbackRate = 1; } catch (e) {}
    }
  }, 300);
})();
