// Tests the free-AI proxy (relay/ai_proxy/index.ts) without Supabase or Groq: both are faked.
// Run from the repo root:  node --experimental-strip-types relay/ai_proxy/tests/run.mjs
import { readFileSync, writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import assert from "node:assert/strict";

const src = readFileSync(new URL("../index.ts", import.meta.url), "utf8")
  .replace(/^import \{ createClient \}.*$/m,
    'const createClient = () => ({ auth: { getUser: async () => ({ data: { user: { id: "u1" } }, error: null }) }, rpc: async () => { globalThis.takes = (globalThis.takes ?? 0) + 1; return { data: 1, error: null }; } });');
const dir = mkdtempSync(join(tmpdir(), "evproxy-"));
let n = 0;
async function load(env, upstream) {
  const file = join(dir, `p${n++}.ts`);
  writeFileSync(file, src);
  globalThis.takes = 0; globalThis.calls = [];
  globalThis.Deno = { env: { get: (k) => env[k] }, serve: (h) => { globalThis.H = h; } };
  globalThis.fetch = async (url, opt) => { const r = upstream(String(url), opt); globalThis.calls.push(r.tag); return new Response(r.body, { status: r.status }); };
  await import(file);
  return (body, headers = {}) => globalThis.H(new Request("http://x/functions/v1/ai-chat/chat/completions",
    { method: "POST", headers: { authorization: "Bearer pub", ...headers }, body: typeof body === "string" ? body : JSON.stringify(body) }));
}
const chat = { messages: [{ role: "user", content: "hi" }] };
const base = { GROQ_API_KEY: "g1", GROQ_API_KEY_2: "g2", EV_PUBLISHABLE_KEY: "pub" };
const groqKey = (o) => o.headers.authorization.replace("Bearer ", "");

// 1. a too-big or broken request costs no quota
let call = await load(base, () => ({ tag: "x", status: 200, body: "{}" }));
assert.equal((await call("x".repeat(1_600_000))).status, 413); assert.equal(globalThis.takes, 0);
assert.equal((await call("{bad")).status, 400); assert.equal(globalThis.takes, 0);
assert.equal((await call({ messages: [] })).status, 400); assert.equal(globalThis.takes, 0);
assert.equal((await call(chat)).status, 200); assert.equal(globalThis.takes, 1);

// 2. lanes: each kind of request starts on its own key
call = await load(base, (u, o) => ({ tag: groqKey(o), status: 200, body: "{}" }));
await call(chat, { "x-ev-lane": "chat" }); await call(chat, { "x-ev-lane": "code" });
assert.deepEqual(globalThis.calls, ["g1", "g2"]);

// 3. a limited key moves on to the next, then to Gemini
call = await load({ ...base, GEMINI_API_KEY: "gem" }, (u, o) => u.includes("groq") ? { tag: "groq:" + groqKey(o), status: 429, body: "{}" } : { tag: "gemini", status: 200, body: '{"ok":1}' });
let r = await call(chat); assert.equal(r.status, 200); assert.deepEqual(globalThis.calls, ["groq:g1", "groq:g2", "gemini"]);

// 3b. three Gemini keys are tried in turn
call = await load({ ...base, GEMINI_API_KEY: "a", GEMINI_API_KEY_2: "b", GEMINI_API_KEY_3: "c" },
  (u, o) => u.includes("groq") ? { tag: "groq", status: 429, body: "{}" } : { tag: "gem:" + groqKey(o), status: groqKey(o) === "c" ? 200 : 429, body: "{}" });
r = await call(chat); assert.equal(r.status, 200); assert.deepEqual(globalThis.calls.slice(-3), ["gem:a", "gem:b", "gem:c"]);

// 4. the last-resort service is used only after everything else fails
call = await load({ ...base, EXTRA_AI_URL: "https://extra.example/v1/chat/completions", EXTRA_AI_KEY: "k", EXTRA_AI_MODEL: "m" },
  (u) => u.includes("groq") ? { tag: "groq", status: 429, body: "{}" } : { tag: "extra", status: 200, body: "{}" });
r = await call(chat); assert.equal(r.status, 200); assert.equal(globalThis.calls.at(-1), "extra");

// 5. a dead server key is a 502 (never "your sign-in failed")
call = await load({ GROQ_API_KEY: "g1", EV_PUBLISHABLE_KEY: "pub" }, () => ({ tag: "groq", status: 401, body: "{}" }));
r = await call(chat); assert.equal(r.status, 502);

// 6. an unknown model falls back to the first allowed one
let seen = "";
call = await load(base, (u, o) => { seen = JSON.parse(o.body).model; return { tag: "g", status: 200, body: "{}" }; });
await call({ ...chat, model: "not-a-model" }); assert.equal(seen, "openai/gpt-oss-120b");
// 7. five Groq keys: the fifth is used once the first four are limited
call = await load({ GROQ_API_KEY: "a", GROQ_API_KEY_2: "b", GROQ_API_KEY_3: "c", GROQ_API_KEY_4: "d", GROQ_API_KEY_5: "e", EV_PUBLISHABLE_KEY: "pub" },
  (u, o) => ({ tag: groqKey(o), status: groqKey(o) === "e" ? 200 : 429, body: "{}" }));
r = await call(chat, { "x-ev-lane": "chat" }); assert.equal(r.status, 200); assert.deepEqual(globalThis.calls, ["a", "b", "c", "d", "e"]);
// 8. speech to text: own quota, multipart goes to Whisper, junk is refused
{
  const mk = (sz) => { const f = new FormData(); f.set("file", new File([new Uint8Array(sz)], "a.webm", { type: "audio/webm" })); return f; };
  const post = (fn, form) => fn(form, {});
  call = await load(base, (u, o) => ({ tag: u.includes("transcriptions") ? "stt:" + groqKey(o) : "chat", status: 200, body: JSON.stringify({ text: "vanakkam", language: "tamil" }) }));
  const send = (form) => globalThis.H(new Request("http://x/functions/v1/ai-chat/audio/transcriptions", { method: "POST", headers: { authorization: "Bearer pub" }, body: form }));
  let a = await send(mk(5000)); assert.equal(a.status, 200); assert.equal((await a.json()).text, "vanakkam");
  assert.equal(globalThis.calls.at(-1), "stt:g2");                       // lane 3 -> 2nd key of two
  assert.equal((await send(mk(100))).status, 400);                        // too small to be speech
  assert.equal((await send(mk(1_200_000))).status, 413);                  // too big
  void post;
}
console.log("ai proxy OK");
