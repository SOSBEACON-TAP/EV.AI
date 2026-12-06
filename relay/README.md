# EV AI mail relay (one-time setup, about 5 minutes)

This lets every EV AI install send email **from the EV mailbox** with **no password inside the app**.
The script runs as the EV Gmail account (Google keeps the sign-in), and only accepts short plain-text messages with daily limits.

1. Sign in to the EV Gmail account in your browser and open https://script.google.com , then **New project**.
2. Delete the sample code, paste in all of `ev_mail_relay.gs`, press **Save**.
3. **Deploy → New deployment → Select type: Web app**.
   - Execute as: **Me** (the EV account)
   - Who has access: **Anyone**
   Press **Deploy**, approve the permission screen (it asks to send email as that account), and copy the **Web app URL**.
4. Open that URL in a browser: it should say "EV AI mail relay is running."
5. Put the URL into EV AI: Settings, Accounts, "Mail service address", or give it to the EV developer to build in as the default.

Notes
- Gmail allows about 100 messages a day for a normal account, so the script stops at 80 a day in total (15 per install, 4 per recipient).
- Every message the relay sends is stored in the EV account's Sent folder. People are asked before EV uses the shared service.
- To stop it, **Deploy → Manage deployments → Archive**. To change the code, edit and deploy a **new version**.
- Never put the Gmail password in EV AI or in this script.
