"""AI tools for SEND LATER."""
from core import scheduled_sends as s


def schedule_message(kind: str, to: str, body: str, subject: str = "", when: str = "", in_minutes: int = 0) -> dict:
    return s.add(kind, to, body, subject, when, in_minutes)


def list_scheduled() -> dict:
    items = s.pending()
    return {"count": len(items), "scheduled": [{"id": i["id"], "what": s.describe(i)} for i in items]}


def cancel_scheduled(id: str) -> dict:
    return {"status": "cancelled"} if s.cancel((id or "").strip()) else {"error": "No waiting message has that id."}
