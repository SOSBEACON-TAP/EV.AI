"""
tools/google_tools.py
-----------------------
What EV can do once your Google account is linked (Settings -> AI, email & voice -> GOOGLE):
read your calendar, add an event, and bring in your Google Contacts.
"""
from core import google_account as g
from core import user_prefs

_NOT_LINKED = {"error": "Your Google account is not linked yet. Open Settings -> AI, email & voice -> GOOGLE and press CONNECT."}


def calendar_upcoming(days: int = 7) -> dict:
    if not g.connected():
        return _NOT_LINKED
    try:
        ev = g.upcoming_events(days)
    except g.GoogleError as e:
        return {"error": str(e)}
    return {"events": ev, "count": len(ev)} if ev else {"events": [], "note": f"Nothing on your calendar in the next {days} day(s)."}


def calendar_add(title: str, start: str, minutes: int = 60, where: str = "", confirmed: bool = False) -> dict:
    if not g.connected():
        return _NOT_LINKED
    if not confirmed and user_prefs.get("confirm_before_sending"):
        return {"confirmation_required": True, "message": f"This will add '{title}' at {start} to your Google Calendar. Ask the user to confirm."}
    try:
        return {"status": "added", **g.add_event(title, start, minutes, where)}
    except g.GoogleError as e:
        return {"error": str(e)}


def import_google_contacts() -> dict:
    if not g.connected():
        return _NOT_LINKED
    try:
        return {"status": "imported", **g.import_contacts()}
    except g.GoogleError as e:
        return {"error": str(e)}
