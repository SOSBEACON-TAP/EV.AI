"""Headless Chrome check of chrome_extension/meet.js on a mock Meet page (the real Google Meet cannot be reached from here)."""
import json
import sys
import time
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("meet panel: playwright missing, skipped")
    sys.exit(0)

ROOT = Path(__file__).resolve().parent.parent
MEET_JS = (ROOT / "chrome_extension" / "meet.js").read_text(encoding="utf-8")

STUB = """
window.__calls = [];
if (!navigator.mediaDevices) Object.defineProperty(navigator, "mediaDevices", { value: {}, configurable: true });
window.__saved = null;
window.chrome = { storage: { local: { get: (k, cb) => cb({}), set: (v) => { window.__saved = v; } } },
  runtime: { lastError: null, sendMessage: (m, cb) => {
    window.__calls.push(m.payload);
    const p = m.payload;
    let r;
    if (p.kind === 'translate') {
      if (p.text.includes('vanakkam')) r = { translation: 'Hello everyone', lang: 'Tamil', uncertain: false };
      else if (p.text.includes('maybe')) r = { translation: 'Perhaps the door', lang: 'Hindi', uncertain: true };
      else if (p.text.includes('Hello team')) r = { translation: 'Hello team', lang: 'English', uncertain: false };
      else r = { translation: 'T(' + p.text + ')', lang: 'Telugu', uncertain: false };
    } else if (p.kind === 'listen') {
      window.__listen = (window.__listen || 0) + 1; window.__lastListen = { mime: p.mime, len: (p.audio || '').length };
      r = window.__silent ? { original: '', translation: '', lang: '', uncertain: false } : { original: 'vanakkam nanba', translation: 'Hello friend', lang: 'Tamil', uncertain: false };
    } else if (p.kind === 'math') {
      r = { topic: 'Linear equations', method: 'solver', verified: true, answer: 'x = 5', text: 'Step 1 ...',
            steps: [{ title: 'Identify the equation', math: '3x + 7 = 22', why: 'Find x.' }, { title: 'Divide by 3', math: 'x = 15/3', why: '' }] };
    }
    setTimeout(() => cb(r), 15);
  } } };
"""

PAGE = """<!doctype html><html><body style="background:#222;color:#fff;height:900px">
<div id="meeting">Mock meeting</div>
<div id="capwrap"></div></body></html>"""


def add_block(page, speaker, text):
    page.evaluate("""([s, t]) => {
      let region = document.querySelector('[role=region]');
      if (!region) { region = document.createElement('div'); region.setAttribute('role', 'region'); region.setAttribute('aria-label', 'Captions');
        const inner = document.createElement('div'); region.appendChild(inner); document.getElementById('capwrap').appendChild(region); }
      const inner = region.firstChild; const b = document.createElement('div');
      b.innerHTML = '<div><img alt=""><span class="n"></span></div><div class="t"></div>';
      b.querySelector('.n').textContent = s; b.querySelector('.t').textContent = t; inner.appendChild(b); }""", [speaker, text])


n = 0


def ok(c, m=""):
    global n
    n += 1
    assert c, m


with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path="/usr/bin/google-chrome", headless=True, args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
    page = br.new_page(viewport={"width": 1280, "height": 900})
    page.add_init_script(STUB)
    page.goto("about:blank")
    page.set_content(PAGE)
    page.add_script_tag(content=MEET_JS)
    H = page.locator("#ev-meet-host")
    q = lambda sel: page.locator("#ev-meet-host >> " + sel)

    ok(q("#pill").is_visible(), "pill shows")
    ok(not q("#panel").is_visible(), "panel starts closed")
    q("#pill").click()
    ok(q("#panel").is_visible() and q("#t_tr").is_visible() and q("#t_ma").is_visible(), "panel opens with both tabs")
    ok(q("#consent").count() == 0, "there is no consent tick any more")
    ok(not q("#on").is_disabled() and not q("#on").is_checked(), "live translation is ready but never starts by itself")
    page.evaluate("document.getElementById('ev-meet-host').shadowRoot.querySelector('details').open = true")
    q("#target").select_option("English")
    q("#speed").select_option("fast")

    # captions are not there yet: it says so
    q("#input").select_option("captions")
    q("#on").check()
    page.wait_for_timeout(900)
    ok("can't see Meet's captions" in q("#status").inner_text(), q("#status").inner_text())

    # a speaker talks in Tamil; the text settles; it is translated with the speaker and detected language
    add_block(page, "Priya", "vanakkam")
    page.wait_for_timeout(400)
    page.evaluate("document.querySelector('.t').textContent = 'vanakkam everyone'")
    page.wait_for_timeout(2600)
    calls = page.evaluate("window.__calls")
    ok(calls and calls[0]["kind"] == "translate" and calls[0]["text"] == "vanakkam everyone" and calls[0]["target"] == "English", calls)
    hist = q("#hist").inner_text()
    ok("Priya" in hist and "Tamil" in hist and "Hello everyone" in hist and "vanakkam everyone" in hist, hist)
    cap = q("#cap")
    ok(cap.is_visible() and "Hello everyone" in cap.inner_text() and "vanakkam everyone" in cap.inner_text(), "overlay shows both")

    # the speaker keeps going: only the new words are sent
    page.evaluate("document.querySelector('.t').textContent = 'vanakkam everyone and maybe the door'")
    page.wait_for_timeout(3200)
    calls = page.evaluate("window.__calls")
    ok(calls[-1]["text"] == "and maybe the door", calls[-1])
    ok("uncertain" in q("#hist").inner_text(), "uncertain translations are marked")
    ok("⚠" in cap.inner_text(), "overlay marks it")

    # same language as the target: kept in history but not flashed on screen
    add_block(page, "Sam", "Hello team")
    page.wait_for_timeout(3600)
    ok("Hello team" in q("#hist").inner_text(), "same-language line is still in the history")

    # settings change the overlay
    q("#size").fill("32")
    q("#size").dispatch_event("input")
    q("#pos").select_option("top")
    q("#showOrig").uncheck()
    add_block(page, "Ravi", "something new")
    page.wait_for_timeout(3600)
    style = page.evaluate("""() => { const c = document.querySelector('#ev-meet-host').shadowRoot.getElementById('cap'); return [c.style.fontSize, c.style.top, c.innerText]; }""")
    ok(style[0] == "32px" and style[1] == "70px", style)
    ok("T(something new)" in style[2] and "something new" not in style[2].replace("T(something new)", ""), style[2])

    # turning it off stops the watching
    q("#on").uncheck()
    k = len(page.evaluate("window.__calls"))
    add_block(page, "Zed", "ignored line")
    page.wait_for_timeout(3000)
    ok(len(page.evaluate("window.__calls")) == k, "no requests while off")
    ok(not q("#cap").is_visible(), "overlay hidden when off")

    # switching off while a line waits its turn must not leave live translation dead
    q("#speed").select_option("slow")
    q("#on").check()
    add_block(page, "Mia", "first wait line")
    page.wait_for_timeout(2900)             # queued, waiting for the slow gap
    q("#on").uncheck()
    page.wait_for_timeout(3600)
    q("#on").check()
    add_block(page, "Mia2", "second wait line")
    page.wait_for_timeout(6500)
    ok("second wait line" in q("#hist").inner_text(), "live translation still works after being switched off mid-wait")
    q("#on").uncheck()

    # type-a-line fallback
    q("#manual").fill("bonjour")
    q("#manualGo").click()
    page.wait_for_timeout(300)
    ok("T(bonjour)" in q("#hist").inner_text(), "manual translate")

    # consent off also switches it off, and it never starts by itself after a reload
    ok(page.evaluate("window.__saved.evMeet.target") == "English", "settings are saved")

    # maths tab
    q("#t_ma").click()
    ok(q("#b_ma").is_visible() and not q("#b_tr").is_visible(), "tab switch")
    q("#q").fill("3x + 7 = 22")
    q("#solve").click()
    page.wait_for_timeout(300)
    out = q("#mout").inner_text()
    ok("Step 1 — Identify the equation" in out and "3x + 7 = 22" in out and "x = 5" in out and "Linear equations" in out, out)
    ok("Checked by the solver" in q("#mstatus").inner_text(), q("#mstatus").inner_text())
    ok(q("#mact").is_visible(), "copy / read aloud shown")
    last = page.evaluate("window.__calls")[-1]
    ok(last["kind"] == "math" and last["question"] == "3x + 7 = 22" and last["mode"] == "steps", last)

    # panel is draggable
    box0 = q("#panel").bounding_box()
    hb = q("#head").bounding_box()
    page.mouse.move(hb["x"] + 30, hb["y"] + 10)
    page.mouse.down()
    page.mouse.move(hb["x"] - 170, hb["y"] + 110)
    page.mouse.up()
    box1 = q("#panel").bounding_box()
    ok(abs(box1["x"] - box0["x"]) > 100 and box1["y"] > box0["y"] + 50, (box0, box1))
    # every open / close effect: the panel stays while the effect plays, then is really gone; opening again works
    q("#t_fx").click()                       # the effect settings have their own tab
    SHOTS = {"portal": (0.4, 0.9, 1.4), "snap": (0.7, 1.3, 1.9), "suit": (0.5, 1.0, 1.7)}
    TOTAL = {"simple": 0.26, "portal": 1.9, "snap": 2.6, "suit": 2.35, "mix": 2.6}
    for fx in ("simple", "portal", "snap", "suit", "mix"):
        q("#fx").select_option(fx)
        q("#min").click()
        page.wait_for_timeout(50)
        if fx in ("snap", "mix"):                  # the panel itself is swapped for its dust
            ok(page.evaluate("document.getElementById('ev-meet-host').shadowRoot.getElementById('fxc').style.display === 'block'"), fx + ": dust is being drawn")
        else:
            ok(q("#panel").is_visible(), fx + ": still on screen while the exit plays")
        spent = 0.05
        for k, when in enumerate(SHOTS.get(fx, ())):
            page.wait_for_timeout(int((when - spent) * 1000)); spent = when
            page.screenshot(path=f"/tmp/meet_fx_{fx}_out{k}.png")
        page.wait_for_timeout(int((TOTAL[fx] + 0.3 - spent) * 1000))
        ok(not q("#panel").is_visible(), fx + ": gone after the exit")
        ok(not page.evaluate("document.getElementById('ev-meet-host').shadowRoot.getElementById('fxc').style.display === 'block'"), fx + ": the screen overlay is removed")
        q("#pill").click()
        page.wait_for_timeout(1100)
        ok(q("#panel").is_visible(), fx + ": opens again")
        ok(page.evaluate("getComputedStyle(document.getElementById('ev-meet-host').shadowRoot.getElementById('panel')).opacity") == "1", fx + ": fully visible again")
    ok(page.evaluate("document.getElementById('ev-meet-host').shadowRoot.getElementById('dmap').getAttribute('scale')") in ("0", "320"), "dust filter settled")


    # leaving the meeting: the person's own video tile plays the effect, then the real Leave button is pressed
    page.evaluate("""() => {
      const cv = document.createElement('canvas'); cv.width = 320; cv.height = 240;
      const g = cv.getContext('2d'); const draw = () => { g.fillStyle = '#3a6'; g.fillRect(0, 0, 320, 240); g.fillStyle = '#fc8'; g.beginPath(); g.arc(160, 100, 50, 0, 7); g.fill(); g.fillRect(110, 150, 100, 90); requestAnimationFrame(draw); }; draw();
      const v = document.createElement('video'); v.id = 'selfv'; v.muted = true; v.autoplay = true; v.srcObject = cv.captureStream(15);
      v.style.cssText = 'position:fixed;left:40px;top:300px;width:320px;height:240px;transform:scaleX(-1)'; document.body.appendChild(v); v.play().catch(() => {});
      const b = document.createElement('button'); b.id = 'leave'; b.setAttribute('aria-label', 'Leave call'); b.textContent = 'Leave'; b.style.cssText = 'position:fixed;left:600px;top:820px';
      window.__left = 0; b.addEventListener('click', () => { window.__left++; }); document.body.appendChild(b); }""")
    page.wait_for_timeout(400)
    for fx, total in (("snap", 2.6), ("portal", 1.9), ("suit", 2.35), ("off", 0)):
        q("#leavefx").select_option(fx)
        before = page.evaluate("window.__left")
        page.click("#leave")
        page.wait_for_timeout(700)
        if fx != "off":
            ok(page.evaluate("window.__left") == before, fx + ": leaving waits for the effect")
            ok(page.evaluate("document.getElementById('ev-meet-host').shadowRoot.getElementById('fxc').style.display === 'block'"), fx + ": effect is drawn when leaving")
            page.screenshot(path=f"/tmp/meet_leave_{fx}.png")
            page.wait_for_timeout(int(total * 1000))
        else:
            ok(page.evaluate("window.__left") == before + 1, "off: leaves at once")
        ok(page.evaluate("window.__left") == before + 1, fx + ": the call is left exactly once")
        ok(not page.evaluate("document.getElementById('ev-meet-host').shadowRoot.getElementById('fxc').style.display === 'block'"), fx + ": leave overlay removed")
        ok(page.evaluate("getComputedStyle(document.getElementById('selfv')).visibility") == "visible", fx + ": video tile restored")
        ok(page.evaluate("document.getElementById('selfv').style.transform") == "scaleX(-1)", fx + ": the tile's own style is back exactly")
        page.wait_for_timeout(1700)


    # live listening: a fake "This tab + tab audio" share (a tone that starts and stops), no captions involved
    q("#t_tr").click()
    q("#input").select_option("audio")
    page.evaluate("""() => {
      window.__ctxs = [];
      navigator.mediaDevices.getDisplayMedia = async () => {
        const ac = new AudioContext(); const dest = ac.createMediaStreamDestination(); const osc = ac.createOscillator(); const gain = ac.createGain();
        osc.frequency.value = 220; gain.gain.value = 0; osc.connect(gain); gain.connect(dest); osc.start();
        window.__gain = gain; window.__ac = ac;
        const cv = document.createElement('canvas'); cv.width = 16; cv.height = 16;
        const st = new MediaStream([...cv.captureStream(1).getVideoTracks(), ...dest.stream.getAudioTracks()]); window.__share = st; return st; }; }""")
    q("#on").check()
    page.wait_for_timeout(600)
    ok("Listening" in q("#status").inner_text(), q("#status").inner_text())
    page.evaluate("() => { window.__gain.gain.value = 0.5; }")     # someone speaks for a moment
    page.wait_for_timeout(1400)
    page.evaluate("() => { window.__gain.gain.value = 0; }")        # and pauses
    page.wait_for_timeout(3500)
    ok(page.evaluate("window.__listen || 0") >= 1, "audio pieces are sent while someone speaks")
    ok(page.evaluate("window.__lastListen.mime").startswith("audio/webm") and page.evaluate("window.__lastListen.len") > 1500, "a real audio piece is sent")
    ok("Hello friend" in q("#hist").inner_text() and "vanakkam nanba" in q("#hist").inner_text(), "heard speech is shown with its translation")
    sent = page.evaluate("window.__listen")
    page.wait_for_timeout(5500)                                       # silence: nothing more is sent
    ok(page.evaluate("window.__listen") == sent, "silence is never sent")
    q("#on").uncheck()
    page.wait_for_timeout(300)
    ok(page.evaluate("window.__share.getTracks().every(t => t.readyState === 'ended')"), "switching off stops the tab share")
    # the person closes the share box, or shares without audio
    page.evaluate("() => { navigator.mediaDevices.getDisplayMedia = async () => { throw new DOMException('no', 'NotAllowedError'); }; }")
    q("#on").click(); page.wait_for_timeout(400)
    ok(not q("#on").is_checked() and "share box" in q("#status").inner_text(), "closed share box: switches itself off with a message")
    page.evaluate("""() => { navigator.mediaDevices.getDisplayMedia = async () => { const cv = document.createElement('canvas'); cv.width = 16; cv.height = 16; window.__share2 = cv.captureStream(1); return window.__share2; }; }""")
    q("#on").click(); page.wait_for_timeout(400)
    ok(not q("#on").is_checked() and "No audio" in q("#status").inner_text(), "no audio shared: says what to tick")
    ok(page.evaluate("window.__share2.getTracks().every(t => t.readyState === 'ended')"), "a useless share is closed")
    q("#input").select_option("captions")

    # the "Exiting visuals" tab: Try plays the effect without leaving
    q("#t_fx").click()
    ok(q("#leavefx").is_visible() and q("#fx").is_visible() and q("#try_portal").is_visible(), "the Exiting visuals tab shows both settings and the Try buttons")
    left = page.evaluate("window.__left")
    q("#try_portal").click(); page.wait_for_timeout(700)
    ok(page.evaluate("document.getElementById('ev-meet-host').shadowRoot.getElementById('fxc').style.display === 'block'"), "Try plays the effect")
    page.screenshot(path="/tmp/meet_try_portal.png")
    page.wait_for_timeout(1700)
    ok(page.evaluate("window.__left") == left, "Try never leaves the meeting")
    ok(page.evaluate("document.getElementById('selfv').style.transform") == "scaleX(-1)", "Try puts the video tile back")

    # a new page load never starts with consent already ticked
    page.evaluate("() => { window.chrome.storage.local.get = (k, cb) => cb({ evMeet: { consent: true, on: true } }); }")
    page.evaluate("() => { document.getElementById('ev-meet-host').remove(); window.__evMeet = false; }")
    page.add_script_tag(content=MEET_JS)
    ok(not q("#on").is_checked(), "live translation is off again on every page load")
    br.close()
print(f"meet panel OK ({n} checks)")
