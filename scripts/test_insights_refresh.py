"""Insights: refresh() must run (it once raised UnboundLocalError, so the window would not open)."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fake_qt
fake_qt.install()
from ui import insights_dialog as m


class Rows:
    def __init__(self): self.rows = None
    def set_rows(self, r): self.rows = r
    def set_days(self, d): self.days = d


class Lbl:
    text = ""
    def setText(self, t): self.text = t


from core import app_usage
app_usage.site_totals = lambda period: [("www.youtube.com", 120), ("github.com", 60)]      # real data makes the site-name lookup run
app_usage.app_totals = lambda period: [("chrome.exe", 300)]

for period in ("today", "yesterday", "week", "month"):
    me = SimpleNamespace(_period=SimpleNamespace(currentData=lambda p=period: p), _total=Lbl(), _apps=Rows(), _sites=Rows(),
                         _cats=Rows(), _week=Rows(), _shorts_laptop=Lbl(), _shorts_phone=Lbl(), _phone_days=None)
    m.InsightsDialog.refresh(me)
    assert me._total.text.startswith("Total:"), me._total.text
    assert me._sites.rows and me._apps.rows, "rows built"
    assert me._shorts_laptop.text.startswith("Laptop:"), me._shorts_laptop.text
print("insights refresh OK")
