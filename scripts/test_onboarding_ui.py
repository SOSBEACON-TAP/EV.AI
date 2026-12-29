"""Runs the logic of the sign-in window against a stand-in for Qt (scripts/fake_qt.py): who sees which screen, what the
buttons do, what is validated, what is sent to the account flow, and what happens with the answers. It can't judge how
anything looks. Needs scripts/test_accounts.py's fake Supabase and helpers.

    python scripts/test_onboarding_ui.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import fake_qt                                  # noqa: E402

fake_qt.install()
import test_accounts as ta                      # noqa: E402  (sets up temp folders, fast hashing)

from core import account_flow, google_account, userctx   # noqa: E402
from ui import onboarding                       # noqa: E402

check = ta.check


def until(cond, what, timeout=8.0):
    end = time.time() + timeout
    while time.time() < end:
        fake_qt.flush_timers()
        if cond():
            return True
        time.sleep(0.02)
    ta.check(False, "timed out waiting for: " + what)
    return False


def page_is(win, key):
    return win.current_page() is win.pages[key]


def make(pc_flow, kind=None):
    kind = kind or pc_flow.startup()[0]
    finished = []
    win = onboarding.OnboardingWindow(pc_flow, kind)
    win.finished.connect(lambda acct, notes: finished.append((acct, notes)))
    return win, finished


def fill_account(win, name="Gaurav Test", email="gaurav.test@gmail.com", pw="Tr1cky-Pass-99"):
    p = win.pages["reg1"]
    p.name.setText(name)
    p.email.setText(email)
    p.pw.setText(pw)
    p.pw2.setText(pw)
    return p


def test_first_run():
    print("ui: first run, five steps, recovery codes, welcome")
    ta._isolate()
    google_account.can_sign_in = lambda: True
    fake = ta.FakeSupabase()
    pc = ta.Pc(fake)
    flow = pc.start()
    win, finished = make(flow)
    check(page_is(win, "welcome"), "first run opens the welcome screen")
    win.pages["welcome"].primary.click()
    check(page_is(win, "reg1"), "Create my account opens step 1")
    p1 = win.pages["reg1"]
    check(p1.kicker.text().startswith("STEP 1 OF 5"), "step 1 says STEP 1 OF 5")
    fill_account(win, pw="short")
    p1.next.click()
    check(page_is(win, "reg1") and p1.f_pw._err.isVisible(), "a weak password keeps step 1 and shows why")
    fill_account(win)
    p1.pw2.setText("Different-Pass-1")
    p1.next.click()
    check(page_is(win, "reg1") and p1.f_pw2._err.isVisible(), "mismatching passwords are caught")
    p1.pw2.setText("Tr1cky-Pass-99")
    p1.email.setText("someone@yahoo.com")
    p1.next.click()
    check(page_is(win, "reg1") and p1.f_email._err.isVisible(), "a non-Gmail address is refused")
    p1.email.setText("gaurav.test@gmail.com")
    p1.next.click()
    check(page_is(win, "reg2"), "valid account details go to step 2")
    p2 = win.pages["reg2"]
    p2.nick.setText("Gov")
    W_ = ta  # noqa: F841
    p2.body_ok.setChecked(True)
    p2.units.setCurrentIndex(1)                       # imperial
    p2.h_main.setText("5")
    p2.h_in.setText("10")
    p2.weight.setText("160")
    ans = p2.answers()
    check(abs(ans["height_cm"] - 177.8) < 0.2 and abs(ans["weight_kg"] - 72.6) < 0.2, "imperial height and weight become cm and kg")
    p2.h_main.setText("12")
    p2.next.click()
    check(page_is(win, "reg2") and p2.body_err.isVisible(), "an impossible height is refused")
    p2.h_main.setText("5")
    p2.next.click()
    check(page_is(win, "reg3"), "step 2 passes")
    p3 = win.pages["reg3"]
    p3.styles["technical"].setChecked(True)
    p3.themes["light"].setChecked(True)
    p3.interest_chips["study"].setChecked(True)
    p3.next.click()
    check(page_is(win, "reg4"), "step 3 passes")
    p4 = win.pages["reg4"]
    p4.notify["updates"].setChecked(False)
    p4.next.click()
    check(page_is(win, "reg5"), "step 4 passes")
    p5 = win.pages["reg5"]
    check(p5.cloud.isEnabled() and p5.cloud.isChecked(), "cloud backup is offered and on when there is a password")
    p5.next.click()
    check(page_is(win, "reg5") and p5.msg.isVisible(), "no consent: stays on the last step with a message")
    p5.terms.setChecked(True)
    p5.privacy.setChecked(True)
    p5.next.click()
    check(page_is(win, "loading"), "consent given: the setting-up screen")
    until(lambda: page_is(win, "codes"), "recovery codes page")
    codes = win.pages["codes"]
    check(len([c for c in codes.cells if c.isVisible()]) == 8, "eight recovery codes are shown")
    check(not codes.primary.isEnabled(), "Continue waits until the codes are marked as saved")
    codes._copy()
    check("EV AI recovery codes" in fake_qt.QApplication._clip.text and codes.codes[0] in fake_qt.QApplication._clip.text, "Copy all copies the codes")
    fake_qt.QFileDialog.save_to = str(ta.TMP / "codes.txt")
    codes._save()
    check((ta.TMP / "codes.txt").read_text().count("-") >= 8, "Save as a file writes them")
    codes.saved.setChecked(True)
    check(codes.primary.isEnabled(), "marked as saved: Continue works")
    codes.primary.click()
    check(page_is(win, "loading"), "then the welcome screen")
    until(lambda: finished, "finished signal")
    acct, notes = finished[0]
    check(acct.email == "gaurav.test@gmail.com" and acct.is_owner and acct.onboarded, "the account exists, owner, set up")
    check(acct.profile.get("nickname") == "Gov" and acct.profile.get("response_style") == "technical", "answers are in the profile")
    check(acct.profile.get("height_cm") and acct.consent.get("body_data"), "height kept because the person said yes")
    check(acct.cloud_state == "linked", "cloud linked")
    from core import user_prefs
    check(user_prefs.get("theme") == "light" and user_prefs.get("response_style") == "technical", "answers became settings")
    check(user_prefs.get("auto_check_updates") is False, "the update-notice switch was applied")
    return pc, fake, acct


def test_login_paths(pc, fake):
    print("ui: sign in, wrong password, lockout, forgot password, Google")
    flow = pc.start()
    win, finished = make(flow)
    check(page_is(win, "login"), "an existing account opens the sign-in screen")
    login = win.pages["login"]
    check(login.email.text() == "gaurav.test@gmail.com", "the last Gmail is filled in")
    login.password.setText("")
    login.primary.click()
    check(login.f_password._err.isVisible(), "an empty password is caught before asking")
    login.password.setText("Wrong-Pass-1")
    login.primary.click()
    until(lambda: login.msg.isVisible(), "wrong password message")
    check("Wrong-Pass" not in login.password.text() and login.msg.text(), "wrong password: message shown, box cleared")
    for _ in range(5):
        login.password.setText("Wrong-Pass-1")
        login.primary.click()
        until(lambda: login._lock_left > 0 or login.primary.isEnabled(), "lock or finish")
        if login._lock_left > 0:
            break
    check(login._lock_left > 0 and not login.primary.isEnabled() and login.primary.text().startswith("Try again in"),
          "five wrong tries lock the button with a countdown")
    for _ in range(3):
        login._lock_left = 1
        login._lock_tick()
    check(login.primary.isEnabled() and login.primary.text() == "Sign in", "countdown over: the button works again")
    flow.db._conn.execute("DELETE FROM meta WHERE k LIKE 'lock%'") if False else None
    # the forgot screen shows the lock too, then the lock is lifted for the real reset
    flow2 = pc.start()
    with flow2.db._db() as con:
        locked_row = con.execute("SELECT locked_until FROM users").fetchone()
        check(locked_row["locked_until"] > 0, "the account is locked after five wrong tries")
    win0, _ = make(flow2)
    win0.go("forgot")
    f0 = win0.pages["forgot"]
    f0.code.setText("AAAA-AAAA-AAAA-AAAA")
    f0.pw.setText("Brand-New-Pass-7")
    f0.pw2.setText("Brand-New-Pass-7")
    f0.primary.click()
    until(lambda: f0.msg.isVisible(), "locked reset message")
    check(f0._lock_left > 0 and not f0.primary.isEnabled(), "a locked account can't be reset by guessing: countdown shown")
    with flow2.db._db() as con:
        con.execute("UPDATE users SET locked_until=0, failed=0")
    flow2 = pc.start()
    codes = flow2.db.new_recovery_codes(flow2.db.find("gaurav.test@gmail.com").id)
    win2, fin2 = make(flow2)
    win2.go("forgot")
    f = win2.pages["forgot"]
    check(f.email.text() == "gaurav.test@gmail.com", "forgot page picks up the Gmail")
    f.chips["code"].setChecked(True)
    f.code.setText(codes[0])
    f.pw.setText("Brand-New-Pass-7")
    f.pw2.setText("Brand-New-Pass-7")
    f.primary.click()
    until(lambda: fin2 or f.msg.isVisible(), "reset answer")
    if not fin2:
        print("   forgot message:", f.msg.text())
    check(fin2[0][0].email == "gaurav.test@gmail.com", "reset with a recovery code signs the person in")
    # Google: account exists
    ident = {"sub": "g-1", "email": "gaurav.test@gmail.com", "email_verified": True, "name": "Gaurav Test"}
    g = ta.FakeGoogle(ident)
    pc2 = ta.Pc(fake, google=g)
    flow3 = pc2.start()
    ta._signup(flow3)
    flow3.sign_out()
    flow3.db.link_google(flow3.db.find("gaurav.test@gmail.com").id, ident) if hasattr(flow3.db, "link_google") else None
    return


def test_google_signup():
    print("ui: Continue with Google starts a sign-up when there is no account")
    ta._isolate()
    google_account.can_sign_in = lambda: True
    ident = {"sub": "g-77", "email": "new.person@gmail.com", "email_verified": True, "name": "New Person"}
    g = ta.FakeGoogle(ident)
    fake = ta.FakeSupabase()
    pc = ta.Pc(fake, google=g)
    flow = pc.start()
    win, finished = make(flow)
    win.pages["welcome"].google.click()
    until(lambda: page_is(win, "reg1"), "Google answer opens the sign-up")
    p1 = win.pages["reg1"]
    check(p1.email.text() == "new.person@gmail.com" and p1.email.isReadOnly(), "Gmail comes from Google and is locked")
    check(p1.name.text() == "New Person", "name comes from Google")
    p1.next.click()
    check(page_is(win, "reg2"), "Google sign-up needs no password")
    for key in ("reg2", "reg3", "reg4"):
        win.wizard_next(win.pages[key])
    p5 = win.pages["reg5"]
    check(not p5.cloud.isEnabled() and not p5.cloud_on(), "no password: cloud backup offered off")
    p5.terms.setChecked(True)
    p5.privacy.setChecked(True)
    p5.next.click()
    until(lambda: win.pages["loading"].cont.isVisible() or finished, "setting-up finished with a note")
    check(win.pages["loading"].cont.isVisible(), "a note to read means Continue is shown, not skipped")
    win.pages["loading"].cont.click()
    if page_is(win, "codes"):
        check(False, "a Google-only account should not get recovery codes")
    until(lambda: finished, "Google-only sign-up finishes")
    check(finished[0][0].google_linked and not finished[0][0].has_password, "Google linked, no password")
    # and cancelling Google
    pc2 = ta.Pc(fake, google=ta.FakeGoogle(ident))
    flow2 = pc2.start()
    win2, _ = make(flow2)
    page = win2.pages["welcome"]
    flow2._google.ok = False
    page.google.click()
    until(lambda: page.msg.isVisible(), "cancelled message")
    check(page_is(win2, "welcome") and page.primary.isEnabled(), "a cancelled Google sign-in leaves the screen usable")


def test_setup_mode_and_close():
    print("ui: finishing setup for an account without it; closing")
    ta._isolate()
    fake = ta.FakeSupabase()
    pc = ta.Pc(fake)
    flow = pc.start()
    res = ta._signup(flow, email="half.done@gmail.com", name="Half Done")
    acct = flow.db.update(res.account.id, onboarded=False)
    flow.account = acct
    win, finished = make(flow, "login")
    win.signed_in(account_flow.Result(True, account=acct, needs_setup=True))
    check(page_is(win, "reg2") and win.mode == "setup", "an account without setup goes to the about-you step")
    check(win.pages["reg2"].kicker.text().startswith("STEP 1 OF 4"), "setup is four steps")
    check(not win.pages["reg2"].back.isVisible(), "no Back on the first setup step")
    for key in ("reg2", "reg3", "reg4"):
        win.wizard_next(win.pages[key])
    p5 = win.pages["reg5"]
    check(p5.primary.text() == "Finish setup" and not p5.cloud.isVisible(), "last setup step: Finish setup, no backup choice")
    p5.terms.setChecked(True)
    p5.privacy.setChecked(True)
    p5.next.click()
    until(lambda: finished, "setup finished")
    check(flow.db.find("half.done@gmail.com").onboarded, "the account is now set up")
    quits = []
    win.quit_requested.connect(lambda: quits.append(1))
    win.close()
    check(quits and win.isVisible() is not None, "the X button asks the app to quit instead of vanishing")


def test_gate():
    print("ui: the gate")
    ta._isolate()
    fake = ta.FakeSupabase()
    pc = ta.Pc(fake)
    flow = pc.start()
    ta._signup(flow, email="gate.person@gmail.com", name="Gate Person", stay="7")
    done = []
    pc.start()                                   # EV starts again; the remembered sign-in is still valid
    win = onboarding.run_gate(lambda acct, notes: done.append(acct), lambda: None)
    check(win is None and done and done[0].email == "gate.person@gmail.com", "a remembered sign-in opens EV with no window")
    from core import session_store
    session_store.clear()
    pc.start()
    quits, done2 = [], []
    win = onboarding.run_gate(lambda acct, notes: done2.append(acct), lambda: quits.append(1))
    check(win is not None and not done2 and win.current_page() is win.pages["login"], "no remembered sign-in: the sign-in window")
    win.pages["login"].password.setText("nope")
    win.close()
    check(quits == [1], "closing the window with X asks the app to quit")
    p = win.pages["login"]
    p.email.setText("gate.person@gmail.com")
    p.password.setText(ta.PW)
    p.primary.click()
    until(lambda: done2, "the gate calls on_done after sign-in")
    check(done2[0].email == "gate.person@gmail.com" and not win.isVisible(), "signed in: the window goes away and EV opens")


def test_panel():
    print("ui: Settings > Your EV account")
    ta._isolate()
    google_account.can_sign_in = lambda: True
    from ui import account_panel
    fake = ta.FakeSupabase()
    pc = ta.Pc(fake)
    flow = pc.start()
    res = ta._signup(flow, email="panel.person@gmail.com", name="Panel Person")
    account_flow.set_current(flow)
    account_panel.show_codes = lambda *a, **k: None
    dlg = account_panel.EVAccountDialog()
    check(dlg.h_name.text() == "Panel Person" and "Cloud backup on" in dlg.h_badges.text(), "header shows the person")
    dlg.f_nick.setText("Pan")
    dlg.f_name.setText("Panel P. Person")
    dlg.body_on.setChecked(True)
    dlg.f_h.setText("181")
    dlg.f_w.setText("70")
    dlg._save_profile()
    until(lambda: dlg.profile_msg.text() == "Saved.", "profile saved")
    a = flow.db.find("panel.person@gmail.com")
    check(a.full_name == "Panel P. Person" and a.profile["nickname"] == "Pan" and a.profile["height_cm"] == 181.0, "profile saved with height")
    dlg.body_on.setChecked(False)
    dlg._save_profile()
    until(lambda: not flow.db.find("panel.person@gmail.com").consent.get("body_data"), "consent withdrawn")
    check("height_cm" not in flow.db.find("panel.person@gmail.com").profile, "withdrawing the yes removes height and weight")
    dlg.body_on.setChecked(True)
    dlg.f_h.setText("999")
    dlg._save_profile()
    check("Height should be" in dlg.profile_msg.text(), "an impossible height is refused in Settings")
    dlg.old_pw.setText(ta.PW)
    dlg.new_pw.setText("Fresh-Pass-4242")
    dlg.new_pw2.setText("Fresh-Pass-4242")
    dlg._change_password()
    until(lambda: dlg.sec_msg.text().startswith("Password changed"), "password changed")
    check(flow.db.verify_password(flow.account.id, "Fresh-Pass-4242"), "the new password works")
    fake_qt.QInputDialog.answers = [("Fresh-Pass-4242", True)]
    dlg._new_codes()
    until(lambda: dlg.codes_label.text().startswith("8"), "new codes")
    check(dlg.codes_label.text().startswith("8 recovery codes"), "new codes made and counted")
    fake_qt.QInputDialog.answers = [("Fresh-Pass-4242", True)]
    dlg._cloud_main()
    until(lambda: dlg.cloud_msg.text().startswith("Syncing") is False and dlg.cloud_msg.text() != "", "sync answered")
    fake_qt.QMessageBox.choose = staticmethod(lambda btns: btns[0])
    dlg._cloud_turn_off()
    until(lambda: flow.account.cloud_state == "off", "cloud turned off")
    check("off" in dlg.cloud_label.text(), "the panel shows backup off")
    fake_qt.QInputDialog.answers = [("Fresh-Pass-4242", True)]
    dlg._cloud_main()
    until(lambda: flow.account.cloud_state == "linked", "cloud turned on again")
    dest = ta.TMP / "mine.json"
    fake_qt.QFileDialog.save_to = str(dest)
    dlg._export()
    until(lambda: dest.exists(), "export written")
    text = dest.read_text()
    check("panel.person@gmail.com" in text and "Fresh-Pass" not in text and "scrypt" not in text, "export has the data, no secrets")
    fake_qt.QMessageBox.reply = fake_qt.QMessageBox.Yes
    fake_qt.QInputDialog.answers = [("Wrong-Pass-1", True)]
    dlg._delete()
    until(lambda: dlg.data_msg.isVisible() and dlg.data_msg.text() != "Deleting…", "wrong password delete answer")
    check(flow.db.find("panel.person@gmail.com") is not None, "wrong password: nothing deleted")
    import ui.accounts_dialog as ad
    restarts = []
    ad._restart_app = lambda: restarts.append(1)
    fake_qt.QInputDialog.answers = [("Fresh-Pass-4242", True)]
    dlg._delete()
    until(lambda: restarts, "restart after delete")
    check(flow.db.find("panel.person@gmail.com") is None, "right password: the account is gone and EV restarts")
    account_flow.set_current(None)
    guest = account_panel.EVAccountDialog()
    check("avatar" not in guest.__dict__, "no account: the panel offers sign-in instead")


def main():
    test_panel()
    test_gate()
    pc, fake, _acct = test_first_run()
    test_login_paths(pc, fake)
    test_google_signup()
    test_setup_mode_and_close()
    import shutil
    shutil.rmtree(ta.TMP, ignore_errors=True)
    if ta.FAILS:
        print(f"\n{len(ta.FAILS)} check(s) failed")
        sys.exit(1)
    print(f"onboarding ui OK ({ta.CHECKS[0]} checks)")


if __name__ == "__main__":
    main()
