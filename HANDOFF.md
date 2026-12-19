# HANDOFF (written Sat 19 Dec 2026, night)

## Blocking questions (answer these first)
1. Android branches `scroll-fix` and `hey-ev` both set versionName 1.0.14. Merge both into Android main (they touch different files) and I will make `hey-ev` 1.0.15, or tell me which one to ship first. Nothing was merged to Android main overnight because you said to ask before that.
2. Windows 1.0.58 (system tray by default) is on branch `1.0.58-tray`, not merged. Say "release" to merge it.

## What finished
- Windows 1.0.57 released earlier (plain message to phone, shutdown alert is a plain message, hover sound removed). Tag V1.0.57 is yours to publish.
- Windows 1.0.58 (build 97) on `1.0.58-tray`: closing hides to tray by default. Checks passed.
- Android `scroll-fix` (1.0.14): scroll counter now counts page changes and detects short-video feeds by scanning the screen; "What EV last saw" box on the Scroll counter screen. CI build passed. Not tested on a phone.
- Android `hey-ev`: new WakeService (foreground microphone service). Say "Hey EV, <command>" or "Hey EV" then the command. Works with the screen locked. "Hey EV, open phone" shows Android's own fingerprint/PIN prompt. Toggle: Computer screen, "Hey EV (hands-free)". CI build passed. Not tested on a phone.

## Decisions I made and why
- Voice identity ("recognise my voice") NOT built: Android has no built-in speaker verification, and a home-made one would be easy to fool. Unlocking by voice alone would be a security hole, so "open phone" only opens the system unlock prompt.
- Wake word uses the phone's own speech recogniser in a loop (no extra library, no account). Cost: some battery, possible beep on some phones, needs internet on most phones.
- Scroll counter: replaced the strict id check with a screen scan, lowered the accessibility notification timeout from 150 to 50 ms, and added a debug line so we can see what the phone reports if it still miscounts.
- 1.0.58 tray default: users who already saved the setting as off keep it off.

## What failed / not done
- Spotify ad mute still unconfirmed. Needs the text from CHECK SPOTIFY NOW (AD BLOCKER) captured during an ad.
- Nothing visual or on-device could be tested here.

## Smallest next step with coffee
Install the `hey-ev` and `scroll-fix` builds from GitHub Actions on your phone (or tell me to merge), open the Scroll counter screen, swipe a few Shorts, and send me the "What EV last saw" line if the count is wrong.
