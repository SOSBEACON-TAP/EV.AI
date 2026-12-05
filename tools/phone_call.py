"""
tools/phone_call.py
--------------------
CALL PHONE: start a phone call to a saved contact (or a number).

Two ways, chosen by the "call_route" setting (default "auto"):
  * THIS COMPUTER: Windows opens the number in the program that handles phone links (Microsoft Phone Link once your phone is
    paired with it, or Teams / Skype). The call's sound then plays through the computer. EV only hands over the number; it never
    needs your phone's password and never dials behind your back, because you press Call in that program.
  * YOUR PHONE: EV sends the number to the connected EV phone app, which shows a call card; you tap the green button there.
"""

import os
import sys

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


def place_call(number: str, label: str = "", route: str = "") -> tuple[bool, str, str]:
    """Returns (ok, message, route_used). `route` is auto | computer | phone ("" means the saved setting)."""
    route = (route or user_prefs.get("call_route") or "auto").lower()
    if route in ("auto", "computer"):
        ok, msg = _call_from_computer(number, label)
        if ok:
            return True, msg, "computer"
        if route == "computer":
            return False, msg, "computer"
        # auto: fall through to the phone, but keep the reason in case that fails too
        ok2, msg2 = devices.call_via_phone(number, label)
        return ok2, (msg2 if ok2 else f"{msg} {msg2}"), "phone"
    ok, msg = devices.call_via_phone(number, label)
    return ok, msg, "phone"


def call_phone(to: str, confirmed: bool = False, via: str = "") -> dict:
    """Call a saved contact by name, or a phone number (with country code). `via` can be "computer" or "phone"."""
    number = contacts.phone_for(to)
    if not number:
        return {"error": f"I don't have a phone number for '{to}'. Say the number with the country code, "
                         "or save the contact first (EV ACTIONS, SAVED CONTACTS)."}
    name = "" if contacts.clean_phone(to) else contacts.display_name(to)
    if not confirmed and user_prefs.get("confirm_before_sending"):
        return {"confirmation_required": True,
                "message": f"This will start a call to {name or number}. Ask the user to confirm first."}
    ok, msg, route = place_call(number, name, via if via in ("computer", "phone") else "")
    return {"status": "calling", "contact": name or number, "from": route, "note": msg} if ok else {"error": msg}
