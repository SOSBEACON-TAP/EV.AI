// Runs the relay's decision logic (evCheck) and doPost under fake Google services.
const fs = require("fs"), vm = require("vm"), assert = require("assert");
const src = fs.readFileSync(__dirname + "/../relay/ev_mail_relay.gs", "utf8");
const sent = [], store = {};
const ctx = {
  JSON, Object, String, Number, Date, parseInt, RegExp, Math,
  ContentService: { createTextOutput: (t) => ({ t, setMimeType() { return this; } }), MimeType: { JSON: 1 } },
  LockService: { getScriptLock: () => ({ waitLock() {}, releaseLock() {} }) },
  Utilities: { formatDate: () => "20261206" },
  PropertiesService: { getScriptProperties: () => ({ getProperties: () => ({ ...store }), deleteProperty: (k) => delete store[k], setProperty: (k, v) => (store[k] = v) }) },
  GmailApp: { sendEmail: (...a) => sent.push(a) },
};
vm.createContext(ctx); vm.runInContext(src, ctx);
const post = (o) => JSON.parse(ctx.doPost({ postData: { contents: JSON.stringify(o) } }).t);
const id = "a".repeat(32);
const good = { install: id, to: "Mom@Example.com", subject: "Hi\r\nBcc: x@y.com", body: "hello" };
assert.deepStrictEqual(post(good), { ok: true });
assert.strictEqual(sent[0][0], "mom@example.com"); assert.ok(!/[\r\n]/.test(sent[0][1])); assert.ok(sent[0][2].includes("Sent with EV AI"));
for (const bad of [{ ...good, install: "short" }, { ...good, to: "a@b.com, c@d.com" }, { ...good, to: "nope" }, { ...good, subject: "" }, { ...good, body: "x".repeat(8001) }, null])
  assert.strictEqual(post(bad).ok, false);
assert.strictEqual(sent.length, 1);
// per-recipient limit (4), per-install limit (15), total limit
for (let i = 0; i < 3; i++) assert.strictEqual(post(good).ok, true);
assert.strictEqual(post(good).ok, false);
for (let i = 0; i < 11; i++) assert.strictEqual(post({ ...good, to: `p${i}@x.com` }).ok, true);
assert.strictEqual(post({ ...good, to: "late@x.com" }).error, "daily limit reached for this install");
store["t:20261206"] = "80"; assert.ok(post({ ...good, install: "b".repeat(32), to: "z@x.com" }).error.includes("busy"));
store["i:old:20250101"] = "5"; post({ ...good, install: "c".repeat(32), to: "q@x.com" }); assert.ok(!("i:old:20250101" in store));    // old counters are dropped
console.log("mail relay script OK");
