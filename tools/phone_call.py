"""
tools/phone_call.py
--------------------
CALL PHONE: start a phone call to a saved contact (or a number).

Ways to call, chosen by the "call_route" setting (default "auto"; auto tries them in this order):
  1. THIS COMPUTER, only when Microsoft Phone Link is installed (so Windows never opens some unrelated program for the call).
  2. YOUR PHONE, when the EV phone app is connected.
  0. EV FRIEND (free, no phone, no WhatsApp): when the name is one of your EV AI friends, the call goes over the internet between the two
     computers (mic and speakers); the friend presses ANSWER in their EV AI. This cannot reach a normal phone number.
  3. WHATSAPP: opens the chat with that number in the WhatsApp desktop app (or WhatsApp Web); press the call icon there.
Details:
  * THIS COMPUTER: Windows opens the number in the program that handles phone links (Microsoft Phone Link once your phone is
    paired with it, or Teams / Skype). The call's sound then plays through the computer. EV only hands over the number; it never
    needs your phone's password and never dials behind your back, because you press Call in that program.
  * YOUR PHONE: EV sends the number to the connected EV phone app, which shows a call card; you tap the green button there.
"""

import os
import sys
import webbrowser

from core import devices, user_prefs, winapps
from tools import contacts


def _call_from_computer(number: str, label: str) -> tuple[bool, str]:
    if sys.platform != "win32":
        return False, "Calling from the computer works on Windows only."
    if not winapps.computer_calling_available():
        return False, ("This computer has nothing to place calls with. Install Microsoft Phone Link (it is free in the Microsoft Store) "
                       "and pair your phone with it.")
    try:
        os.startfile("tel:" + number)      # opens Phone Link / Teams / Skype with the number ready
    except OSError as e:
        return False, f"Windows could not open a calling app: {e}"
    return True, f"Opened your calling app for {label or number}. Press Call there if it is not already ringing."


def _call_via_whatsapp(number: str, label: str) -> tuple[bool, str]:
    """Opens the WhatsApp chat with this number (desktop app when installed, else WhatsApp Web); the call icon is one click away."""
    digits = "".join(ch for ch in (number or "") if ch.isdigit())
    if not number.startswith("+") or not 8 <= len(digits) <= 15:
        return False, "WhatsApp needs the number with its country code, for example +91 98765 43210."
    try:
        if sys.platform == "win32" and winapps.whatsapp_desktop_installed():
            os.startfile(f"whatsapp://send?phone={digits}")
            where = "WhatsApp"
        else:
            webbrowser.open(f"https://wa.me/{digits}")
            where = "WhatsApp Web"
    except Exception as e:
        return False, f"Could not open WhatsApp: {e}"
    return True, f"Opened {where} with {label or number}. Press the phone icon at the top of the chat to call."


def place_call(number: str, label: str = "", route: str = "") -> tuple[bool, str, str]:
    """Returns (ok, message, route_used). `route` is auto | computer | phone | whatsapp ("" means the saved setting)."""
    route = (route or user_prefs.get("call_route") or "auto").lower()
    if route == "computer":
        ok, msg = _call_from_computer(number, label)
        return ok, msg, "computer"
    if route == "phone":
        ok, msg = devices.call_via_phone(number, label)
        return ok, msg, "phone"
    if route == "whatsapp":
        ok, msg = _call_via_whatsapp(number, label)
        return ok, msg, "whatsapp"
    # auto: the best way that really exists on this setup, never an unrelated program that happens to own tel: links
    why = []
    if winapps.phone_link_installed():
        ok, msg = _call_from_computer(number, label)
        if ok:
            return True, msg, "computer"
        why.append(msg)
    if devices.connected_id():
        ok, msg = devices.call_via_phone(number, label)
        if ok:
            return True, msg, "phone"
        why.append(msg)
    ok, msg = _call_via_whatsapp(number, label)
    if ok:
        return True, msg, "whatsapp"
    why.append(msg)
    return False, " ".join(why), "whatsapp"


def _friend_id(to: str) -> str | None:
    try:
        from core import friends as fr
        return fr.get().find(to) if not contacts.clean_phone(to) else None
    except Exception:
        return None


def call_phone(to: str, confirmed: bool = False, via: str = "") -> dict:
    """Call a saved contact by name, or a phone number (with country code). `via` can be "friend", "computer", "phone" or "whatsapp".
    An EV friend's name is called over the internet from this computer (free); everything else follows the routes above."""
    route = (via or user_prefs.get("call_route") or "auto").lower()
    if route in ("auto", "friend") and _friend_id(to):
        from tools import friend_tools
        r = friend_tools.friend_call(to, confirmed=confirmed)
        if "error" in r or "confirmation_required" in r:
            return r
        return {"status": "calling", "contact": r.get("name", to), "from": "ev friend", "note": r.get("note", "Ringing over EV AI.")}
    if route == "friend":
        return {"error": f"'{to}' is not one of your EV friends. Add them in EV ACTIONS, FRIENDS first (they need EV AI too)."}
    number = contacts.phone_for(to)
    if not number:
        return {"error": f"I don't have a phone number for '{to}'. Say the number with the country code, "
                         "or save the contact first (EV ACTIONS, SAVED CONTACTS)."}
    name = "" if contacts.clean_phone(to) else contacts.display_name(to)
    if not confirmed and user_prefs.get("confirm_before_sending"):
        return {"confirmation_required": True,
                "message": f"This will start a call to {name or number}. Ask the user to confirm first."}
    ok, msg, route = place_call(number, name, via if via in ("computer", "phone", "whatsapp", "friend") else "")
    return {"status": "calling", "contact": name or number, "from": route, "note": msg} if ok else {"error": msg}
