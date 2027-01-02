EV AI 1.0.82 (build 122)

NEW
- The Meet panel has a new tab, "Exiting visuals": pick what happens when you leave the meeting (Snap, Portal, Suit up or Nothing), try each one without leaving, and pick the panel's own open / close effect. These two settings moved here from the caption settings.

CHANGED
- The Portal looks different: a ring of orange sparks with long curved trails streaming around a dark centre, with a glowing rim.

EV AI 1.0.81 (build 121)

NEW
- Live translation in the Meet panel can now LISTEN to the meeting: it understands what people say (any language Whisper knows, including Tamil and Hindi) and translates it, instead of reading Meet's captions. Switch Live translation on, choose "This tab" and tick "Also share tab audio" in Chrome's share box. The old caption mode is still there under "Translate from". Short pieces of audio go to EV, then to the free AI server's speech service; nothing is saved. Other people in the meeting are not told automatically.
- The free AI server has a speech-to-text route with its own daily allowance (default 2000 short pieces per signed-in person, 150 without an account). Redeploy relay/ai_proxy/index.ts to use it.

EV AI 1.0.80 (build 120)

NEW
- Only one EV AI can run at a time. Opening it again (or from the shortcut) brings the running copy to the front instead of starting a second one.
- When you press Leave call in Google Meet, YOUR video tile now plays an effect before the call ends: you turn to dust (Snap), step through an orange portal (Portal), or nano armour covers you and you fly away (Suit up). Choose it in the Meet panel under "When I leave the meeting" (or Nothing).
- The Meet panel's Snap, Portal and Suit up effects now play over the whole screen when it closes: Snap turns the panel to dust, Portal opens an orange ring it spins into, Suit up covers it in nano-tech armour and it flies away.

FIXED
- Ctrl+Alt+E (and Ctrl+Alt+Space) could stay dead after EV restarted or updated, because the old copy still held the keys for a moment. EV now keeps trying for a minute until it gets them.

CHANGED
- The free AI server now takes up to five Groq keys (GROQ_API_KEY and GROQ_API_KEY_2 to _5). Redeploy relay/ai_proxy/index.ts and add the new secrets to use them.
- Closing the EV window now always hides it to the system tray. The "Minimize to the system tray when closed" setting is gone. Quit from the tray menu.

