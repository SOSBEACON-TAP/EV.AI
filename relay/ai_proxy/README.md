# EV free AI (server side)

Lets every EV user chat with the AI **without their own API key**. The key lives only on this server (a Supabase Edge
Function); the app never holds it. Signed-in EV users get their own daily limit; people without a cloud account get a smaller limit counted per internet
address, so everyone can use EV with no setup and nobody can use everything up.

## One-time setup (you do this; never paste the key into chat or into the app)

1. **Get a Groq key** at console.groq.com (free tier). Keep it private.
2. **Create the usage table:** Supabase dashboard > SQL Editor > paste `schema.sql` > Run.
3. **Install the Supabase CLI** and log in: `supabase login`, then `supabase link --project-ref nsgoicmtsiwzftpdfjmw`.
4. **Store the key as a secret** (typed on your own computer):
   `supabase secrets set GROQ_API_KEY=<your key>`
   For more room you can add up to three more keys: `GROQ_API_KEY_2`, `GROQ_API_KEY_3` and `GROQ_API_KEY_4`. The server spreads requests over
   them and switches to the next one at once when one is rate-limited (a limited key rests for a minute). Only use keys
   you are allowed to have: Groq's terms may not allow making extra free accounts just to get around limits. Keys from
   a paid plan or your own organisation are fine.
5. **Deploy:** copy `index.ts` to `supabase/functions/ai-chat/index.ts` in a folder where you ran `supabase init`, then
   `supabase functions deploy ai-chat --no-verify-jwt` (the function checks the login itself).
   (If the Edge Functions page lets you create a function in the browser, paste `index.ts` there, name it `ai-chat`, and
   add `GROQ_API_KEY` under Secrets.)
6. **Set the public key secret** (it is the same public key already inside the app; it is not private):
   `supabase secrets set EV_PUBLISHABLE_KEY=sb_publishable_Prf04f6xymKfs-Uwd6mRXA_HcePpjIP`
7. Optional secrets: `EV_AI_ANON_LIMIT` (default 40 per internet address per day), `EV_AI_DAILY_LIMIT` (default 300 messages per person per day), `EV_AI_MINUTE_LIMIT` (default 12),
   `EV_AI_MODELS` (comma list, first is the default; default `openai/gpt-oss-120b,llama-3.3-70b-versatile`),
   `EV_AI_MAX_TOKENS` (default 2000).

## Check it
Sign in to EV, open Settings > YOUR EV ACCOUNT > AI provider & API key, choose **EV free AI**, press **Check**.

## Notes
- Groq's free tier has its own limits shared by *all* users. If many people use EV, upgrade the Groq plan or lower
  `EV_AI_DAILY_LIMIT`. When the limit is hit EV falls back to the offline AI on the person's PC if they set it up.
- Everything the person types goes through this function to Groq. Mention that in your privacy page.
- To stop the free AI at any time: `supabase functions delete ai-chat`.


## Optional backup: Google Gemini (free tier)

Create a key in Google AI Studio and add it as the Edge Function secret `GEMINI_API_KEY`. You can add up to two more as `GEMINI_API_KEY_2` and `GEMINI_API_KEY_3`; they are tried in that order when the one before is limited. Keep in mind that Google's free quota is per project and that using several accounts or projects to get around a limit may break Google's terms: use keys you are allowed to use. When every Groq key is rate-limited
or down, the server sends the same request to Gemini's OpenAI-compatible endpoint instead. Optionally set `EV_AI_GEMINI_MODEL`
to the model name you want (default `gemini-3.8-flash`; check Google's model list for the current name). Check Google's free-tier
terms before relying on it: free-tier content may be used to improve their products.

## Optional last resort: another OpenAI-compatible service

Secrets `EXTRA_AI_URL` (the full `https://.../v1/chat/completions` address), `EXTRA_AI_KEY` and `EXTRA_AI_MODEL` add one more
fallback, tried only after every Groq key and Gemini have failed. Paste the key into Supabase yourself; never into chat. Everything
users send to EV's free AI can reach whichever service you add here, so only add a service you trust, and name it in the privacy page.
