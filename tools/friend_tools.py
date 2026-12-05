"""AI tools for FRIENDS (other EV AI users): send a request, text, call."""
import webbrowser

from core import friends as fr
from core import user_prefs


def _who(who: str):
    f = fr.get()
    fid = f.find(who)
    return f, fid


def list_friends() -> dict:
    f = fr.get()
    return {"friends": [x["name"] for x in f.friends() if x["state"] == "friend"],
            "waiting_for_you_to_accept": [x["name"] for x in f.friends() if x["state"] == "pending_in"],
            "your_friend_code": f.my_code()}


def friend_request(code: str) -> dict:
    return fr.get().send_request(code)


def friend_message(friend: str, text: str, confirmed: bool = False) -> dict:
    f, fid = _who(friend)
    if not fid:
        return {"error": f"'{friend}' is not one of your EV friends. Ask for their friend code and send a request first."}
    if not confirmed and user_prefs.get("confirm_before_sending"):
        return {"confirmation_required": True, "message": f"This will text {f.d['friends'][fid]['name']} on EV AI. Ask the user to confirm first."}
    return f.send_text(fid, text)


def friend_call(friend: str, confirmed: bool = False) -> dict:
    f, fid = _who(friend)
    if not fid:
        return {"error": f"'{friend}' is not one of your EV friends."}
    if not confirmed and user_prefs.get("confirm_before_sending"):
        return {"confirmation_required": True, "message": f"This will ring {f.d['friends'][fid]['name']} on EV AI. Ask the user to confirm first."}
    r = f.start_call(fid)
    if "url" in r:
        try:
            webbrowser.open(r["url"])
        except Exception:
            pass
        r["note"] = "Ringing. The call room is opening in your browser; your friend joins when they press ANSWER."
    return r
