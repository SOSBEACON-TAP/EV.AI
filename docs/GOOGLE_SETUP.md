# Google sign-in for EV AI: one-time setup (for the person who publishes EV AI)

Goal: people press **SIGN IN WITH GOOGLE** in EV AI, pick their account on Google's own "Choose an account" page, and nothing
else has to be typed. That needs one Google "OAuth client" owned by EV AI. You make it once; every copy of EV AI uses it.

## 1. Make the Google Cloud project (as ev.ai.official.25@gmail.com)
1. Go to https://console.cloud.google.com and sign in with the EV AI account. Create a project named **EV AI**.
2. **APIs & Services > Library**: enable **Google Calendar API**, **People API** and **Gmail API**.

## 2. Consent screen (this is the page people see, like the OpenAI example)
1. **APIs & Services > OAuth consent screen** (Google Auth Platform > Branding).
2. App name **EV AI**, support email the EV AI address, and upload the EV logo (it appears next to the name in the chooser).
   User type **External**.
3. **Data access / Scopes**: add `.../auth/calendar.events`, `.../auth/contacts.readonly`, `.../auth/gmail.send`, `openid`, `email`.
4. **Audience**: press **Publish app** (status "In production"). If you leave it on "Testing", Google ends every sign-in after
   7 days and allows only 100 listed test users, so the weekly report would stop working.
5. Until Google verifies the app, people see "Google hasn't verified this app" once: **Advanced > Go to EV AI (unsafe)**.
   Unverified apps are limited to 100 users in total. To remove the warning and the limit, press **Verify**: Google asks for a
   privacy-policy page, a home page and a short demo video of how each permission is used. These scopes are "sensitive" (not
   "restricted"), so no paid security audit is needed.

## 3. Make the key and put it in the build
1. **APIs & Services > Credentials > Create credentials > OAuth client ID**, type **Desktop app**, name **EV AI Windows**.
2. Copy the **Client ID** and **Client secret**. (Google says the secret of a desktop app is not confidential, so shipping it inside the program is normal.)
3. In GitHub: **SOSBEACON-TAP/EV.AI > Settings > Secrets and variables > Actions > New repository secret**. Add `GOOGLE_CLIENT_ID` and
   `GOOGLE_CLIENT_SECRET`. The next build writes them into the program (the "Built-in Google sign-in" step); nothing is stored in the repository.
4. Running from source instead? Put `GOOGLE_CLIENT_ID=...` and `GOOGLE_CLIENT_SECRET=...` in the `.env` file.

## What users see
Settings > AI, email & voice > GOOGLE > **SIGN IN WITH GOOGLE** > choose account > allow calendar, contacts (read only), send email
(send only; EV cannot read mail) > "EV AI is linked". The weekly parent report is then sent **from the account that signed in**
(sign in as the EV AI account if you want reports to come from it). Gmail's own sending limit applies (about 500 messages a day
for a normal account), far above one report a week.
