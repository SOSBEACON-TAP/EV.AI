// EV AI free-AI proxy (Supabase Edge Function "ai-chat").
//
// The desktop app never holds an AI key. It sends OpenAI-style chat requests here with the person's EV cloud login;
// this function checks who they are, applies a per-person limit, and forwards the request to Groq with a key that
// lives only in this function's secrets.
//
// Deploy: see README.md in this folder. Secrets needed: GROQ_API_KEY.  Optional: EV_AI_MODELS, EV_AI_DAILY_LIMIT,
// EV_AI_MINUTE_LIMIT, EV_AI_MAX_TOKENS.
import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const GROQ_URL = "https://api.groq.com/openai/v1/chat/completions";
const MODELS = (Deno.env.get("EV_AI_MODELS") ?? "openai/gpt-oss-120b,openai/gpt-oss-20b,qwen/qwen3.8-27b,llama-3.3-70b-versatile")
  .split(",").map((s) => s.trim()).filter(Boolean);
const DAILY = parseInt(Deno.env.get("EV_AI_DAILY_LIMIT") ?? "300");
const PER_MINUTE = parseInt(Deno.env.get("EV_AI_MINUTE_LIMIT") ?? "12");
const MAX_TOKENS = parseInt(Deno.env.get("EV_AI_MAX_TOKENS") ?? "2000");
const ANON_DAILY = parseInt(Deno.env.get("EV_AI_ANON_LIMIT") ?? "40");
const PUBLISHABLE = Deno.env.get("EV_PUBLISHABLE_KEY") ?? ""; // the project's public key (it is public by design)
// Up to five Groq keys (GROQ_API_KEY, GROQ_API_KEY_2 .. _5). Requests are spread over them, and when one is
// rate-limited or refused the next one is used at once; a key that was limited rests for a minute.
const KEYS = ["GROQ_API_KEY", "GROQ_API_KEY_2", "GROQ_API_KEY_3", "GROQ_API_KEY_4", "GROQ_API_KEY_5"]
  .map((n) => (Deno.env.get(n) ?? "").trim()).filter(Boolean);
// Optional backup: when every Groq key is limited or down, the request goes to Google's Gemini (free tier) instead.
// Set the secret GEMINI_API_KEY (and optionally EV_AI_GEMINI_MODEL, e.g. a current "gemini-...-flash" model name).
const GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions";
// Up to three Gemini keys (GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_API_KEY_3), tried in turn when the one before is limited.
const GEMINI_KEYS = ["GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3"].map((n) => (Deno.env.get(n) ?? "").trim()).filter(Boolean);
const geminiResting = new Map<number, number>();
const GEMINI_MODEL = (Deno.env.get("EV_AI_GEMINI_MODEL") ?? "gemini-3.8-flash").trim();
// Optional last resort (after Groq and Gemini): any OpenAI-compatible service. Secrets: EXTRA_AI_URL (the full
// .../chat/completions address), EXTRA_AI_KEY, EXTRA_AI_MODEL. Only used when the others have all failed.
const EXTRA_URL = (Deno.env.get("EXTRA_AI_URL") ?? "").trim();
const EXTRA_KEY = (Deno.env.get("EXTRA_AI_KEY") ?? "").trim();
const EXTRA_MODEL = (Deno.env.get("EXTRA_AI_MODEL") ?? "").trim();
const resting = new Map<number, number>();
// Speech to text (the Meet panel's live translation): short audio pieces go to Groq's Whisper. Counted apart from chat messages.
const STT_URL = "https://api.groq.com/openai/v1/audio/transcriptions";
const STT_MODEL = (Deno.env.get("EV_STT_MODEL") ?? "whisper-large-v3-turbo").trim();
const STT_DAILY = parseInt(Deno.env.get("EV_STT_DAILY_LIMIT") ?? "2000");     // pieces of ~5 s: about 2.7 hours a day
const STT_ANON = parseInt(Deno.env.get("EV_STT_ANON_LIMIT") ?? "150");
const STT_MINUTE = parseInt(Deno.env.get("EV_STT_MINUTE_LIMIT") ?? "24");
const MAX_AUDIO = 1_000_000; // bytes
const recentAudio = new Map<string, number[]>();
let turn = 0;
const MAX_BODY = 1_500_000; // bytes (screenshots for Observe mode travel as images)

const admin = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, {
  auth: { persistSession: false },
});
const recent = new Map<string, number[]>(); // best-effort per-minute limiter (per function instance)

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
const err = (status: number, message: string) => json(status, { error: { message } });

async function transcribe(req: Request, uid: string, anon: boolean): Promise<Response> {
  let form: FormData;
  try { form = await req.formData(); } catch { return err(400, "Bad audio upload."); }
  const file = form.get("file");
  if (!(file instanceof File) || file.size < 800) return err(400, "No audio.");
  if (file.size > MAX_AUDIO) return err(413, "Audio piece too big.");
  const now = Date.now();
  const hits = (recentAudio.get(uid) ?? []).filter((t) => now - t < 60_000);
  if (hits.length >= STT_MINUTE) return err(429, "Too much audio in a minute. Wait a moment.");
  hits.push(now);
  recentAudio.set(uid, hits);
  const { data: used, error: qe } = await admin.rpc("ev_ai_take", { uid: "stt:" + uid, daily_limit: anon ? STT_ANON : STT_DAILY });
  if (qe) return err(500, "The usage counter is not set up (run schema.sql).");
  if (used === -1) return err(429, "You used today's free live-translation time. It resets at midnight UTC.");
  if (KEYS.length === 0) return err(500, "The free AI is not set up on the server (no GROQ_API_KEY secret).");
  const out = new FormData();
  out.set("file", file, "audio.webm");
  out.set("model", STT_MODEL);
  out.set("response_format", "verbose_json");
  out.set("temperature", "0");
  const lang = String(form.get("language") ?? "");
  if (/^[a-z]{2,3}$/.test(lang)) out.set("language", lang);
  const prompt = String(form.get("prompt") ?? "").slice(0, 200);
  if (prompt) out.set("prompt", prompt);
  const first = 3 % KEYS.length;                                    // the maths / translation lane
  let last: Response | null = null;
  for (let i = 0; i < KEYS.length; i++) {
    const k = (first + i) % KEYS.length;
    if ((resting.get(k) ?? 0) > Date.now() && i < KEYS.length - 1) continue;
    let up: Response;
    try { up = await fetch(STT_URL, { method: "POST", headers: { authorization: `Bearer ${KEYS[k]}` }, body: out }); } catch { continue; }
    if (up.status === 429 || up.status === 401 || up.status === 403 || up.status >= 500) {
      if (up.status === 429) resting.set(k, Date.now() + 30_000);
      if (up.status === 401 || up.status === 403) resting.set(k, Date.now() + 600_000);
      last = up;
      continue;
    }
    return new Response(await up.text(), { status: up.status, headers: { "content-type": "application/json" } });
  }
  if (last && (last.status === 401 || last.status === 403)) return err(502, "The free AI is being set up on the server. Try again later.");
  return err(last?.status === 429 ? 429 : 502, last?.status === 429 ? "The speech service is busy. Try again in a moment." : "The speech service could not be reached.");
}

Deno.serve(async (req) => {
  const path = new URL(req.url).pathname;
  const isAudio = path.endsWith("/audio/transcriptions");
  if (req.method !== "POST" || !(isAudio || path.endsWith("/chat/completions"))) return err(404, "Not found");

  // 1. who is asking? A signed-in EV user gets their own daily limit. Without a cloud account the app sends the
  //    project's public key instead and gets a smaller limit that is counted per internet address.
  const token = (req.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "");
  if (!token) return err(401, "Missing credentials.");
  let uid: string, limit = DAILY, anon = false;
  if (PUBLISHABLE && token === PUBLISHABLE) {
    const ip = (req.headers.get("x-forwarded-for") ?? "unknown").split(",")[0].trim();
    uid = "ip:" + ip;
    limit = ANON_DAILY;
    anon = true;
  } else {
    const { data: u, error: ue } = await admin.auth.getUser(token);
    if (ue || !u?.user) return err(401, "Your EV sign-in expired. Sign in again.");
    uid = "u:" + u.user.id;
  }

  if (isAudio) return await transcribe(req, uid, anon);

  // 2. read and check the request first, so a bad or oversized one does not use up anybody's quota
  const raw = await req.text();
  if (new TextEncoder().encode(raw).length > MAX_BODY) return err(413, "Request too big.");
  let b: Record<string, unknown>;
  try { b = JSON.parse(raw); } catch { return err(400, "Bad JSON."); }
  if (!Array.isArray(b.messages) || b.messages.length === 0) return err(400, "No messages.");

  // limits
  const now = Date.now();
  const hits = (recent.get(uid) ?? []).filter((t) => now - t < 60_000);
  if (hits.length >= PER_MINUTE) return err(429, "Too many messages in a minute. Wait a moment.");
  hits.push(now);
  recent.set(uid, hits);
  const { data: used, error: qe } = await admin.rpc("ev_ai_take", { uid, daily_limit: limit });
  if (qe) return err(500, "The usage counter is not set up (run schema.sql).");
  if (used === -1) return err(429, "You used today's free AI messages. They reset at midnight UTC, or use the offline AI.");

  // 3. only a safe, bounded subset of the request is forwarded (the body was already checked above)
  const out: Record<string, unknown> = {
    model: MODELS.includes(String(b.model)) ? b.model : MODELS[0],
    messages: b.messages,
    max_tokens: Math.min(Number(b.max_tokens) || 1024, MAX_TOKENS),
    stream: false,
  };
  for (const k of ["tools", "tool_choice", "temperature", "top_p", "reasoning_effort"]) {
    if (b[k] !== undefined) out[k] = b[k];
  }

  // 4. forward with a server-side key, switching keys when one is limited
  if (KEYS.length === 0) return err(500, "The free AI is not set up on the server (no GROQ_API_KEY secret).");
  const payload = JSON.stringify(out);
  // Each kind of request (chat / code / screen / maths and translation) starts on its own key, so one busy kind cannot use up the others' limit.
  const LANES: Record<string, number> = { chat: 0, code: 1, vision: 2, math: 3 };
  const lane = LANES[(req.headers.get("x-ev-lane") ?? "").toLowerCase()];
  const first = lane !== undefined ? lane % KEYS.length : turn++ % KEYS.length;
  let last: Response | null = null;
  for (let i = 0; i < KEYS.length; i++) {
    const k = (first + i) % KEYS.length;
    if ((resting.get(k) ?? 0) > Date.now() && i < KEYS.length - 1) continue; // resting: try the next one first
    let up: Response;
    try {
      up = await fetch(GROQ_URL, {
        method: "POST",
        headers: { "content-type": "application/json", authorization: `Bearer ${KEYS[k]}` },
        body: payload,
      });
    } catch {
      continue; // network trouble: try the next key
    }
    if (up.status === 413 && (out.max_tokens as number) > 700) {
      // "request too large" for this key's per-minute token limit: the answer length counts too, so ask for a shorter answer once
      try {
        up = await fetch(GROQ_URL, {
          method: "POST",
          headers: { "content-type": "application/json", authorization: `Bearer ${KEYS[k]}` },
          body: JSON.stringify({ ...out, max_tokens: 700 }),
        });
      } catch { continue; }
    }
    if (up.status === 413 || up.status === 429 || up.status === 401 || up.status === 403 || up.status >= 500) {
      if (up.status === 429) resting.set(k, Date.now() + 60_000);
      if (up.status === 401 || up.status === 403) resting.set(k, Date.now() + 600_000); // a dead server key: leave it alone for 10 minutes
      last = up;
      continue;
    }
    return new Response(await up.text(), { status: up.status, headers: { "content-type": "application/json" } });
  }
  if (GEMINI_KEYS.length) {
    const gp = JSON.stringify({ ...out, model: GEMINI_MODEL });
    for (let i = 0; i < GEMINI_KEYS.length; i++) {
      if ((geminiResting.get(i) ?? 0) > Date.now() && i < GEMINI_KEYS.length - 1) continue;
      try {
        const up = await fetch(GEMINI_URL, {
          method: "POST",
          headers: { "content-type": "application/json", authorization: `Bearer ${GEMINI_KEYS[i]}` },
          body: gp,
        });
        if (up.ok) return new Response(await up.text(), { status: 200, headers: { "content-type": "application/json" } });
        if (up.status === 429) geminiResting.set(i, Date.now() + 60_000);
        else if (up.status === 401 || up.status === 403) geminiResting.set(i, Date.now() + 600_000);
      } catch { /* try the next Gemini key */ }
    }
  }
  if (EXTRA_URL.startsWith("https://") && EXTRA_KEY && EXTRA_MODEL) {
    try {
      const up = await fetch(EXTRA_URL, {
        method: "POST",
        headers: { "content-type": "application/json", authorization: `Bearer ${EXTRA_KEY}` },
        body: JSON.stringify({ ...out, model: EXTRA_MODEL }),
      });
      if (up.ok) return new Response(await up.text(), { status: 200, headers: { "content-type": "application/json" } });
    } catch { /* fall through */ }
  }
  if (last) {
    if (last.status === 401 || last.status === 403) return err(502, "The free AI is being set up on the server. Try again later."); // never blame the user's sign-in for a server key
    return new Response(await last.text(), { status: last.status, headers: { "content-type": "application/json" } });
  }
  return err(502, "The AI service could not be reached.");
});
