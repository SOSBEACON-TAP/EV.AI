/**
 * EV AI mail relay (Google Apps Script).
 *
 * Lets EV AI send an email from the EV mailbox WITHOUT any password inside the app. You deploy this once, while signed in to the EV
 * Gmail account; the script runs as that account and Google keeps the credentials. See relay/README.md.
 *
 * Request  (POST, JSON):  { "install": "<32 hex chars>", "to": "a@b.com", "subject": "...", "body": "...", "reply_to": "optional@x.com" }
 * Response (JSON):        { "ok": true } or { "ok": false, "error": "..." }
 *
 * Abuse limits (Gmail itself allows about 100 messages a day for a normal account, so these stay below that):
 *   per install  : 15 emails a day        per recipient: 4 emails a day (from everyone together)        whole relay: 80 a day
 */
var LIMIT_INSTALL = 15, LIMIT_RECIPIENT = 4, LIMIT_TOTAL = 80;
var EMAIL_RE = /^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$/;
var FOOTER = "\n\n--\nSent with EV AI by one of its users. This is an automatic message from the EV AI mailbox; " +
             "replies only reach the sender if they gave a reply address.";

/** Pure decision: returns {ok:false,error} or {ok:true, keys:[...]} given the stored counters. No Google services used. */
function evCheck(req, counts, today) {
  if (!req || typeof req !== "object") return { ok: false, error: "bad request" };
  var install = String(req.install || ""), to = String(req.to || "").trim().toLowerCase();
  var subject = String(req.subject || "").replace(/[\r\n]+/g, " ").trim();
  var body = String(req.body || "");
  if (!/^[0-9a-f]{32}$/.test(install)) return { ok: false, error: "bad install id" };
  if (!EMAIL_RE.test(to) || to.length > 200) return { ok: false, error: "bad recipient" };
  if (!subject || subject.length > 200) return { ok: false, error: "bad subject" };
  if (!body || body.length > 8000) return { ok: false, error: "bad message" };
  var kI = "i:" + install + ":" + today, kR = "r:" + to + ":" + today, kT = "t:" + today;
  if ((counts[kI] || 0) >= LIMIT_INSTALL) return { ok: false, error: "daily limit reached for this install" };
  if ((counts[kR] || 0) >= LIMIT_RECIPIENT) return { ok: false, error: "that address already got the daily maximum" };
  if ((counts[kT] || 0) >= LIMIT_TOTAL) return { ok: false, error: "the mail service is busy today, try tomorrow" };
  return { ok: true, to: to, subject: subject, body: body, keys: [kI, kR, kT] };
}

function doPost(e) {
  var out = function (o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); };
  var lock = LockService.getScriptLock();
  try {
    lock.waitLock(10000);
    var req = JSON.parse(e.postData.contents);
    var props = PropertiesService.getScriptProperties();
    var today = Utilities.formatDate(new Date(), "UTC", "yyyyMMdd");
    var all = props.getProperties(), counts = {};
    Object.keys(all).forEach(function (k) {                   // forget counters from earlier days so the store stays small
      if (k.slice(-8) !== today) props.deleteProperty(k); else counts[k] = parseInt(all[k], 10) || 0;
    });
    var d = evCheck(req, counts, today);
    if (!d.ok) return out(d);
    var opts = { name: "EV AI" };
    var rt = String(req.reply_to || "").trim();
    if (EMAIL_RE.test(rt) && rt.length <= 200) opts.replyTo = rt;
    GmailApp.sendEmail(d.to, d.subject, d.body + FOOTER, opts);
    d.keys.forEach(function (k) { props.setProperty(k, String((counts[k] || 0) + 1)); });
    return out({ ok: true });
  } catch (err) {
    return out({ ok: false, error: "relay error" });
  } finally {
    try { lock.releaseLock(); } catch (x) {}
  }
}

function doGet() {            // a quick "is it deployed?" check in the browser
  return ContentService.createTextOutput("EV AI mail relay is running.");
}
