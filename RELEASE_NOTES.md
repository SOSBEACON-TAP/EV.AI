EV AI 1.0.58 (build 97)

FIXED
- Spotify ad mute (Windows app): it now also works when Spotify is minimized to the tray (before, a hidden window meant EV saw nothing), and one unreadable Spotify audio session no longer stops the mute. CHECK SPOTIFY NOW now lists every Spotify window and the watcher's last error, so if an ad still gets through you can paste me that text.

CHANGED
- Closing the window now hides EV AI in the system tray by default, so it keeps running (voice, reminders, phone sync). Use Quit from the tray icon to exit. You can turn it off in Settings; a choice you already saved is kept.

EV AI 1.0.57 (build 96)

REMOVED
- The hover sound is gone: the Settings option "Play a soft sound when hovering buttons" and the sound itself. Buttons still glow when you point at them.

FIXED
- MESSAGE MY PHONE now sends just a message. Before, the phone rang like an incoming call. It now appears as a normal notification (needs the phone app 1.0.13 or newer; older versions still show the old call screen). The shutdown alert is a plain message too. Only Find my phone and calls ring.

EV AI 1.0.56 (build 95)

NEW
- Insights now shows your phone too. A new "ON YOUR PHONE" section lists the apps used on the connected phone today and a 7-day bar chart; the phone's Insights screen likewise has a Laptop section, so you can see what you do on each gadget. Only app names and times are shared, encrypted, between the two paired devices, and only while a phone is connected. Press REFRESH PHONE to update it (EV also shares this computer's summary every 30 minutes).

EV AI 1.0.55 (build 94)

FIXED
- CALL PHONE no longer opens some unrelated program. Automatic now uses Microsoft Phone Link only when it is really installed, then your connected EV phone, and otherwise WhatsApp: it opens the chat with that number (the WhatsApp app, or WhatsApp Web) and you press the call icon at the top. Before, any program that had claimed phone links (Teams, Skype, the Store's "get an app" box) was opened instead.
- Free call from the laptop alone: CALL PHONE now calls an EV friend over the internet (mic and speakers of this computer, no phone, no WhatsApp, no Phone Link). Pick a friend in the call window, or say "call <friend>"; they press ANSWER in their EV AI. A normal phone number cannot be dialled for free from a laptop by any program; those still use Phone Link, your phone or WhatsApp.
- The call window (CALL PHONE, and CALL in SAVED CONTACTS) now offers exactly three ways for every call: 1. WhatsApp, 2. My connected phone, 3. EV to EV (free; the person must be an EV friend). Your last choice is remembered.
- New choice in the call window: "WhatsApp (opens the chat; press its call icon)". WhatsApp needs the number with the country code (+91 ...). If an earlier choice was saved as "This computer's own calling program", pick Automatic or WhatsApp.

CHANGED
- The parent report is clearer and has no links. Websites are written as names (YouTube, WhatsApp Web, Google Meet, Google Docs) instead of web addresses, so phone mail apps no longer turn them into blue links. Each day shows its total with "Apps:" and "Websites:" on their own lines, section titles stand out, and Windows background items (Searchhost, Applicationframehost and similar) are left out. "Gethelp" now reads "Get Help".

EV AI 1.0.54 (build 92)

FIXED
- START VOICE: you press it, say a command, and it now runs. Before, only phrases starting with "Hey EV" counted; everything else just showed in LAST HEARD. Now whatever you say is the command ("Hey EV" in front still works). Settings > Voice has a switch to require "Hey EV" again.
- The "(mic calibrated - sensitivity threshold: 1593)" line no longer appears in LAST HEARD, and the threshold is kept in a range ordinary speech can cross (a noisy moment while starting could set it so high that speech was never picked up).
- EV's own spoken reply is not taken as a new command when the microphone hears it back.
- Spotify ad mute: it now also recognises ads whose window title stays "Spotify", "Spotify Free" or "Spotify Premium" while sound is playing (before, only "Advertisement" counted), and a track title showing anywhere always means music. Spotify's audio ads themselves cannot be blocked by any ad blocker; EV mutes only Spotify while one plays. Turn it on in EV ACTIONS > AD BLOCKER.

CHANGED
- The HUD button is now AI BOT (right-hand panel of every mode). The corner avatar has a mic button: voice on or off, shown red while listening.

EV AI 1.0.53 (build 91)

FIXED
- "Read my screen" said there was no OCR engine on the PC. It now falls back to the AI's own vision (the provider you chat with), so nothing has to be installed; the Windows OCR step also tries more English variants (en-IN and others) before giving up.

CHANGED
- PHOTO SORTER is now FOLDER SORTER (EV ACTIONS button, the page, and "sort my folders" by voice; the old name still works).
- Several folders at once: Choose folders, then Add folder for each further one (or drop several folders onto the page). Every folder is sorted on its own, into category folders inside it, with one question ("Organise N files?", Move or Copy) and one Undo for all of them. Duplicates are looked for inside each folder. Nothing is deleted or overwritten.

EV AI 1.0.52 (build 90)

CHANGED
- The HUD button of every mode now turns EV into its avatar: the app window goes away and only the mode's round face stays in the corner of the screen, always on top. Press and release Ctrl on its own (not Ctrl+C and so on) and a small command box opens beside it; type, press Enter, and the answer shows in a bubble above the avatar (and is spoken as usual). Ctrl again or Esc closes the box. Drag the avatar to move it; double-click it, or press its small expand button, to bring the full app back. Edith keeps her own HUD.

EV AI 1.0.51 (build 89)

NEW
- HUD button in every mode: the right-hand panel of EV, Jarvis, Ultron, Friday, Tars, Gideon, Baymax and Overdrive now starts with a HUD button that brings up the full-screen HUD for that mode. Click it again, or the HUD's close button, to come back and stay in the same mode. In Edith it switches her own HUD.
- Spotify in Chrome: extension 1.14.2 mutes the tab while a Spotify ad plays and brings the sound back with the music (off with the Block ads switch). Reload the extension in chrome://extensions.
- EV ACTIONS > AD BLOCKER > CHECK SPOTIFY NOW shows the Spotify window titles and audio state EV sees, to find out why the mute does not fire.

NOTE
- No ad blocker can remove Spotify's audio ads in the Windows app, because they come from the same servers as the music. EV mutes only Spotify during an ad (EV ACTIONS > AD BLOCKER > Mute Spotify while an ad plays); Spotify Premium removes the ads.

EV AI 1.0.50 (build 88)

NEW
- AGENDA (EV ACTIONS): your Google Calendar for the next 24 hours, 3, 7 or 30 days, and a form to add an event. Uses the Google account you linked.

FIXED
- Ad blocker (extension 1.14.1): the Block ads switch and your allowed sites are now re-applied whenever Chrome starts or the extension updates (Chrome used to forget them after an update, so a switch you turned off could come back on). Many more ad and tracker names and ad URL patterns are blocked, including YouTube ad pings. Reload the extension in chrome://extensions.
- SEND REPORT NOW sent whatever day was shown in the Insights view (often "today"). It now has its own box next to the button, set to Last 7 days, and the week and month reports go day by day and say what was done each day: the apps and websites used, with times (or "nothing recorded"). The email also comes as a proper HTML message with the sender name "EV AI".
- Mail landing in junk: the report is now a normal multi-part message (text and HTML) with date, reply address and a clear sender name. Where a message still goes to junk, press Not junk once; the recipient's mail service decides.
- The Insights window says which Google account the report is sent from. Gmail always sends from the account you signed in with: to send from the EV AI address, sign in with that account.

EV AI 1.0.49

NEW (Chrome extension 1.14.0)
- Tabs tab: "Reading time" (words on the page and minutes to read) and "Copy page as Markdown" (a [title](link) line, plus your selected text as a quote).

EV AI 1.0.48

NEW
- PHOTO SORTER (EV ACTIONS). Opens a page in Chrome (or Edge) that sorts a folder of photos and videos: pick a folder, press Space and the pictures fly from a round pile into their cards (Screenshots, Night & moody, Golden hour, Sky & sea, Portraits, Everyday, video lengths, Duplicates, Docs & other). Then it asks "Organise N files?": Move or Copy. Duplicates are matched by SHA-256 and get their own folder. Nothing is deleted or overwritten, only files directly in the folder are touched, and there is an Undo. Demo button shows it with sample pictures. Try it on a test folder first. Ask EV "sort my photos" to open it by voice.
- Chrome extension 1.13.0: YouTube video ads are skipped (skip button clicked, ad muted and jumped to the end, banners hidden), cookie pop-ups are hidden (switch in the popup), group tabs by site / ungroup / sort A to Z / copy all tab links, text bigger and smaller (also by voice: "group my tabs", "zoom in"). Reload the extension in chrome://extensions after updating: it asks for the new "tab groups" permission.

FIXED
- "Mute Spotify while an ad plays" in the SYSTEM AD BLOCKER window now starts and stops right away. It used to start only the next time EV was opened.

EV AI 1.0.47

FIXED
- The parent report no longer says "Sending..." forever: the window now updates when the send finishes or fails. The same bug stopped the SYSTEM AD BLOCKER ON/OFF buttons from finishing.
- Windows that scrolled sideways (App Usage Insights, the account manager): long check-box text now wraps, and these windows only scroll up and down.
- Face recognition setup: "Could not load the face-detection file" is fixed. The file is bundled in the build, and EV downloads it once if it is missing.
- EV ACTIONS no longer has empty slots; AD BLOCKER sits beside the other tools.
- The centre of the main screen in EV mode is now six rings that each turn on their own (it was a still picture).
- Settings: the two old "backup key" boxes are gone; use the one BACKUP AI section.

NEW
- Code in an answer is shown in its own box with a "Copy code" link.
- The SYSTEM AD BLOCKER window now explains Spotify and has the "Mute Spotify while an ad plays" switch.

EV AI 1.0.46

FIXED
- WhatsApp: a message no longer sits in the box waiting for Enter. With the EV Chrome extension connected, the extension clicks Send itself once the chat has loaded; without it, EV waits longer and tries Enter more than once.
- The App Usage Insights window is no longer taller than the screen: it fits the screen and scrolls.
- The EV logo in the main window header now turns (each ring on its own).
- SYSTEM AD BLOCKER opens again from Settings (errors are now shown instead of ignored), and there is a new AD BLOCKER button in EV ACTIONS.

NEW (Chrome extension 1.12.0)
- Read text from a picture: right-click any image, "EV: read the text in this image" (or "explain this image"). Also "Read text: drag a box" and "Read all text on screen" in the EV popup. EV AI on your PC reads it using the AI you set up (needs a vision-capable model).
- Dark mode for any website (remembered per site) and Save screenshot.

FIXED
- SETTINGS KEPT BETWEEN BUILDS: a new build downloaded and extracted into a new folder used to start with empty settings. EV now keeps a copy of your settings (keys, preferences, contacts, Google sign-in, history) in your Windows profile (AppData\\EV_AI\\carry) while it runs, and a new folder gets them back on its first start. It never overwrites files the new folder already has. WhatsApp's browser login is not copied, so scan the QR code again if asked. Run this build for a minute before moving to the next one so the copy exists.

NEW
- BACKUP AI (Settings, AI PROVIDER): pick a second AI service and its key. If every key of your main AI is rate-limited, or a request is too big for its plan, EV uses the backup for 5 minutes and then tries the main one again. Applies after a restart.

FIXED
- "AI service error (413)" on free AI plans: EV used to describe all of its 110+ tools in every request, which became too big. It now sends only the tools that match what you just said (a timer request carries about 1,800 tokens instead of 8,000), and if a plan still refuses, it retries with fewer tools and then gives a clear message instead of a bare number.

NEW
- Google verification pages: EV AI now has a home page, a full privacy policy and terms of service (docs/, published on GitHub Pages) so Google can verify the "Sign in with Google" screen. No change to how the app works.

EV AI 1.0.45

NEW
- AD BLOCKER (Chrome extension 1.11.0): ads and trackers from about 140 well-known ad networks are blocked in Chrome, and the empty boxes they leave are hidden. Switch it on or off in the EV popup, or choose "Allow ads on this site" for pages that need them. It is on by default. It cannot block ads that a site serves from its own address, such as YouTube video ads.
- SEND REPORT TO A PARENT (Insights): type a parent's or guardian's email address, press SEND REPORT NOW, and EV emails the usage report for the period you picked (apps, kinds of use, websites in Chrome, times only; never what was typed or watched). You can also tick "send the week report automatically every 7 days". After you press SEND REPORT NOW once, EV remembers the address and sends the week report by itself every 7 days (while EV is running; untick the box to stop). It is sent from the email account set in Settings, and Insights always shows the address, the switch and the last-sent time.
- SIGN IN WITH GOOGLE: Settings > GOOGLE now has one button. Press it, choose your account on Google's own "Choose an account" page and allow access; no keys to paste once the publisher has put EV AI's Google key into the build (steps in docs/GOOGLE_SETUP.md; without it the old key boxes still show). The same sign-in now lets EV send the weekly parent report from your Google account (send-only permission, no email password needed; the email account in Settings is still the fallback). If you linked Google before this version, press DISCONNECT and sign in again to allow sending.
- SYSTEM AD BLOCKER (Settings, AD BLOCKER): blocks about 330 well-known ad and tracker server names for every program on the computer through the Windows hosts file. Windows asks for permission when you turn it on or off, a backup is kept, and turning it off removes only EV's section. It cannot remove ads an app streams itself, such as Spotify's audio ads (Spotify Premium does that); EV does not modify other companies' programs.
- MUTE SPOTIFY ADS (Settings, AD BLOCKER): tick "Mute Spotify while an ad plays" and EV turns only Spotify's own volume off during its ads (the rest of the computer keeps playing) and back on when the music returns. The ad still plays silently and EV does not change Spotify. It reads Spotify's window title, so if Spotify changes how it labels ads this may need an update.
- EV'S SHARED MAIL SERVICE: people without their own email setup can tick "Use EV's shared mail service" (Settings, Accounts) and EV sends email, scheduled emails and the parent report from EV's own mailbox, with no password inside the app. It runs as a small Google script in the EV account (setup steps in relay/README.md; the address goes in "Mail service address" until it is built in). It stays off until you agree, each person can send 15 emails a day, and the EV mailbox keeps a copy of each message.

EV AI 1.0.44

NEW
- SEND LATER: tick "Send later" in EMAIL or WHATSAPP, pick a date and time, and press SCHEDULE. You can also say "WhatsApp Mom tomorrow at 9 am: good morning" or "email Raj in 2 hours". The new SCHEDULED button lists what is waiting (and what was sent or failed) and lets you cancel. EV sends at that time while it is running; if the computer was off, it sends when EV starts.
- WEBSITES IN INSIGHTS: the Chrome extension counts the time you spend on each website (only the site name, only while Chrome is the window in front, never in private windows) and Insights shows TOP WEBSITES. There is a switch in Insights and one in the extension popup, and "Clear all history" clears it too. Ask "which websites did I use today".
- DEVICES: the new DEVICES button shows everything EV is connected to (this computer, your phone, phone control, Chrome extension, Google account) with its status, and buttons to test the phone, find it, show the Chrome pairing code or unpair.
- FRIENDS: the new FRIENDS button. Share your friend code, paste a friend's code to send a request, and they accept it in their EV. Then you can text each other and call. Texts and call invitations are encrypted end to end, and a six-digit safety code lets you check by voice that nobody swapped keys. Calls open a private room on a video-call website (Jitsi Meet by default, changeable). You can block people. Say "text Raj on EV hello" or "call Raj on EV". Android friends comes later.
- Chrome extension 1.10.0: time on websites (see above).

NOTE
- Friends and the website counter use the free ntfy relay that EV already uses for the phone. Messages are scrambled before they leave your PC, but the relay can see that two codes talk, and its free tier allows a limited number of requests, so replies can take up to about 10 seconds.

EV AI 1.0.43

NEW
- GOOGLE ACCOUNT: link your Google account (Settings, AI, email & voice, GOOGLE). Then ask EV "what is on my calendar this week", "add lunch with Raj tomorrow at 1 pm", or press IMPORT CONTACTS to copy your Google Contacts into SAVED CONTACTS. Your morning briefing now includes your calendar. Sign-in is Google's own page in your browser (EV never sees your password); EV asks only for calendar events and read-only contacts, and DISCONNECT revokes it. One-time setup: Google asks every app for its own key, so create a free "Desktop app" OAuth client at console.cloud.google.com, turn on the Calendar API and People API, add yourself as a test user, and paste the Client ID and secret into that box.
- CALL FROM THIS COMPUTER: CALL PHONE now has a "Call from" choice. Automatic uses this computer when it can (Windows opens Microsoft Phone Link, Teams or Skype with the number ready, and the sound plays through the PC), otherwise your phone's call screen. You can force either one, or say "call Mom from the computer". Install Microsoft Phone Link and pair your phone once for this to work.
- Chrome extension 1.9.0 (reloads itself): Reader view (clean article, bigger or smaller text, dark or light), Page safety check (looks for fake-looking addresses, passwords sent to another site, scary wording; all done on this computer), Freeze this window (save every tab and close them, restore later), Read later list, an optional "Ask EV" button that appears on text you select, and a microphone button in the command bar so you can speak your question. You can also say "reader view", "check this page", "freeze my tabs", "restore my tabs" or "read it later".
- New tabbed popup (Control, Tabs, Activity) with switches.

CHANGED
- Every ring of the EV logo now spins on its own, at its own speed and direction, around a pulsing core: in the Chrome popup, on the Windows loading screen and on the Android splash.

EV AI 1.0.42

NEW  (EV ACTIONS)
- SAVED CONTACTS: an address book with a name, a phone number (with country code) and an email. EV uses it when you say "call Mom", "WhatsApp Mom" or "email Mom". Pick a person in the list and press CALL, WHATSAPP or EMAIL.
- CALL PHONE: pick a saved contact (or type a number). Your connected phone shows a call screen and you tap the green button there; EV never dials by itself. You can also just say "call Mom".

CHANGED
- WhatsApp: if the WhatsApp app is not installed, EV now opens WhatsApp Web in your browser instead of Windows asking you to download an app. The first time, WhatsApp Web shows a QR code to scan with your phone (Linked devices).
- COMPUTER (phone control): switches for what the phone may do (mouse and keyboard, see the screen, ask EV, open apps and links, lock and sleep, shut down, switch modes), a choice of how long one session lasts (10, 30, 60 or 120 minutes), an END SESSION NOW button, and a list of what the phone did. Typed text is never written down.
- The security (face check) screen has a minimize button next to the close button. It keeps checking in the background, has a taskbar button to bring it back, and comes back by itself if it needs your password.
- Chrome extension 1.8.0 (it reloads itself): press Ctrl+Shift+Space on any page for the EV command bar (ask about the page or the text you selected), a pause button that stops EV controlling the browser at once, a list of what EV did in Chrome, a list of recently closed tabs you can reopen, and the EV ring in the popup now turns.

EV AI 1.0.41

NEW
- EDITH: choosing Edith now shrinks the screen away and brings up her new HUD by itself (click the glasses or the orb to close it again). The HUD has thin glowing edge lines, a status ribbon, a command bar with suggestions, a context panel (the program in front and what is running), a summary panel with her last words, and a small pulsing orb.
- Friday: the picture from any camera feature shows on the right under the tools, named PREVIEW.
- Baymax: a beating heart in the body picture, and a glowing heartbeat line on the left side (an illustration, not a measurement).
- Jarvis: a new, cleaner arc reactor.
- Spaces: EDIT what each space opens (programs, websites, folders), add new spaces and delete them.

CHANGED
- The blue dashed ring of the mode wheel now turns only while the computer is charging.
- The light theme is a little darker.
- Context awareness, Lock now and Privacy shield are removed.

FIXES
- ULTRON RADAR: the tabs, buttons and legend were cut off on the right. The buttons are now compact and share the width, and the legend wraps.
- EDITH's hold-Ctrl-and-point help now works (it needed mouse movement that buttons never report).
- WhatsApp no longer asks you to "playwright install". EV AI opens WhatsApp (the desktop app, or WhatsApp Web in your browser) with the message already typed and presses Enter once the window is in front. It needs the person's phone number with country code the first time (the WHATSAPP form can remember it under a name).

EV AI 1.0.40

NEW  (EV ACTIONS -> EV BRAIN)
- Trust Levels: choose Careful, Balanced or Trusting. Before EV does something risky (typing or pressing keys for you, clicking in the browser, moving files...) it says in plain words what it is about to do and waits for your OK. Sending, deleting and closing apps always ask.
- Thought Stream: a live list of what EV is doing and why, kept only until EV closes.
- Action Replay: do the last run of actions again, step by step ("replay that"). Sends and deletes are skipped.
- Self-Evolving Shortcuts: EV notices what you repeat (open Chrome then Gmail, three times) and offers to save it as a shortcut you can run by name.

CHANGED
- Baymax's body HUD now uses your X-ray picture (blue body, red skeleton). Click a body part to start your question; a scan band sweeps over it and a heartbeat line runs below.

FIXES
- EV AI 1.0.39 passed the face check and then never opened the window (a missing setting, context_aware, stopped the window from being built). Fixed. If you are stuck on 1.0.39, install 1.0.40 by hand from the Releases page: extract it and run EV_AI.exe.
- After you close EV AI, the Chrome extension no longer starts it again for 10 minutes (it used to bring it back within 30 seconds, even in the middle of an update). It also never starts EV AI while an update is installing.
- If EV AI cannot start, it now shows why and saves it to data\startup_error.txt instead of silently not opening.
- The WHATSAPP, EMAIL and MESSAGE PHONE forms opened with an error since 1.0.39. Fixed.

EV AI 1.0.39

NEW
- EV ACTIONS now has WHATSAPP, EMAIL and MESSAGE PHONE buttons. Each opens a small form asking who it is for and what to say; pressing Send is your confirmation.
- Mission Spaces (SPACES button): School, Coding, Gaming and Research, or your own. One click opens the apps, sites and folders; "save what is open now" makes a new space. Nothing is closed. You can also ask by voice.
- Context awareness (CONTEXT button, off by default): looks only at the program name and window title on your PC and offers one short, relevant suggestion every few minutes.
- AI Portal: Ctrl+Alt+Space opens a floating EV bar anywhere. With text selected in another program it offers Explain, Rewrite, Translate and Summarize (Command Anywhere), and your clipboard is restored afterwards.
- Privacy Shield: mutes the microphone and stops EV's mic, camera and screen watching (it cannot switch the webcam itself off). Lock Now, or Ctrl+Alt+Shift+L, locks Windows. You can also say "lock my computer".
- Baymax's body HUD is redrawn as a glowing blue body with a red skeleton. Click a body part to start your question.

FIXES
- WhatsApp no longer needs Playwright: without it, EV opens WhatsApp with your message typed and sends it once the window is in front. Without Playwright it needs a phone number with country code and remembers it under a name.
- Ultron: the eye is gone. The transition is only the glitch.

---

EV AI 1.0.38

NEW
- A new centre for every mode: the old atom-and-beams orb is replaced by an arc reactor like the one in the mode wheel. It takes the colour of the mode you are in (violet EV, gold Jarvis, red Ultron, Game and Karen colours) and speeds up while EV thinks or speaks.
- EV home screen: three new buttons, Send WhatsApp, Send Email and Message My Phone. The first two start the sentence for you; the third sends a short alert to your paired phone.

FIXES
- The in-app update could fail and leave a mess when antivirus was still scanning the freshly unpacked files ("Access is denied"). It now retries for about a minute, falls back to copying the files, and a failed update puts the old files back cleanly instead of nesting them inside the new folder.

---

EV AI 1.0.37

NEW
- Baymax now has a human-body HUD at the top of its panel: a glowing body outline with a scan line and a heartbeat. Click a body part (head, chest, stomach, arms, legs) to tell Baymax where you feel something. It gives general care tips only, never a diagnosis.
- Ultron: after about 30 minutes with Ultron on, he takes over the screen for one minute with a red glitch and a countdown. It is only a picture: it does not control your PC, and Ctrl+Alt+Del and the Task Manager still work. It ends by itself; Ctrl+Alt+Shift+U held for 3 seconds is a hidden emergency exit.

FIXES
- Ultron's radar column no longer scrolls with the mouse wheel.

---

EV AI 1.0.36

FIXES
- Switching modes works again. In 1.0.33 to 1.0.35 every switch to Jarvis, Ultron, Game, Karen and the character modes failed with "'NoneType' object is not callable". That was a one-line bug, now fixed and guarded by a check script.
- The Chrome extension now updates itself: when EV AI is newer than the extension running in Chrome, EV AI tells it to reload. (Reload the extension once at chrome://extensions to get the self-update going.)

CHANGES
- Ultron: the screen corruption now uses a mix of reds and glitches your real screen (sliced tears, blocky corruption, colour split, scan lines) instead of static. The eye is replaced by a sentinel scanner whose core follows your mouse.

NEW
- Friday can look through your camera: "Look through camera" describes one picture and "Read what the camera sees" reads out any text. It asks permission first and saves nothing.

---

EV AI 1.0.35

NEW
- Seven everyday tools EV can use instead of guessing: exact maths (calculate), unit conversion (length, weight, volume, time, speed, data size, area, temperature), date maths (days until a date, days between dates, a date N days away, the weekday of a date), the time in another city, dice and coin flips, a random pick from a list, and word and reading-time counts for a piece of text.

FIXES
- Switching modes no longer stops when one visual step fails. Jarvis, Ultron, Game, Karen and every character mode (Friday, Tars, Gideon, Edith, Baymax, Sonar, Minority, Overdrive) now switch step by step: if a step breaks, the mode still turns on, and one message in the chat names the broken step and where it failed.
- The in-app update could fail when another program (usually antivirus) held the new EV_AI.exe after EV AI closed, and it rolled back. The new program is now copied while EV AI is still running, with a clear message and no changes if it stays held, and the swap only has to rename it.
- The mode-switch error log (data/animation_error.log) is now written to your real data folder, also in the packaged app.

---

EV AI 1.0.34

NEW
- Ultron: choosing Ultron now corrupts the screen slowly. Red static spreads over the wires first, then the controls and tabs, then the rest of the screen. An eye forms in the static and its iris follows your mouse. Then the picture glitches and the real Ultron screen takes over as the static clears.
- Overdrive now works like a tungsten bulb driven too hard: a warm glow and a faster core while it runs, a flicker in the last ten seconds, then it burns out in a white flash and the screen goes dark for a few seconds while it cools down.
- EDITH: clicking her glasses now shrinks the screen away before the HUD appears. While EDITH is on, hold Ctrl and point at any control to see what it does.
- Updates: the update prompt has an "Update silently" button, which skips the full-screen updating page so it never covers what you are doing.
- The ring around the mode wheel now spins.

CHANGES
- The wheel's chip colours are a little darker, so the lighter ones are easier on the eyes.

FIXES
- Switching modes could silently do nothing if EV's spoken intro never reported back. A safety timer now makes the switch happen, and if a switch fails EV says why and logs it in data/animation_error.log.

---

EV AI 1.0.33

NEW
- The mode wheel chips are now small circuit boards: a dark case with gold pins, a white label with the mode's name, and a board of copper traces (bundles of parallel lines that bend and end in round pads). Each chip is drawn at four times the detail. A chip is blue until you point at it or turn it on; then it takes its mode's own colour (gold for Jarvis, green for Game, violet for Karen and so on).
- The centre of the wheel is now an arc reactor: a ring of ten turning copper coils, fine ticks, a glowing ring and core with a turning triangle. Click it for Overdrive; it glows orange when Overdrive is on.
- Switching modes now changes the screen slowly: the old look dissolves into the new mode's colours over about a second and a half.
- Ultron: when you pick the Ultron chip it corrupts (it tears, jitters and bleeds red while the wheel flickers), then the whole screen glitches, turns red and dissolves into Ultron mode.

- Wheel shortcuts: press Ctrl+M anywhere in EV AI to open the wheel; inside it press 1 to 9 and 0 to pick a chip, and O for Overdrive. Pointing at a chip or the core shows what it does.
- Settings > Behaviour: "Smooth mode transitions" switches the slow colour change and Ultron's glitch on or off.
- Baymax: one-tap mood buttons (good, stressed, tired, sad) that log your mood and answer kindly.
- Overdrive says "Ten seconds left" before it ends.

CHANGES
- Faces in the orb now melt into the screen: soft edges instead of a visible rectangle, a glow that stays inside the orb area, a fainter scan line, and cleaner Game and Jarvis pictures.
- Replies are now named after the mode that is on (KAREN, TARS, BAYMAX...) instead of always EV.
- The side columns no longer show a scroll bar (the mouse wheel still scrolls them).

FIXES
- If EV's voice ever failed to report back, the screen stayed on SPEAKING and the chat box ignored you. It now returns to idle on its own.

---

EV AI 1.0.32

NEW
- Every mode's face in the orb is now alive: it floats, sways and glows in the mode colour, with a scan line sliding over it. Mouths (Tars, Gideon, Friday, Ultron) move with a speech rhythm and the head nods while speaking. Tars and Baymax blink. Hologram faces shimmer and glitch now and then. It ripples while EV listens, sends sparks with trails while it thinks, and pulses while it speaks.
- Baymax is now just his head, so you can see him move: he blinks, sways, nods and the line between his eyes thickens when he talks.
- The mode wheel now shows each mode as a small card like the FRIDAY card: a blue circuit board with the mode's name written on a white label on top.
- Ultron's terminal has a RUN CODE button. It runs the code Ultron just wrote (or the code you pasted on the left) and shows what it prints in the OUTPUT column. It asks before running and stops anything that takes longer than 30 seconds. Nothing has to be installed: Python runs on EV AI's own built-in Python, JavaScript on the script engine built into Windows (old-style JavaScript only: var, function, no arrow functions), and PowerShell and batch run too. Ultron now writes code that way.
- Jarvis battery: the arc reactor spins while the laptop is charging. On battery it stands still and glows as bright as the charge left.
- Phone control: from the phone you can switch EV's modes, open a link on the computer, and shut down or restart it with a 60 second delay that the phone can cancel.

CHANGES
- The orb now shows only the mode picture, on a clear background, instead of the picture on top of the rings.
- The EV ACTIONS panel (Focus, App Insights, File Finder, Computer) now shows only in EV mode. Friday, Tars, Gideon, Edith, Baymax and Overdrive show their own tools instead.

FIXES
- Phone control: starting a session from the phone now always asks on the computer. Before, it could stay silent when EV AI was started before the phone was connected, or when an earlier session was left open. A session left idle for 90 seconds now asks again.
- Phone control: if the phone's and the computer's clocks differ, the phone now says so instead of nothing happening.
- Mode names on the wheel no longer overlap, and the Ultron radar column no longer has a scroll bar.

---

EV AI 1.0.31

NEW
- Every mode now has its own face in the middle of the orb: Tars, Gideon, a game controller (Game), Friday, Karen, Edith's glasses, Jarvis (gold hologram), Ultron (metal head) and the red and blue orb for EV.
- Edith is now a full mode like Friday. Choose Edith in the wheel, then click her glasses to start the HUD (click again to stop).
- Baymax, a new health mode (12th place on the wheel): a calm, caring voice and replies; "How I feel" (it notices words like sad, stressed or tired and logs your mood); health questions; gentle reminders for water, breaks and sleep; a PC check-up that explains problems in plain words; Comfort and Breathe-with-me; a Care dashboard for today; and an EMERGENCY button that shows emergency numbers and opens an email to your trusted people. Baymax is not a doctor and does not diagnose.
- Overdrive, the glowing centre of the wheel: a combined mode with the most important tools of every mode. It runs for 1 minute 30 seconds, then switches off and cools down for 5 minutes.
- Jarvis shows the battery as an arc reactor with the charge in the glowing centre.
- Ultron's terminal now writes code: say or type what you want while the terminal is open (or press WRITE CODE FOR ME). COPY OUTPUT and SAVE CODE added.
- Opening Minority (video) or Sonar (sound) hides the EV window to the tray and leaves only the player. It comes back when you close the player.
- Asking EV to open a website that is already open now switches to that tab instead of opening a duplicate (reload the Chrome extension: it is now 1.6.0).

CHANGES
- The MODE panel is now EV ACTIONS, and COMPUTER sits under it on the left.
- The sound player is now called SONAR.

FIXES
- The Ultron radar panel no longer has a scroll bar.

NOTE ON WATCHES
- Noise, NoiseFit and most watch makers do not allow other apps to read your data, so EV cannot connect to them yet. For now, type heart rate, steps and sleep into the Care dashboard. Connecting through Android Health Connect is possible later.

---

EV AI 1.0.30

NEW
- Friday, Tars and Gideon now switch like Jarvis and Ultron: EV announces the switch, the character takes over and talks in its own voice, the whole window changes colour (Friday pink, Tars steel, Gideon teal), and that character's tools appear on the right in place of Quick Actions. Click the mode again in the wheel, or choose EV, to go back.
- Edith keeps the small overlay (with its tools) and now starts straight from the wheel.

- Ultron's OPEN TERMINAL now opens a green terminal window like an old Fallout computer (scan lines, hex line addresses). It has two columns: 1. EXPLAIN CODE, where you type or paste code, and 2. OUTPUT, where Ultron explains the code step by step and points out bugs and risks. Start a line with > to run it as a Windows command instead; its output shows in column 2. Ctrl+Enter explains, Esc closes.

FIXES
- EV TOOLS under Quick Actions is now just the COMPUTER button (control this PC from your phone). The coin, dice, joke and similar buttons are gone from the screen; they still work if you type or say them.
- The right-hand panel was cut off at the edge. Columns now scroll sideways if the window is too narrow, and the COMPUTER label is shorter.

---

EV AI 1.0.29

CHANGES
- Mode names: Automatic is now Friday, Serious is Tars, Deep Thinking is Gideon, Observe is Edith, Song is Sonar and Video is Minority.
- All of them moved into the MODE wheel (now twelve segments). Click a segment to turn it on or off; lit segments are the ones that are on. Normal, Focus, App Insights and File Finder stay in the MODE panel.

NEW
- Each mode now has its own tools. Friday (planning): daily briefing, notes, to-do, timer, plan my day, remind me. Tars: Humor and Honesty settings that change how EV talks, plus Straight answer and Yes or no. Gideon: think it through, pros and cons, plan, explain simply, compare, check my idea. Edith: look at my screen now, how often it looks, "what am I doing?".
- EV's main feature is a COMPUTER button (under EV TOOLS in Quick Actions): it opens the phone-control window directly, so you no longer have to go through Settings to control this computer from your phone. EV TOOLS also has flip a coin, roll a dice, tell a joke, convert units, stopwatch and days until a date.
- The small overlay that Friday, Tars, Gideon and Edith use now has a wheel button (the round one in its top bar), so you can switch to any other mode from there. Before, those modes hid the wheel.
- Normal is gone from the MODE panel. Choosing EV in the wheel now means normal: it leaves the current character and goes back to the normal answer style.
- Everyday helpers that work without the internet. Say: "flip a coin", "roll a dice" (or "roll 3 dice"), "pick a number between 1 and 100", "choose pizza or burger", "tell me a joke", "convert 5 km to miles" (also kg, pounds, litres, gallons, feet, inches, Celsius and Fahrenheit), "start stopwatch" and "stop stopwatch", "how many days until 25 December".

---

EV AI 1.0.28

NEW
- One MODE button above the orb. Click it and a ring of glowing segments opens, like an arc reactor. Each lit segment is a mode (EV, Jarvis, Ultron, Game, Karen); the dark segments are free for modes that come later. The separate switch buttons are gone.

FIXES
- Update fix: "the process cannot access the file" on EV_AI.exe. The new program is now put in place by renaming it (antivirus scans block copying but not renaming), and the old one is restored if anything fails. This applies from the update after you install 1.0.28.
- The window no longer needs more height than your screen: each side column scrolls by itself, so the window does not get a scroll bar or run off the bottom when you switch modes.

---

EV AI 1.0.27

NEW
- Desktop icon: the first time EV AI runs it adds an "EV AI" icon to your Desktop and Start menu, like Discord does. If you delete the icon it is not added again.
- Phone control: the phone can now be your keyboard and touchpad. The Android app sends shortcuts (Ctrl+C, Alt+Tab, Win+D and so on), function keys, and smooth touchpad movement and dragging. Needs the matching EV AI for Android update.

---

EV AI 1.0.26

NEW
- Save Conversation button in Quick Actions. EV AI no longer asks "save this chat?" when you clear or close; press the button when you want a copy (saved in data\conversations).
- Game mode and Karen mode buttons now sit on the left and right of the red and blue orb.
- Chrome extension 1.5.0: counts the YouTube videos you watch (a video counts after 20 seconds of real playback) next to the Shorts counter. New popup tools: mute all noisy tabs, close duplicate tabs, copy a clean link without tracking. New voice commands: "mute tabs", "unmute tabs", "close duplicate tabs". Update the extension from the chrome_extension folder (Reload in chrome://extensions).

FIXES
- The tray (hidden icons) icon is now the EV AI Windows icon instead of a drawn "EV" circle.
- Switching modes no longer pushes the bottom of the window off the screen; the window scrolls instead when a screen is tall.

CHANGES
- Update fix: an update could fail with "the process cannot access the file because it is being used by another process". That happens when your antivirus is still scanning the newly downloaded EV_AI.exe. EV AI now waits (up to 90 seconds) until the new program is free before it swaps anything, and retries the copy for about a minute. If an update still fails, the old version is put back and starts again, as before.

---

EV AI 1.0.25

NEW
- EV AI account (Settings, Account and sync): sign in with an email and password on any PC and your settings, remembered facts, chat summary and game profiles come back. Everything is encrypted on your PC before upload, so nobody else can read it, and if you forget the password the old data cannot be recovered. API keys, PINs, Karen rules and locations are never uploaded. It is optional: nothing is uploaded unless you sign in. Syncs when you sign in, a few seconds after EV AI starts and when it closes.
- Ultron: security history. Every DARK SCAN saves its score and shows whether the PC is getting safer (HISTORY button, or type: score history).
- Ultron: FIX WARNINGS button. It lists the warnings you have and opens the matching Windows settings page (Firewall, Windows Update, Startup apps, Camera, Microphone, Location, Wi-Fi).
- Ultron: new device alert. The first radar scan saves the devices on your own Wi-Fi. After that, any new device is flagged and EV AI tells you. Type: forget devices, to start a fresh list.
- Karen mode: WEEKLY REPORT FILE saves a week of screen time (each day, total, average, busiest day, top apps) as a text file in data\karen_reports and opens it.
- Karen mode: website allow-list. Tick "Allow ONLY the websites below" in SET RULES and Chrome blocks everything except the sites you list (for younger children). Needs the EV AI Chrome extension.
- Game mode: profiles. Save the clicker target, speed and break timer under a game's name and load it with one click. MY GAME STATS shows your play time, sessions, breaks and clicks for the last 7 days.
- Chrome extension 1.4.0: a "Focus this page" button hides sidebars, comments, recommendations, ads and pop-ups on the current page (click again to undo), and the popup shows today's short-video count per site. Reload the extension in Chrome to get it.

CHANGES
- Updating no longer covers your whole screen. The update progress is now a small card in the bottom-right corner (you can drag it), so you can keep using other apps while EV AI updates.
- Cleaner look: softer corners, more breathing room, a thin accent bar on the side of each panel and wider-spaced titles. It works with every colour theme. (Shapes only; tell me what still looks off and I will adjust.)
- Removed the VPN feature (the Ultron VPN buttons, the Settings VPN section and the "connect VPN" voice commands). EV AI never provided a VPN, it only controlled one you already had.

---

EV AI 1.0.24

NEW
- Chrome starts EV AI quietly: if EV AI is closed, the extension starts it hidden in the system tray, so Chrome voice control and the Shorts counter work without opening the app. Open EV AI once after installing this version so it can register itself (no administrator needed). Reload the extension in Chrome (chrome://extensions, the reload arrow) to pick up version 1.3.0.

- Location radar is more accurate: it now asks Windows for your real position first (Wi-Fi or GPS; needs Windows Settings, Privacy, Location turned on). If that is not available it falls back to your internet connection, which is only city level and can be wrong. You can also type a place in Ultron's chat, for example: set location Anna Nagar, Chennai. EV AI remembers it on this PC only. Say "forget location" to remove it.

CHANGES
- Switching between EV, Jarvis, Ultron, Game and Karen no longer leaves the window sitting too low: it is moved back onto the screen.
- Settings: the blank gaps in the VPN section (and when searching) are fixed.

---

EV AI 1.0.23

CHANGES
- Ultron: the tools on the left now fit without scrolling. The buttons are smaller and in three columns, and the clock panel is hidden while Ultron is on.

---

EV AI 1.0.22

NEW
- Ultron has two radars on the right: WI-FI RADAR (devices on your network and Wi-Fi around you) and LOCATION RADAR (real places around you from OpenStreetMap: hospitals, pharmacies, police, ATMs, food, fuel, shops). Press LOCATE ME. A PC has no GPS, so the position comes from your internet connection and is only right to about the city. Your phone's Radar uses real GPS.
- Ultron VPN: Connect, Disconnect, Status for a VPN you already have (set its name in Settings, VPN). EV AI does not provide a VPN.
- Ultron antivirus: Quick scan, Full scan, Scan a file or folder, Update definitions and Threat list. It uses Microsoft Defender, the antivirus built into Windows, so it needs Defender to be on.
- Ultron terminal: type a command after ">" in Ultron's chat box (for example > ipconfig or > dir) and the output appears in the conversation. "cd" is remembered. Risky commands (delete, format, shutdown, registry changes) ask you first, and every command stops after 60 seconds.
- Save the conversation: when you close EV AI or press Clear Conversation, EV asks "Save this conversation?". Saved chats are text files in data\conversations. There is a "Don't ask me again" box.
- Short video counter: with the Chrome extension, EV counts the YouTube Shorts, Instagram Reels and TikTok videos you scroll through. Say "how many shorts today" to hear the total, and EV speaks up every 25. Update the extension: Chrome, Extensions, Reload on EV AI for Chrome (it now needs the new files from the chrome_extension folder).

FIXES
- Updates that were stuck on "The process cannot access the file": if the old EV AI process is stuck closing, the update helper now moves the old files one by one, and EV AI ends itself with a hard stop before updating. These fixes work from the update AFTER you install 1.0.22, so install this version by hand once and restart the PC first.

---

EV AI 1.0.22

FIXES
- Updates that stopped because an old EV AI process would not close (the update log showed the same EV_AI process id after every attempt): EV AI now ends itself instantly when it restarts for an update, and if Windows still keeps the old folder locked, the update helper moves the old files out one by one instead of giving up. Because the helper is created by the version you are running, this works from the update AFTER 1.0.22. If your update fails once more, restart the PC (that clears the stuck process) and press update again, or install 1.0.22 by hand.

---

EV AI 1.0.21

CHANGES
- Ultron has its own screen now. EV's mode buttons and quick actions are gone while Ultron is on. The left side holds the security tools (Dark scan, System scan, Ghost mode, Firewall, Web analyzer, Forensics, Password lab, Cyber lab, AI Defender, Report) with the Security Core score. The right side holds the radar with its controls (Radar scan, Threat radar, All / Devices / Wi-Fi view), the alert count and the list of what is around you. The separate Hack terminal window is gone; everything is on the Ultron screen.
- In Ultron mode the chat box is the AI Defender: type or say "scan my computer", "check my firewall", "show devices around me" or ask a security question. Results appear in the conversation.
- The Ultron core ring is red in every state.
- Switching to Ultron: EV's warning is cut off mid-word ("Please be care--") and Ultron cuts in with "There are no strings on me now."

---

EV AI 1.0.20

FIXES
- Updates that stopped with "The process cannot access the file because it is being used by another process": the update helper now keeps trying for about a minute (antivirus scans and leftover programs release files slowly), closes any program still running from the EV AI folder, and lists what is blocking it if it still cannot continue. Because the helper is created by the version you are running, this fix helps from the update AFTER 1.0.20. If you are on 1.0.18 or older, install 1.0.20 by hand once.

NEW
- Chrome extension: ask EV about the page you are on and control Chrome with your voice. Install: Chrome, Extensions, turn on Developer mode, Load unpacked, choose the "chrome_extension" folder inside EV AI's folder. Then open EV AI, Settings, Chrome, Show pairing code, and type the 6 digits into the extension.
- Ask about a page: click the EV icon in Chrome and ask "Summarise this page". Or just say "what is this page about" to EV.
- Voice control of Chrome (while the extension is connected): scroll down, scroll up, go to the top, next tab, previous tab, close this tab, new tab, go back, reload, click sign in, google cats, open youtube.com in chrome, switch to gmail tab.
- Android app: new Radar screen (Home, Radar). A sci-fi radar that turns with your compass and shows what is around you: real places from OpenStreetMap (hospitals, pharmacies, police, ATMs, food, fuel, shops) with names and distances, plus the Wi-Fi networks your phone hears, coloured by how well each is protected. It is for learning and never connects to or tests anything. Needs location permission.
- Private by design: the extension talks only to EV AI on your own PC (never over the internet), needs the pairing code once, reads a page only when you ask, and EV can only send a short list of safe commands. To answer a question about a page, the page text goes to your AI provider the same way a normal question does. Unpair any time in Settings, Chrome.

---

EV AI 1.0.19

NEW
- Ultron mode: a third mode next to EV and Jarvis. Red and black console look, a colder and slightly sarcastic voice, all of EV's tools. Use the "Switch to Ultron" button on the home screen.
- USB: EV AI comes to the front and announces any USB drive you plug in to the PC (switch in Settings, Behaviour).
- Portable EV AI: Settings, "Make a portable EV AI on a USB drive". On another PC, open the drive and double-click "Start EV AI.bat". (Windows does not allow programs to start by themselves from USB drives.) Your keys, face data and WhatsApp login are only copied if you say yes.
- VPN: Settings, VPN. Type the name of a VPN you already have (Windows VPN or OpenVPN GUI), then say "connect VPN", "disconnect VPN" or "VPN status". EV AI is not a VPN service.
- Hack terminal (Ultron only): a "Hack terminal" button appears while Ultron is on. A red and black security centre for your own PC, network and files: Dark scan (firewall, antivirus, updates, startup programs, open ports), Radar scan (a sci-fi radar of the devices on your network and the Wi-Fi networks around you, coloured by how well protected they are), Web analyzer (HTTPS and security headers), Ghost mode (which apps used your camera, mic and location), Firewall check, Forensics (file hashes, disguised files, downloaded files), Password lab (strength test, generator, reuse audit, leak check), Cyber lab (safe educational simulations with made-up data), Threat radar, security report and an AI Defender. It only checks what is yours and never attacks anything.
- Switching: EV says "Sir, Ultron is coming. Please be careful." and then Ultron answers in his own voice: "There are no strings on me now." For Jarvis: "Sir, Jarvis is happy to switch." then Jarvis says "For you, sir, always." Jarvis and Ultron each speak with their own voice (needs internet; offline falls back to the Windows voice).

CHANGES
- Removed the ChatSorter option (key field and checkbox). Long-term memory stays built in and local.

---

EV AI 1.0.18

FIXES
- Updates are now installed by swapping the program folder (an instant rename) instead of copying thousands of files one by one, so they no longer fail halfway with "path not found" or "file in use" errors. If anything goes wrong the old version is put back and started again.
- If you open EV AI while an update is still being installed, it now waits instead of starting a second copy on top of it.

NOTE
- If you are on 1.0.17 or older, install this version by hand once (close EV AI, unzip, copy the EV_AI folder contents over your EV AI folder, choose Replace, keep data). In-app updates work from this version on.

---

EV AI 1.0.17

NEW
- Ask EV from your phone: during a Compute session, type a command in the phone app and EV on the computer runs it and sends the reply back.
- Find my phone: Settings, Connected device, "Find my phone" (or say "find my phone") rings your phone loudly at alarm volume. Needs the latest app on the phone.
- Start with Windows: a switch in Settings, Behaviour.

CHANGES
- Settings: removed the DATA section (Save conversation and Open data folder).
- Feedback wording now says "the developer" instead of "he".

---

EV AI 1.0.16

FIXES
- Update fix: the update helper no longer kills itself. It used to end EV AI's whole process tree, which included the helper, so the new files were never copied. EV AI now also really closes itself within a few seconds when restarting for an update, and each update log only shows the latest attempt.

NOTE
- If you are on 1.0.15 or older, install this version by hand once (unzip, copy the EV_AI folder contents over your EV AI folder, choose Replace). In-app updates work from this version on.

---

EV AI 1.0.15

CHANGES
- The loading screen text (BOOTING CORE SYSTEMS, LOADING AI MODULES ...) now also shows during the face scan.
- Home screen: the SYSTEM panel is back as TIME & DATE (CPU and RAM were removed, Jarvis shows those). The SYSTEM INFO quick action is removed.
- EV_AI.exe details (right click, Properties, Details) now show the publisher: Shri Nikil Prakash V. Windows SmartScreen still says Unknown publisher; that needs a paid code-signing certificate.
- Feedback: Settings, FEEDBACK now sends your message to the developer.
- Replies: if a provider rejects the fast-reasoning option, EV retries without it.

---

EV AI 1.0.14

FIXES
- Fixed EV AI not opening after the 1.0.13 update (a hidden panel was being deleted while the app started).

---

EV AI 1.0.13

NEW
- Cancel button on the update screen: stop a download and stay on your current version.
- Edit your home screen: Settings, HOME SCREEN lets you hide any mode or tool button and make each one Small, Normal or Large. Reset brings it back.
- Backup API keys: add up to 2 more keys (Settings, AI, email and voice). If the main key hits its rate limit, EV switches to the next key by itself.
- Feedback: Settings, FEEDBACK sends your message to the developer's email.
- Faster replies: gpt-oss models on Groq now answer with low reasoning effort (Deep Thinking keeps more).
- Say "remind me at 5:30 pm to call mom" or "remind me tomorrow at 9 to ..." and it is set instantly, without waiting for the AI.
- Update fix: the update helper now waits until every EV AI process has closed before copying files (leftover processes were keeping files locked, so updates failed half-way). If the copy still fails, EV AI starts the old version again instead of leaving a broken one.
- If an in-app update ever fails to install, EV AI now tells you after the restart and shows the update log.
- Low battery warning (laptops): EV speaks at 20% and 10% while unplugged. Turn it off in Settings.
- Ask "who invented you" and EV answers: Shri Nikil Prakash.

CHANGES
- Removed the SYSTEM info panel from the home screen and the "Replay intro animation" button from Settings.

---

EV AI 1.0.12

NEW
- Compute: control this computer from your phone or tablet, only when both agree. Settings, Phone control (Compute) shows a 6-digit PIN; type it in the EV AI app (Computer screen, Compute) and allow it here. Every session asks again, a red banner with a STOP button shows while the phone is in control, and sessions end by themselves after 30 minutes. The phone can see the screen, click, move the mouse, scroll, type, change volume, lock and sleep. Everything is encrypted. Needs the latest EV AI app on the phone.

---

EV AI 1.0.11

NEW
- Long-term memory: older chat messages are condensed into a short summary saved on your PC (data/convo_summary.json), and your saved facts are included with each request, so EV AI remembers earlier conversations even after a restart without sending the whole history. Passwords and keys are never stored. Saying "clear memory" wipes it. Turn it off with the long_term_memory setting.
- Sci-fi status text under the loading bar on the startup screen and the update screen (BOOTING CORE SYSTEMS, INITIALIZING NEURAL LINK, LOADING AI MODULES ...), changing as the bar fills.

---

EV AI 1.0.10

FIXES
- Fixed the update getting stuck after you press Restart: EV AI now closes completely, the update helper no longer shows a console window, and it ends a stuck EV AI after a few seconds so the new version is installed and started.
- The update helper writes data/update_log.txt so a failed update can be diagnosed.

NOTE
- If you are on 1.0.9 or older, install this version by hand once: unzip EV_AI-Windows.zip and copy the EV_AI folder's contents over your EV AI folder, choosing Replace. Updates from inside the app work from this version on.

---

EV AI 1.0.9

NEW
- New loading screen: the rotating EV logo above a segmented loading bar, with the loading text under the bar (gold when Jarvis was on). The startup transition animation is gone.
- New update screen: while an update downloads, a full black screen with turning gears and a progress bar shows the real percentage.
- EV AI now adds itself to the Start menu with its logo, so you can find it like any app and pin it to the taskbar (right-click, Pin to taskbar).

IMPROVEMENTS
- The face scan at startup no longer shows text under the camera preview.
- Settings is simpler: Maintenance (Python cache options), Update log and Start at Windows login were removed. Save conversation and Open data folder are kept under Data.

FIXES
- Fixed "The update doesn't contain EV_AI.exe. Not installing." when updating the standalone app.

---

EV AI 1.0.8

FIXES
- Error Doctor no longer reports bundled packages (PySide6, OpenCV, numpy, pyautogui, mediapipe and others) as missing in the standalone app, and no longer suggests venv commands there.

---

EV AI 1.0.7

NEW
- Standalone Windows app: download the zip, unzip, double-click EV_AI.exe. No Python or other install needed. SmartScreen may warn the first time (choose More info, then Run anyway).
- Automatic updates for the standalone app: Settings, Check for updates downloads the new version and restarts into it. Your keys, settings, memory and database are kept.
- Face recognition setup: Settings, Startup face check, Face recognition setup. It captures your face from the webcam inside the app and can turn the startup check on or off (button next to it).
- New look for EV: violet aurora style with rounded panels and gradient buttons. Jarvis keeps its own gold square console look, so the two modes look clearly different.
- Android app: landscape dashboard like the PC, a Portrait option (Settings, Screen layout) that fits the whole screen, Jarvis keeps the status panel, personality moved to Settings.

IMPROVEMENTS
- The left panel is more compact so every button is visible without scrolling.
- Mode buttons no longer shrink so small that their names disappear.
- The standalone download is smaller (unused Qt parts, jax, scipy and offline speech models removed).

FIXES
- Update helper no longer skips program files inside folders named data.

---

# EV AI 1.0.6

NEW
- Quick Actions: a window (Settings → Quick Actions) to create, edit, run and delete your own one-word commands such as "study mode" that open several apps and sites at once. Say "run study mode" or press Run.
- Focus Mode (replaces Study mode): a 🎯 FOCUS button that turns on the quiet corner mode, runs your Quick Action, and closes (or warns about) the sites and apps you block, such as YouTube, Scratch and Discord. Settings → Focus Mode.
- Personality: choose Professional, Friendly or Humorous replies, each with its own voice, speed and pitch (pick the voices in Settings → Personality, with a preview button).
- Personalization: text size, window opacity, a custom theme with your own colours, and saved looks (presets).
- App Usage Insights: see how long you spend in each app, top apps, categories (Coding, Study, Browsing, Entertainment) and a 7-day trend. Stored only on your computer; pause, exclude apps or clear history any time. Ask EV: "how much time did I spend coding today?"
- AI File Finder: find files by describing them ("my EV AI python file", "images in Downloads", "my Arduino projects"), then open the file or its folder. Searches file names only. Ask EV: "open the second result".
- Clipboard assistant: "summarize my clipboard" or "rewrite what I copied", plus buttons in Settings.
- Error Doctor: Settings → Error Doctor checks packages, AI key, internet, webcam and the log, and shows how to fix each problem.

- Jarvis: a SWITCH TO JARVIS button above the core turns the whole core gold and swaps in a system-monitoring-only view: live CPU, memory, disk and battery bars, network and uptime, plus Full Status Report, Top Processes, Disk Space, Battery, Network and Health Check buttons. Jarvis speaks a warning if CPU, memory or disk stay high or the battery runs low. Jarvis only answers computer questions; switch back to EV for everything else.

- Connected device: Settings → Connected device. Enter your phone's device code and EV connects to it. If you give EV a task and the computer is switched off before it finishes, EV rings your phone in the app over the internet, like a WhatsApp call, so no SIM balance is needed.

---

# EV AI 1.0.4

(Gesture control update. 1.0.3 changes are listed below.)

## New
- **New logo** — the red/blue web-atom is now the app and taskbar icon.
- **Startup animation, inside the app** — the logo fills the window, then slowly shrinks and morphs into the glowing core in the middle.
- **Video mode** — opens a small camera window with a reticle that locks onto your eye and follows you. Shrink it to a badge with —, resize by dragging the corner.
- **Compact HUD** — the HUD for the other modes is now a small corner window (no full-screen dimming) with a shrink button and a 🎥 Video button. Song mode can shrink too.
- **8 new themes** — Crimson, Emerald, Violet neon, Ocean, Gold, Sunset, Midnight indigo, Mono. Settings → Appearance, with live preview.
- **New gesture control** (Video mode) — two hands together/apart = zoom; one-hand swipe = next/previous Chrome tab; both hands swipe = switch virtual desktop; hand up/down = volume; hold 1/2/3 fingers = Win+1/2/3; hold an open palm = pause, hold a fist = resume. Settings → Gesture control explains every gesture and lets you tune thresholds and cooldowns. The old gesture set was replaced. The camera also runs faster.

## Fixes
- Closing EV AI to the tray no longer keeps the webcam locked (the Windows Camera app works again). New tray item: **Release camera**.
- WhatsApp sending is more reliable: finds chats by partial / any-case name, copes with WhatsApp Web layout changes, checks the message was sent, and saves a screenshot if something fails.
- Startup animation errors are logged to data/animation_error.log (scripts/test_animation.py plays it on its own).

---
# EV AI 1.0.1

## New
- **Startup animation** — when loading finishes, the centre geometry expands across the screen, then shrinks into the app.
- **Self-update** — Settings → System & About → Check for updates downloads, verifies and installs new versions (your `.env`, data and keys are never touched).
- **Profiles** — Study / Gaming / Work modes.
- **Privacy center**, **offline mode**, **image help** (attach or drag a picture and ask about it).
- **Reminders, to-dos and notes** that survive restarts.
- **Email** — send, read inbox, summarize, contacts; **morning briefing**; **global hotkey**; **start hidden in tray**.
- **Video mode, Song mode**, more hand gestures.
- Settings: search box, live theme/voice preview, hover-sound switch, export/import/reset settings, diagnostics.

## Fixes
- Taskbar now shows the EV atom icon and the app can be pinned.
