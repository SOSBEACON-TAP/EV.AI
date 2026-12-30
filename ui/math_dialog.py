"""
ui/math_dialog.py
-----------------
EV Math Solver: type or paste a question (or read it from the screen or from a picture), pick how much explanation you
want, and get the solution step by step. The exact work is done by core/mathsolver.py (and checked by putting the answer
back in); anything else goes to the AI and is marked as such.
"""
from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication, QTextDocument
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QSpinBox, QTextBrowser, QTextEdit, QVBoxLayout)

from core import mathsolver as M

_QSS = """
QDialog { background: #070d16; }
QLabel { color: #cfe3f5; font-size: 13px; }
QLabel[role="title"] { font-size: 20px; font-weight: 700; color: #4DA3FF; letter-spacing: 2px; }
QLabel[role="sub"] { color: #8fb8c8; font-size: 12px; }
QTextEdit, QLineEdit, QTextBrowser, QSpinBox, QComboBox { background: #0b1626; color: #e6f1ff; border: 1px solid #1d4f86;
    border-radius: 6px; padding: 6px; font-size: 14px; }
QPushButton { background: #0f2238; color: #cfe3f5; border: 1px solid #1d4f86; border-radius: 6px; padding: 7px 12px; }
QPushButton:hover { background: #163457; border-color: #4DA3FF; }
QPushButton:disabled { color: #4d6580; border-color: #17304d; }
QPushButton[primary="true"] { background: #1456a8; border-color: #4DA3FF; color: white; font-weight: 700; }
"""


def _ai_ask(prompt: str, max_tokens: int = 1800) -> str:
    """One fresh question to EV's AI (nothing from the chat goes along)."""
    from core.brain import Brain
    b = Brain(router=None)
    b.max_tokens_override = max_tokens
    if not b.is_configured:
        raise M.MathError("The AI is not available right now. Check your internet connection.")
    return b.ask(prompt)


class MathDialog(QDialog):
    speak = Signal(str)
    _solved = Signal(object)
    _failed = Signal(str)
    _text_ready = Signal(str)
    _note = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("EV Math Solver")
        self.setStyleSheet(_QSS)
        self.resize(720, 760)
        self.sol: M.Solution | None = None
        self._busy = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(8)
        t = QLabel("EV MATH SOLVER")
        t.setProperty("role", "title")
        lay.addWidget(t)
        s = QLabel("Type or paste a question, or read it from your screen or a picture. For example:  3x + 7 = 22")
        s.setProperty("role", "sub")
        s.setWordWrap(True)
        lay.addWidget(s)

        self.question = QTextEdit()
        self.question.setPlaceholderText("Solve:  3x + 7 = 22")
        self.question.setFixedHeight(84)
        self.question.setAcceptRichText(False)
        lay.addWidget(self.question)

        row = QHBoxLayout()
        self.btn_screen = QPushButton("Read from screen")
        self.btn_screen.clicked.connect(self._from_screen)
        self.btn_image = QPushButton("Open a picture…")
        self.btn_image.clicked.connect(self._from_image)
        self.mode = QComboBox()
        for key, name in M.MODES:
            self.mode.addItem(name, key)
        self.mode.currentIndexChanged.connect(self._redraw)
        self.btn_solve = QPushButton("SOLVE")
        self.btn_solve.setProperty("primary", True)
        self.btn_solve.clicked.connect(self._solve)
        for w in (self.btn_screen, self.btn_image):
            row.addWidget(w)
        row.addStretch(1)
        row.addWidget(QLabel("Style:"))
        row.addWidget(self.mode)
        row.addWidget(self.btn_solve)
        lay.addLayout(row)

        self.out = QTextBrowser()
        self.out.setOpenExternalLinks(False)
        self.out.setHtml("<p style='color:#8fb8c8'>The solution appears here.</p>")
        lay.addWidget(self.out, 1)

        row2 = QHBoxLayout()
        self.btn_copy = QPushButton("Copy")
        self.btn_copy.clicked.connect(self._copy)
        self.btn_save = QPushButton("Save")
        self.btn_save.clicked.connect(self._save)
        self.btn_pdf = QPushButton("Export PDF")
        self.btn_pdf.clicked.connect(self._pdf)
        self.btn_read = QPushButton("Read aloud")
        self.btn_read.clicked.connect(self._read_aloud)
        for w in (self.btn_copy, self.btn_save, self.btn_pdf, self.btn_read):
            row2.addWidget(w)
        lay.addLayout(row2)

        row3 = QHBoxLayout()
        self.btn_other = QPushButton("Other methods")
        self.btn_other.clicked.connect(self._other_methods)
        self.btn_practice = QPushButton("Practice question")
        self.btn_practice.clicked.connect(self._practice)
        row3.addWidget(self.btn_other)
        row3.addWidget(self.btn_practice)
        row3.addStretch(1)
        row3.addWidget(QLabel("Explain step"))
        self.step_no = QSpinBox()
        self.step_no.setRange(1, 30)
        row3.addWidget(self.step_no)
        self.btn_explain = QPushButton("Explain")
        self.btn_explain.clicked.connect(self._explain_step)
        row3.addWidget(self.btn_explain)
        lay.addLayout(row3)

        row4 = QHBoxLayout()
        self.mine = QLineEdit()
        self.mine.setPlaceholderText("Check my answer: type your answer here, e.g.  x = 5")
        self.mine.returnPressed.connect(self._check_mine)
        self.btn_check = QPushButton("Check my answer")
        self.btn_check.clicked.connect(self._check_mine)
        row4.addWidget(self.mine, 1)
        row4.addWidget(self.btn_check)
        lay.addLayout(row4)

        self.status = QLabel("")
        self.status.setProperty("role", "sub")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

        self._solved.connect(self._on_solved)
        self._failed.connect(self._on_failed)
        self._text_ready.connect(self._on_text)
        self._note.connect(self.status.setText)
        self._set_after_solution(False)

    # ------------------------------------------------------------------ input
    def set_question(self, text: str) -> None:
        self.question.setPlainText(text.strip())

    def _from_screen(self) -> None:
        self.status.setText("Reading your screen…")
        self.btn_screen.setEnabled(False)
        self.hide()                                                 # so the solver itself is not in the picture

        def work():
            import time
            time.sleep(0.5)
            try:
                from tools import screen
                r = screen.read_screen("screen")
            except Exception as e:                                 # noqa: BLE001
                r = {"error": str(e)}
            self._text_ready.emit(r.get("text", "") if r.get("text") else
                                  "\x00" + (r.get("error") or r.get("message") or "I could not read any text."))
        threading.Thread(target=work, daemon=True).start()

    def _from_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open a picture of the question", "",
                                              "Pictures (*.png *.jpg *.jpeg *.bmp *.gif *.webp)")
        if not path:
            return
        self.status.setText("Reading the picture…")

        def work():
            try:
                from tools import screen
                data = Path(path).read_bytes()
                text = screen._ocr_pytesseract(data) or screen._ocr_windows_powershell(Path(path)) or \
                    screen._ocr_ai_vision(data)
            except Exception as e:                                 # noqa: BLE001
                text = None
                print(f"[EV AI] picture OCR: {e}")
            self._text_ready.emit(text or "\x00I could not read any text in that picture. Type the question instead.")
        threading.Thread(target=work, daemon=True).start()

    def _on_text(self, text: str) -> None:
        if text.startswith("\x01"):                                 # extra explanation: add it under the solution
            import html
            self.status.setText("")
            self.out.append("<p>" + html.escape(text[1:].strip()).replace("\n", "<br>") + "</p>")
            return
        self.show()
        self.raise_()
        self.activateWindow()
        self.btn_screen.setEnabled(True)
        if text.startswith("\x00"):
            self.status.setText(text[1:])
            return
        self.question.setPlainText(text.strip())
        self.status.setText("I read this from the image. Fix any mistakes in the box, then press SOLVE.")

    # ------------------------------------------------------------------ solving
    def _solve(self) -> None:
        q = self.question.toPlainText().strip()
        if not q:
            self.status.setText("Type a question first.")
            return
        if self._busy:
            return
        self._busy = True
        self.btn_solve.setEnabled(False)
        self.status.setText("Working it out…")
        mode = self.mode.currentData()

        def work():
            try:
                self._solved.emit(M.solve(q, ask_ai=_ai_ask, mode=mode))
            except M.MathError as e:
                self._failed.emit(str(e))
            except Exception as e:                                 # noqa: BLE001
                self._failed.emit(f"Something went wrong: {e}")
        threading.Thread(target=work, daemon=True).start()

    def _on_solved(self, sol) -> None:
        self._busy = False
        self.btn_solve.setEnabled(True)
        self.sol = sol
        self.step_no.setMaximum(max(1, sum(1 for s in sol.steps if s.kind != "answer")))
        self._redraw()
        self._set_after_solution(True)
        self.status.setText("Checked by the solver ✓" if sol.method == "solver" and sol.verified else
                            ("Worked out by the AI. Double-check the arithmetic." if sol.method == "ai" else ""))

    def _on_failed(self, msg: str) -> None:
        self._busy = False
        self.btn_solve.setEnabled(True)
        self.status.setText(msg)

    def _redraw(self) -> None:
        if self.sol is not None:
            self.out.setHtml(M.as_html(self.sol, self.mode.currentData()))

    def _set_after_solution(self, on: bool) -> None:
        for w in (self.btn_copy, self.btn_save, self.btn_pdf, self.btn_read, self.btn_other, self.btn_explain,
                  self.btn_check, self.mine, self.step_no):
            w.setEnabled(on)
        self.btn_practice.setEnabled(True)

    # ------------------------------------------------------------------ after the solution
    def _text(self) -> str:
        return M.as_text(self.sol, self.mode.currentData()) if self.sol else ""

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self._text())
        self.status.setText("Solution copied.")

    def _save(self) -> None:
        if not self.sol:
            return
        from core import userctx
        d = userctx.data_dir() / "math_solutions"
        d.mkdir(parents=True, exist_ok=True)
        import datetime
        f = d / f"solution_{datetime.datetime.now():%Y%m%d_%H%M%S}.txt"
        f.write_text(self._text(), encoding="utf-8")
        self.status.setText(f"Saved: {f}")

    def _pdf(self) -> None:
        if not self.sol:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export solution as PDF", "solution.pdf", "PDF (*.pdf)")
        if not path:
            return
        try:
            from PySide6.QtGui import QPageSize
            from PySide6.QtPrintSupport import QPrinter
            pr = QPrinter(QPrinter.HighResolution)
            pr.setOutputFormat(QPrinter.PdfFormat)
            pr.setOutputFileName(path)
            pr.setPageSize(QPageSize(QPageSize.A4))
            doc = QTextDocument()
            doc.setHtml(M.as_html(self.sol, self.mode.currentData()).replace("#8fb8c8", "#444").replace("#4DA3FF", "#1456a8")
                        .replace("#43D17A", "#0a7a38").replace("#bfe6ff", "#333"))
            doc.print_(pr)
            self.status.setText(f"PDF saved: {path}")
        except Exception as e:                                     # noqa: BLE001
            self.status.setText(f"Could not make the PDF: {e}")

    def _read_aloud(self) -> None:
        if self.sol:
            self.speak.emit(M.as_text(self.sol, "quick").replace("\n", ". ") + ". The answer is " + self.sol.answer)

    def _other_methods(self) -> None:
        if not self.sol:
            return
        alts = M.alternatives(self.sol)
        if alts:
            self.out.append("<p><b style='color:#4DA3FF'>Other ways to solve it</b></p>" + "".join(f"<p>• {a}</p>" for a in alts))
            return
        self.status.setText("Asking the AI for another method…")
        q = self.sol.question

        def work():
            try:
                r = _ai_ask("Show one different method to solve this maths question, in plain text, short numbered steps, "
                            "no markdown:\n" + q[:2000])
                self._text_ready.emit("\x01" + r)
            except Exception as e:                                 # noqa: BLE001
                self._note.emit(str(e))
        threading.Thread(target=work, daemon=True).start()

    def _practice(self) -> None:
        try:
            if self.sol is None or self.sol.method == "solver":
                self.question.setPlainText(M.practice_question(self.sol))
                self.status.setText("A new practice question is in the box. Solve it yourself, then use 'Check my answer'.")
                self.sol = None
                self.out.setHtml("<p style='color:#8fb8c8'>Try the practice question, then press SOLVE to see the working.</p>")
                self._set_after_solution(False)
                return
        except Exception as e:                                     # noqa: BLE001
            print(f"[EV AI] practice: {e}")
        topic, q = self.sol.topic, self.sol.question
        self.status.setText("Asking the AI for a practice question…")

        def work():
            try:
                r = _ai_ask(f"Write ONE new practice question, similar to this {topic} question but with different numbers. "
                            f"Reply with the question only.\n{q[:1500]}", 300)
                self._text_ready.emit(r.strip())
            except Exception as e:                                 # noqa: BLE001
                self._note.emit(str(e))
        threading.Thread(target=work, daemon=True).start()

    def _explain_step(self) -> None:
        if not self.sol:
            return
        steps = [s for s in self.sol.steps if s.kind != "answer"]
        i = self.step_no.value() - 1
        if not 0 <= i < len(steps):
            return
        st = steps[i]
        if self.sol.method == "solver":
            self.out.append(f"<p><b style='color:#4DA3FF'>About step {i + 1} — {st.title}</b></p><p>{st.why or 'This step simplifies the working.'}</p>")
            return
        self.status.setText("Asking the AI to explain that step…")
        prompt = (f"Explain this one step of a maths solution to a student in 2-3 plain sentences, no markdown.\n"
                  f"Question: {self.sol.question[:800]}\nStep: {st.title} — {st.math}")

        def work():
            try:
                self._text_ready.emit("\x01" + _ai_ask(prompt, 300))
            except Exception as e:                                 # noqa: BLE001
                self._note.emit(str(e))
        threading.Thread(target=work, daemon=True).start()

    def _check_mine(self) -> None:
        if not self.sol:
            return
        good, msg = M.check_answer(self.sol, self.mine.text())
        import html
        color = "#43D17A" if good else "#FF6B6B"
        self.out.append(f"<p style='color:{color};font-size:15px'><b>{html.escape(msg)}</b></p>")

    def keyPressEvent(self, e) -> None:  # noqa: N802
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and (e.modifiers() & Qt.ControlModifier):
            self._solve()
            return
        super().keyPressEvent(e)
