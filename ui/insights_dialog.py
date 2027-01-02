"""App Usage Insights window: time per application, category totals and a
7-day trend, all from the local database (core/app_usage.py). Also holds the
privacy controls: pause tracking, exclude apps, clear history."""

from datetime import date

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from core import app_usage, user_prefs
from ui import theme as _theme
from ui.wrapcheck import WrapCheckBox
from ui.theme import dialog_stylesheet


from core import parent_report


class _HBars(QWidget):
    """Horizontal bars: label on the left, bar, value on the right."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[tuple[str, float, str]] = []     # (label, value, value text)
        self.setMinimumHeight(40)

    def set_rows(self, rows) -> None:
        self._rows = rows
        self.setMinimumHeight(max(40, 26 * len(rows) + 8))
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            hl = _theme.highlight()
            text = self.palette().color(self.foregroundRole())
            if not self._rows:
                p.setPen(text)
                p.drawText(self.rect(), Qt.AlignCenter, "Nothing recorded yet")
                return
            top = max(v for _, v, _ in self._rows) or 1.0
            label_w, value_w = 120, 70
            bar_x, bar_w = label_w + 8, max(20, self.width() - label_w - value_w - 20)
            font = QFont(self.font())
            p.setFont(font)
            for i, (label, value, shown) in enumerate(self._rows):
                y = 4 + i * 26
                p.setPen(text)
                p.drawText(QRectF(0, y, label_w, 22), Qt.AlignVCenter | Qt.AlignLeft,
                           p.fontMetrics().elidedText(label, Qt.ElideRight, label_w))
                track = QRectF(bar_x, y + 5, bar_w, 12)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(128, 150, 180, 45))
                p.drawRoundedRect(track, 6, 6)
                fill = QRectF(bar_x, y + 5, max(3.0, bar_w * value / top), 12)
                p.setBrush(hl)
                p.drawRoundedRect(fill, 6, 6)
                p.setPen(text)
                p.drawText(QRectF(bar_x + bar_w + 8, y, value_w, 22), Qt.AlignVCenter | Qt.AlignLeft, shown)
        finally:
            p.end()


class _DayBars(QWidget):
    """Seven vertical bars, one per day."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._days: list[tuple[str, float]] = []
        self.setMinimumHeight(120)

    def set_days(self, days) -> None:
        self._days = days
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            if not self._days:
                return
            hl = _theme.highlight()
            text = self.palette().color(self.foregroundRole())
            top = max(v for _, v in self._days) or 1.0
            n = len(self._days)
            slot = self.width() / n
            base = self.height() - 34
            for i, (iso, value) in enumerate(self._days):
                h = max(2.0, (base - 14) * value / top) if value > 0 else 2.0
                x = i * slot + slot * 0.2
                p.setPen(Qt.NoPen)
                p.setBrush(hl if iso == date.today().isoformat() else QColor(hl.red(), hl.green(), hl.blue(), 130))
                p.drawRoundedRect(QRectF(x, base - h, slot * 0.6, h), 4, 4)
                p.setPen(text)
                day = date.fromisoformat(iso)
                p.drawText(QRectF(i * slot, base + 4, slot, 16), Qt.AlignCenter, day.strftime("%a"))
                p.drawText(QRectF(i * slot, base + 18, slot, 14), Qt.AlignCenter,
                           app_usage.fmt_duration(value) if value else "–")
        finally:
            p.end()


class InsightsDialog(QDialog):
    _report_done = Signal(dict)
    _phone_done = Signal(object)             # worker thread -> window (a plain QTimer from a thread never fires)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._phone_days = None              # the phone's per-day numbers once it has answered
        self.setWindowTitle("App Usage Insights")
        self.setStyleSheet(dialog_stylesheet(user_prefs.get("theme")))
        # The window can be taller than a laptop screen, so everything sits in a scroll area and the window
        # is sized to fit the screen it opens on.
        try:
            avail = (parent.screen() if parent is not None else self.screen()).availableGeometry().height()
        except Exception:
            avail = 800
        self.resize(540, max(380, min(640, int(avail * 0.8))))
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.horizontalScrollBar().valueChanged.connect(lambda _v, _b=scroll.horizontalScrollBar(): _b.setValue(0))   # never sideways
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        root = QVBoxLayout(content)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        top = QHBoxLayout()
        self._period = QComboBox()
        for label, key in (("Today", "today"), ("Yesterday", "yesterday"),
                           ("Last 7 days", "week"), ("Last 30 days", "month")):
            self._period.addItem(label, key)
        self._period.currentIndexChanged.connect(self.refresh)
        top.addWidget(self._period)
        top.addStretch(1)
        self._total = QLabel("")
        top.addWidget(self._total)
        root.addLayout(top)

        root.addWidget(self._section("TOP APPLICATIONS"))
        self._apps = _HBars()
        root.addWidget(self._apps)
        root.addWidget(self._section("TOP WEBSITES  (from the Chrome extension)"))
        self._sites = _HBars()
        root.addWidget(self._sites)
        root.addWidget(self._section("CATEGORIES"))
        self._cats = _HBars()
        root.addWidget(self._cats)
        root.addWidget(self._section("LAST 7 DAYS"))
        self._week = _DayBars()
        root.addWidget(self._week, 1)

        root.addWidget(self._section("SHORTS  (scrolled = every short that came on screen, watched = on screen 10 seconds or more)"))
        self._shorts_laptop = QLabel("")
        self._shorts_laptop.setWordWrap(True)
        root.addWidget(self._shorts_laptop)
        self._shorts_phone = QLabel("Phone: connect it in Settings, Connected device, to see its shorts here.")
        self._shorts_phone.setWordWrap(True)
        root.addWidget(self._shorts_phone)

        root.addWidget(self._section("ON YOUR PHONE  (what you did there, today and this week)"))
        self._phone_note = QLabel("")
        self._phone_note.setWordWrap(True)
        root.addWidget(self._phone_note)
        self._phone_today = _HBars()
        root.addWidget(self._phone_today)
        self._phone_week = _DayBars()
        root.addWidget(self._phone_week)
        self._phone_done.connect(self._on_phone)
        self._phone_btn = QPushButton("REFRESH PHONE")
        self._phone_btn.clicked.connect(self._load_phone)
        root.addWidget(self._phone_btn)

        root.addWidget(self._section("PRIVACY"))
        self._track = WrapCheckBox("Track which app I'm using (stored only on this computer)")
        self._track.setChecked(user_prefs.get("usage_tracking"))
        self._track.toggled.connect(lambda on: user_prefs.set_value("usage_tracking", on))
        root.addWidget(self._track)
        self._web = WrapCheckBox("Track websites too (needs the EV Chrome extension; only the site name and time, never pages)")
        self._web.setChecked(user_prefs.get("web_tracking"))
        self._web.toggled.connect(lambda on: user_prefs.set_value("web_tracking", on))
        root.addWidget(self._web)
        ex_row = QHBoxLayout()
        ex_row.addWidget(QLabel("Never record:"))
        self._exclude = QLineEdit(user_prefs.get("usage_excluded"))
        self._exclude.setPlaceholderText("program names, e.g. discord, spotify")
        self._exclude.editingFinished.connect(
            lambda: user_prefs.set_value("usage_excluded", self._exclude.text().strip()))
        ex_row.addWidget(self._exclude, 1)
        root.addLayout(ex_row)
        root.addWidget(self._section("SEND REPORT TO A PARENT"))
        pr = QHBoxLayout()
        self._parent = QLineEdit(user_prefs.get("parent_email"))
        self._parent.setPlaceholderText("Parent's email address")
        self._parent.editingFinished.connect(lambda: user_prefs.set_value("parent_email", self._parent.text().strip()))
        pr.addWidget(self._parent, 1)
        self._report_period = QComboBox()
        for label, key in (("Last 7 days", "week"), ("Today", "today"), ("Yesterday", "yesterday"), ("Last 30 days", "month")):
            self._report_period.addItem(label, key)
        i = self._report_period.findData(user_prefs.get("parent_report_period") or "week")
        self._report_period.setCurrentIndex(max(0, i))
        self._report_period.currentIndexChanged.connect(
            lambda _: user_prefs.set_value("parent_report_period", self._report_period.currentData()))
        pr.addWidget(self._report_period)
        self._send_btn = QPushButton("SEND REPORT NOW")
        self._send_btn.clicked.connect(self._send_report)
        self._report_done.connect(self._on_report_done)
        pr.addWidget(self._send_btn)
        root.addLayout(pr)
        self._parent2 = QLineEdit(user_prefs.get("parent_email2"))
        self._parent2.setPlaceholderText("Second email address (optional): gets the same report, every week too")
        self._parent2.editingFinished.connect(
            lambda: user_prefs.set_value("parent_email2", self._parent2.text().strip()))
        root.addWidget(self._parent2)
        self._weekly = WrapCheckBox("Send the week report automatically every 7 days (EV must be running)")
        self._weekly.setChecked(user_prefs.get("parent_report_weekly"))
        self._weekly.toggled.connect(lambda on: user_prefs.set_value("parent_report_weekly", on))
        root.addWidget(self._weekly)
        self._report_note = QLabel(self._last_text())
        self._report_note.setWordWrap(True)
        root.addWidget(self._report_note)

        btn_row = QHBoxLayout()
        clear = QPushButton("Clear all history")
        clear.clicked.connect(self._clear)
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        btn_row.addWidget(clear)
        btn_row.addStretch(1)
        btn_row.addWidget(close)
        root.addLayout(btn_row)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(15000)
        self.refresh()
        self._load_phone()

    def _load_phone(self) -> None:
        from core import devices, usage_sync
        if not devices.connected_id():
            self._phone_note.setText("No phone is connected. Connect it in Settings, Connected device, to see its usage here.")
            self._phone_today.set_rows([])
            self._phone_week.set_days([])
            return
        self._phone_note.setText("Asking your phone…")
        self._phone_btn.setEnabled(False)

        def work():
            try:
                r = usage_sync.sync_now()
            except Exception:
                r = None
            self._phone_done.emit(r)

        import threading
        threading.Thread(target=work, daemon=True).start()

    def _on_phone(self, data) -> None:
        self._phone_btn.setEnabled(True)
        days = (data or {}).get("days") or []
        if not days:
            self._phone_note.setText("No phone summary yet. Open EV on the phone, Insights, then press REFRESH PHONE here. "
                                     "(It only sends app names and times.)")
            self._phone_today.set_rows([])
            self._phone_week.set_days([])
            return
        from datetime import datetime
        when = datetime.fromtimestamp(int(data.get("ts") or 0)).strftime("%d %b %H:%M")
        self._phone_note.setText(f"Phone summary from {when}.")
        self._phone_days = days
        self.refresh()
        today = days[-1]
        self._phone_today.set_rows([(n, float(sec), app_usage.fmt_duration(sec)) for n, sec in today.get("a", [])])
        self._phone_week.set_days([(d["d"], float(d.get("t", 0))) for d in days])

    @staticmethod
    def _last_text() -> str:
        last = user_prefs.get("parent_report_last")
        try:
            from core import google_account as _g
            who = f"the Google account {_g.account_email()}" if _g.connected() and _g.account_email() else "the account set in Settings"
        except Exception:
            who = "the account set in Settings"
        return (f"The report lists app names, website names and times, sent by email from {who} (the sender name shows as EV AI). "
                + (f"Last sent: {last.replace('T', ' ')}." if last else "Not sent yet."))

    def _send_report(self) -> None:
        from core import parent_report
        user_prefs.set_value("parent_email", self._parent.text().strip())
        if not parent_report.valid(self._parent.text()):
            self._report_note.setText("Type a valid email address first.")
            return
        second = self._parent2.text().strip()
        user_prefs.set_value("parent_email2", second)
        if second and not parent_report.valid(second):
            self._report_note.setText("The second email address isn't valid. Fix it or clear it.")
            return
        self._send_btn.setEnabled(False)
        self._report_note.setText("Sending…")
        period = self._report_period.currentData() or "week"      # its own choice: not the day shown above

        def work():
            try:
                r = parent_report.send(period)
            except Exception as e:
                r = {"error": f"Could not send the report: {e}"}
            self._report_done.emit(r)

        import threading
        threading.Thread(target=work, daemon=True).start()

    def _on_report_done(self, r: dict) -> None:
        self._send_btn.setEnabled(True)
        if "error" not in r:
            self._weekly.setChecked(True)
        self._report_note.setText(r.get("error") or (r.get("warning", "") + " " if r.get("warning") else "") + ("Sent. From now on the week report goes out by itself every 7 days "
                                                      "(untick the box to stop). " + self._last_text()))

    @staticmethod
    def _section(text: str) -> QLabel:
        label = QLabel(text)
        label.setProperty("role", "section")
        label.setWordWrap(True)                      # a long heading must wrap, not push the window wider than the screen
        label.setMinimumWidth(0)
        return label

    def refresh(self) -> None:
        period = self._period.currentData()
        apps = app_usage.app_totals(period)
        total = sum(s for _, s in apps)
        self._total.setText(f"Total: {app_usage.fmt_duration(total)}")
        self._apps.set_rows([(app_usage.friendly(a), s, app_usage.fmt_duration(s)) for a, s in apps[:8]])
        self._sites.set_rows([(parent_report.site_name(h), sec, app_usage.fmt_duration(sec)) for h, sec in app_usage.site_totals(period)[:8]])
        cats = app_usage.category_totals(period)
        self._cats.set_rows([(c, s, app_usage.fmt_duration(s)) for c, s in cats.items() if s > 0])
        self._week.set_days(app_usage.daily_totals(7))
        try:
            from core import shorts                      # parent_report is imported at the top: a local import here would shadow it
            ds = parent_report._period_days(period)
            sh, vd = shorts.range_counts(ds)
            self._shorts_laptop.setText("Laptop: " + parent_report._count_words(sh, vd, shorts.range_watched(ds)))
            if self._phone_days is not None:
                ph = parent_report.phone_shorts_from(self._phone_days, period)
                self._shorts_phone.setText("Phone: " + parent_report.phone_words(ph) if ph else "Phone: nothing sent yet.")
        except Exception as e:
            print(f"[EV AI] shorts line skipped: {e}")

    def _clear(self) -> None:
        if QMessageBox.question(self, "Clear history", "Delete all recorded app usage? This can't be undone.") \
                == QMessageBox.Yes:
            app_usage.clear_history()
            self.refresh()
