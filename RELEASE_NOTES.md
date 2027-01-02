EV AI 1.0.79 (build 119)

FIXED
- App Insights would not open once it had any website data (a name clash made its refresh crash). It opens again.
- "This request is too big for the AI plan in use (413)" on a tiny request, for example in the Ultron terminal. The AI now retries with a shorter answer when nothing else can be cut, the free AI server does the same and falls back to the backup AI if a key refuses, and the error now shows the reason the service gave.
- The Meet panel now has open / close effects, picked in its settings (Open / close effect): Portal (a fiery ring opens the panel), Snap (it crumbles to dust and comes back together), Suit up (it scans in and out), Portal in with Snap out (the default), or a simple slide.
- The free AI server can use up to three Gemini backup keys (GEMINI_API_KEY, _2, _3), tried in turn. Redeploy relay/ai_proxy/index.ts to use them.
- The mode wheel now grows in when it opens and shrinks away when it closes (there was no exit animation).

CHANGED
- The Meet panel no longer asks you to tick "I'll tell the others in the meeting I'm using translated captions". Live translation still never starts by itself.

EV AI 1.0.78 (build 118)

FIXED
- Math Solver "Other methods": completing the square showed the wrong sign (for example x^2-4x+3=0 showed +1 instead of -1).
- Meet panel: switching live translation off while a line was waiting could leave it dead until the page was reloaded. Late results no longer appear after you switch it off. Error messages stay on screen long enough to read. Captions Meet corrects are no longer translated twice. The "I'll tell the others" tick is asked again on every meeting.
- Meet panel translation: an empty answer from the AI is now an error instead of showing "...", and failed answers are not remembered. The translation length limit is higher.
- Settings could occasionally fail to save when the Google contacts sync and the window saved at the same moment.
- Big screenshots that were still too large after shrinking are now shrunk harder instead of failing.
- An incoming EV call no longer freezes the rest of EV while the ANSWER / DECLINE box is open. Unanswered calls stop ringing after 45 seconds and count as declined.
- Free AI server: a request that is too big or broken no longer uses up anyone's daily messages, and a bad server key is no longer reported as a sign-in problem. Redeploy relay/ai_proxy/index.ts to get this.

EV AI 1.0.77 (build 117)

NEW
- EV Meet panel for Google Meet (Chrome extension 1.15.0): a floating panel with a live Translator and a Math Solver. The translator reads Meet's own captions (turn on CC in Meet), shows the translation over the meeting, keeps a history with the speaker and language, and can read it aloud in EV's voice. Caption size, position, colour, speed and voice are in the panel. It needs a tick saying you'll tell the others you're using translated captions, and it never starts by itself. It does not record audio. Update and reload the extension and pair it with EV.
- Maths solver in the panel: step-by-step answers worked out by EV on your PC, checked where possible.
- You can also type a line into the panel to translate it.

CHANGED
- Typing the unlock word now opens the mode wheel, which spins over every mode, slows down, stops on Edith, and the chains fall away. The old dial animation is gone.
- The free AI server can use one extra last-resort AI service (secrets EXTRA_AI_URL, EXTRA_AI_KEY, EXTRA_AI_MODEL). It is tried only when every Groq key and Gemini are limited. Redeploy relay/ai_proxy/index.ts to use it.

EV AI 1.0.76 (build 116)

FIXED
- "Screenshot saved, but the text could not be read": reading the screen and pictures now uses a vision model (Qwen 3.8 27B on Groq), and big screenshots are shrunk so they fit the server.
- Friday and Tars now use gpt-oss-20b. Groq has moved the Llama models to Enterprise-only, so the earlier Llama choice could fail on free keys.

CHANGED
- The free AI server can use a 4th key (GROQ_API_KEY_4) for maths and translation, and allows the gpt-oss-20b and Qwen vision models. The server can also fall back to Google Gemini's free tier when every Groq key is limited (secret GEMINI_API_KEY). Redeploy relay/ai_proxy/index.ts to turn this on.

EV AI 1.0.75 (build 115)

NEW
- Math Solver (EV ACTIONS > MATH SOLVER, or type "math solver"): type or paste a question, or read it from the screen or a picture. Equations with one unknown (linear, quadratic, higher with whole-number roots) and plain calculations are solved exactly, step by step with the reason for each step, and every answer is checked by putting it back in. Styles: Step-by-step, Learn, Quick, Formula. "Check my answer" finds your mistake, "Other methods", "Practice question", "Explain step", Copy, Save, Export PDF, Read aloud. Geometry, trigonometry, statistics and other topics are worked out by the AI and marked as not checked by the solver.
- Each mode picks its model: Friday and Tars use the faster one, Gideon thinks harder, the rest use the main one.
- Typing the unlock word now plays a green "Master Control unlocked" animation: a spinning dial, a flash, then the words.

- Google contacts copy into EV by themselves: right after you sign in with Google, soon after EV starts, and then at most every 6 hours. Names EV already has are left alone.

CHANGED
- The tic-tac-toe squares are all exactly the same size, so the board stays lined up.
- Observation mode (Edith) is locked once more for everyone, so the unlock can be tried again.
- Clicking the locked Edith button or chip says it is locked and to contact the developer.

EV AI 1.0.74 (build 114)

NEW
- Each mode keeps its own chat. What you say in one mode is only shown in that mode, and the AI's memory of the chat is kept per mode too.
- The Edith chip in the mode wheel is chained shut with a padlock until the unlock word is typed. It cannot be chosen while locked.
- The free AI server can use a different key for chat, code and screen watching, so one busy kind of request cannot use up the others' limit (redeploy relay/ai_proxy/index.ts to turn this on).

CHANGED
- EV now uses only its own free AI (and the offline AI as backup). The "AI provider & API key" card is gone, and personal keys in .env are ignored.

FIXED
- "This request is too big for the AI plan (413)": EV now retries with fewer tools and a shorter chat before giving up. The Ultron code writer starts each request fresh and has room for longer code.

EV AI 1.0.73 (build 113)

NEW
- Observation mode (Edith's screen watching) is now locked. The button shows a lock, and it stays locked until the unlock word is typed in the chat box. After that it works as before, for that account.
- No API key needed: if you have not set a key, EV uses its free AI. It works for everyone, with a daily limit per person (a bigger limit when you are signed in to your EV account). This needs the AI server in relay/ai_proxy to be deployed once by the developer.
- Offline AI: choose "Offline on this PC (Ollama, no key)" in Settings > YOUR EV ACCOUNT > AI provider & API key. Step 1 opens the Ollama download page, step 2 downloads the AI model (about 2 GB, once) with a progress count. After that EV answers with no internet and nothing leaves your PC.
- Automatic backup: when the free AI is busy, its daily limit is used up, or you are offline, EV switches to the offline AI if it is set up.
- People with their own API key keep using it exactly as before.

CHANGED
- Privacy page and the Privacy center describe the free AI and the offline AI.

EV AI 1.0.72 (build 111)

CHANGED
- Updates: the "Update now" choice is gone. There is one button, "Update" (it downloads quietly in the background, no full-screen page), and "Later".
- Removed from the AI window (now "AI provider & API key"): the email account (Outlook/SMTP and its app password), the Google sign-in block with the mail service address, and the voice block (wake word, speech engine, Edge voice name). The saved values are kept as they were.
- Removed from Settings > PERSONALITY: "Give each personality its own voice", START VOICE and the three personality voices. "How EV talks" stays.

EV AI 1.0.71 (build 110)

CHANGED
- The Friday, Tars, Gideon (and Baymax, Overdrive, Edith) tools panel on the right now looks like EV ACTIONS: the same red-edged frame, spacing and mixed-case button names.

NEW
- To trace settings that change after an update, EV now writes one line per start to data/prefs_history.txt: the version, which copy the settings were read from, and the values of the main switches (Behaviour, theme, voice). No secrets. If a switch changes after an update, send me that file.

EV AI 1.0.70 (build 109)

CHANGED
- Settings is shorter: removed PERSONALIZATION, GESTURE CONTROL, QUICK ACTIONS, FOCUS MODE, CLIPBOARD ASSISTANT, APP USAGE INSIGHTS, AD BLOCKER, FILE FINDER, CONNECTED DEVICE, ACCOUNT & SYNC, CHROME and FEEDBACK (their buttons and switches are on the main screen; your saved values keep working).
- The orbiting dot in the arc reactor moves faster again.
- Imported HTML games open in their own app window (Chrome or Edge in app mode, no tabs or address bar).

FIXED
- A saved setting that was stored in a slightly different form by another version (5.0 instead of 5, "true" instead of true) is now converted instead of dropped back to its default. EV also notes the names of any settings it could not read in data/prefs_dropped.txt (names only), so a reset can be traced.
- Forgot password by email code: clearer messages (no cloud account for that Gmail, mail server limits, too many emails), and the code is accepted for every kind of code Supabase can send.

EV AI 1.0.69 (build 108)

FIXED
- Friend games: an invitation that is withdrawn or too old no longer leaves a Play button that starts a game against nobody; a late "accept" after a timeout is told to stop; a repeated message can no longer restart a running Tic-Tac-Toe game; closing the games window declines a pending invitation; the board no longer looks clickable on the other player's turn.
- Google location in the Ultron radar no longer waits the full time if the browser opens an idle connection first.
- The home-screen buttons hidden with the old Settings option are shown again (that option was removed in 1.0.67).

EV AI 1.0.68 (build 107)

NEW
- Games: IMPORT A GAME lets you pick any .html game file. EV keeps a copy in your games list, and Play opens it in your browser. Remove deletes the copy.

EV AI 1.0.67 (build 106)

NEW
- Games in Game mode: PLAY GAMES opens Tic-Tac-Toe and Rock-Paper-Scissors (against EV, which never loses at Tic-Tac-Toe, or against an EV friend), plus Snake and Memory match. Friend games use your EV Friends list: pick a friend, they get an invitation in EV AI, and the moves travel encrypted like your chats.
- A mute button in the top-left corner of the main window turns EV's spoken voice off and on (it also stops it mid-sentence).
- Ultron location radar can use your Google location: EV opens a small page in your browser, you choose Allow, and the radar uses that position (it falls back to Windows location, then an IP guess).
- Ultron code runner: programs that ask for input now get a box to type your own values (one per line).

CHANGED
- The "Run this code?" and "Run this command?" confirmations are green.
- The orbiting dot in the centre ring moves faster.
- Game mode, Karen mode, Friday, Tars, Gideon and Baymax panels no longer scroll sideways or show scroll bars, and long text wraps instead of being cut off. Long tool names get a full row.
- Removed the "BACK TO EV" buttons from Game mode and Karen mode.
- The sign-in and setup screens and the EV account window wrap their text and never grow past the screen.
- Settings: removed "Speak replies aloud" (use the mute button), the HOME SCREEN buttons list and the separate AI/email/voice block. API keys, email and voice are now in Settings > YOUR EV ACCOUNT > API keys, email & voice. The old ACCOUNT & SYNC box is hidden once you are signed in to an EV account (the account window does the backup).

EV AI 1.0.66 (build 105)

NEW
- A real sign-in and setup screen. The first time EV AI starts you create an account (full name, Gmail, password or Continue with Google, optional photo), pick your language, voice, theme, personality and answer style, choose how EV starts and what it may alert you about, and accept the Terms and Privacy Policy. EV then greets you by name and answers the way you chose. Next time it opens straight in if you chose to stay signed in, otherwise it asks for your Gmail and password.
- Everything you already had stays: the first account made on a PC keeps all the current settings, memories and chats. Every other person who signs up on the same PC gets their own separate settings, memories, chats, contacts, Google link and picture.
- Passwords are never stored, only a salted slow hash. Five wrong tries lock the account for a short, growing time. You get 8 one-use recovery codes, and can also reset with Google or a code emailed by the cloud account.
- Optional encrypted cloud backup (Supabase) with the same Gmail and password: sign in on another PC and your account and settings come back. It is locked with your password, so if you lose both password and recovery codes the backup cannot be read.
- Settings > YOUR EV ACCOUNT: edit your profile and photo, height and weight (only with your yes), change or add a password, make new recovery codes, fix or turn off the cloud backup, download a copy of your data, delete your account and everything saved for it, sign out.
- If the sign-in screen ever fails to open, EV AI tells you and closes so your data stays protected. Starting it with --skip-login (or EV_AI_SKIP_LOGIN=1) opens it without signing in; anyone using your Windows account can do that.
- The cloud backup is encrypted on your PC; note that your password is also what you sign in to the cloud with, so it protects the backup from everyone except whoever runs that cloud project.

FIXED
- Insights: long headings wrap instead of widening the window, so nothing is cut off at the right edge, and top websites show names (Google Meet, YouTube) instead of addresses.

CHANGED
- USB copies of EV AI never carry other people's accounts, sign-ins, or (without the secrets option) your cloud key and Google token.

EV AI 1.0.65 (build 104)

FIXED
- The glow around EV's new avatar is no longer cut off in a straight line at the edge of its picture. The red and blue light now fades out softly all the way around, so the avatar no longer looks like a flat picture.

EV AI 1.0.64 (build 103)

NEW
- Insights now shows shorts SCROLLED (every short that came on screen) and shorts WATCHED (still on screen after 10 seconds) for the laptop and for the phone: a new SHORTS section in the Insights window, and the email report (laptop and phone lines, and per day for the laptop). Chrome extension 1.14.4 counts the watched ones (reload it in chrome://extensions). The phone must be on Android 1.0.24 and connected.

CHANGED
- EV's avatar and core have a new look in the same family as the reactor you showed me, but its own: a glass disc with a rim lit red on one half and blue on the other, a ring of turning red and blue ticks, eight steel plates with lit slots, and the six EV logo rings turning inside around a white-blue core.

EV AI 1.0.63 (build 102)

FIXED
- Bookmarks are now saved next to your data (not inside the program files), so updates no longer delete them.
- Settings carry-over no longer gives up for good if the first start of a new folder happened before the backup existed.
- The .env file (API keys) is saved atomically, and updates can never overwrite .env, settings or Google client files.
- Your settings are copied to the safe outside location the first time this version starts, even if you change nothing.
- An empty settings file no longer hides the good backup copies.
- Old shortcut and Chrome-bridge path files are no longer carried into a new folder.
- Leaving Overdrive any way other than its own end (picking another mode) now also stops its glow overlay and speed boost.
- Closing EV AI now saves the last minute of Karen screen time and stops every timer first. "Start with Windows" is re-pointed at the current EV AI.exe on every start if the folder was moved or replaced.
- Replies from the Chrome bridge are always shown on the main thread (fewer random crashes), and turning Edith's screen watching on twice no longer runs two watchers.

EV AI 1.0.62 (build 101)

FIXED
- Settings no longer get reset by an update: EV AI now keeps one more copy of your settings outside the app folder (in %APPDATA%\EV_AI) and restores them automatically if the app folder's copy is missing or replaced.

CHANGED
- The Overdrive avatar has its own look now, nothing like Jarvis: a hot orange-red turbine with fast spinning blades, a flickering ring of flames, shock rings and a white-hot throbbing core. Jarvis stays the calm gold reactor.

EV AI 1.0.61 (build 100)

CHANGED
- The Jarvis avatar (corner and mode centre) is now the new gold spinning arc reactor instead of the old orange picture.
- The battery reactor in the system monitor now keeps turning on battery too (slowly, faster while charging), with a counter-turning outer ring of dashes and an orbiting spark.

EV AI 1.0.60 (build 99)

NEW
- The Insights report (email) now says how many Shorts/Reels/TikToks were scrolled and how many YouTube videos were watched, for the whole period and for each day of the week and month reports. Chrome extension 1.14.3 now reports videos to EV AI too (reload it in chrome://extensions).

CHANGED
- The arc reactor in the middle of every mode (and the Focus/AI BOT panel) has a new design: a steel bezel with bolts, a lit outer ring, a fine tick scale, ten copper coil blocks, a counter-turning dashed ring, a scanning sweep, an orbiting spark, a pulsing ripple and a core with a turning hexagon and triangle.
- The gold Jarvis reactor and the Jarvis avatar in the corner got the same upgrade, in gold.
- The rings now visibly turn even when EV is idle (before they crawled), and speed up while EV listens, thinks or works.

