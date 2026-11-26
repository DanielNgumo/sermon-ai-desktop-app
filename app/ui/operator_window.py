"""
app.ui.operator_window — Main operator control window (PySide6 / Qt).
Receives Decision objects from the MatchWorker via Qt signals and
lets the operator approve or reject each verse candidate.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from app.decide.engine import Decision, Tier
from app.store.db import Database
from app.ui.projection_window import ProjectionWindow

if TYPE_CHECKING:
    from app.pipeline.worker import ASRWorker, MatchWorker


class OperatorWindow(QMainWindow):
    def __init__(
        self,
        cfg: dict,
        db: Database,
        asr_worker: Optional["ASRWorker"] = None,
        match_worker: Optional["MatchWorker"] = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._cfg = cfg
        self._db = db
        self._asr_worker = asr_worker
        self._match_worker = match_worker
        self._projection = ProjectionWindow(cfg=cfg)
        self._current_decision: Optional[Decision] = None
        self._setup_ui()

    # ------------------------------------------------------------------
    def _setup_ui(self) -> None:
        self.setWindowTitle("Kikuyu Scripture — Operator")
        self.resize(960, 640)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(8)

        # ── Transcript display ─────────────────────────────────────────
        root.addWidget(QLabel("<b>Live transcript</b>"))
        self._transcript_label = QLabel("Waiting for speech…")
        self._transcript_label.setWordWrap(True)
        self._transcript_label.setStyleSheet(
            "background:#1e1e2e; color:#cdd6f4; padding:6px; border-radius:4px;"
        )
        root.addWidget(self._transcript_label)

        # ── Tier badge ────────────────────────────────────────────────
        badge_row = QHBoxLayout()
        self._tier_badge = QLabel("—")
        self._tier_badge.setFixedWidth(90)
        self._tier_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._tier_badge.setStyleSheet("border-radius:4px; padding:3px; font-weight:bold;")
        badge_row.addWidget(QLabel("Confidence:"))
        badge_row.addWidget(self._tier_badge)
        badge_row.addStretch()
        root.addLayout(badge_row)

        # ── Candidate list ────────────────────────────────────────────
        root.addWidget(QLabel("<b>Candidates</b>"))
        self._candidate_list = QListWidget()
        self._candidate_list.setAlternatingRowColors(True)
        root.addWidget(self._candidate_list, stretch=1)

        # ── Action buttons ─────────────────────────────────────────────
        btn_row = QHBoxLayout()
        self._btn_show   = QPushButton("✔  Show  (Enter)")
        self._btn_reject = QPushButton("✘  Reject  (Del)")
        self._btn_hide   = QPushButton("Hide screen  (Esc)")
        btn_row.addWidget(self._btn_show)
        btn_row.addWidget(self._btn_reject)
        btn_row.addWidget(self._btn_hide)
        root.addLayout(btn_row)

        # ── Mode / mic controls ────────────────────────────────────────
        ctrl_row = QHBoxLayout()
        ctrl_row.addWidget(QLabel("Mode:"))
        self._mode_combo = QComboBox()
        self._mode_combo.addItems(["Assisted", "Auto"])
        mode = self._cfg.get("app", {}).get("mode", "assisted")
        self._mode_combo.setCurrentText(mode.capitalize())
        ctrl_row.addWidget(self._mode_combo)
        ctrl_row.addStretch()

        self._btn_about = QPushButton("About / License")
        self._btn_about.clicked.connect(self._on_about)
        ctrl_row.addWidget(self._btn_about)
        root.addLayout(ctrl_row)

        # Connections
        self._btn_show.clicked.connect(self._on_show)
        self._btn_reject.clicked.connect(self._on_reject)
        self._btn_hide.clicked.connect(self._projection.hide)

        sb = QStatusBar()
        self.setStatusBar(sb)
        sb.showMessage("Pipeline starting…")

    # ------------------------------------------------------------------
    @Slot(object, str)
    def display_decision(self, decision: Decision, transcript: str) -> None:
        """Called (via Qt queued connection) from MatchWorker."""
        self._current_decision = decision
        self._transcript_label.setText(transcript)
        self._candidate_list.clear()

        # Tier badge colour
        colours = {
            Tier.HIGH:   ("#a6e3a1", "#1e1e2e"),
            Tier.MEDIUM: ("#f9e2af", "#1e1e2e"),
            Tier.LOW:    ("#f38ba8", "#1e1e2e"),
        }
        bg, fg = colours[decision.tier]
        self._tier_badge.setText(decision.tier.value)
        self._tier_badge.setStyleSheet(
            f"background:{bg}; color:{fg}; border-radius:4px; padding:3px; font-weight:bold;"
        )

        for c in decision.top_candidates:
            ref = f"{c.book_id}:{c.chapter}:{c.verse}"
            item = QListWidgetItem(f"[{c.score:.0f}]  {ref}  {c.text[:80]}")
            self._candidate_list.addItem(item)

        # Auto mode: project HIGH-tier immediately
        if (
            self._mode_combo.currentText() == "Auto"
            and decision.tier == Tier.HIGH
            and decision.top_candidates
        ):
            self._projection.show_verse(decision.top_candidates[0].text)
            self._projection.show()

        self.statusBar().showMessage(
            f"Tier: {decision.tier.value}  |  Candidates: {len(decision.top_candidates)}"
        )

    @Slot(str, float)
    def on_transcript(self, text: str, confidence: float) -> None:
        """Called immediately when ASR transcribes speech."""
        self._transcript_label.setText(text)
        self.statusBar().showMessage(f"🎙 Live: \"{text[:60]}\"")

    @Slot(str)
    def on_pipeline_error(self, msg: str) -> None:
        self.statusBar().showMessage(f"⚠ {msg}")
        # Show mic dialog for microphone-specific errors
        if "Microphone unavailable" in msg or "microphone" in msg.lower():
            self._show_mic_error_dialog(msg)

    @Slot(str)
    def on_status_update(self, msg: str) -> None:
        """Display informational pipeline status updates in the status bar."""
        self.statusBar().showMessage(msg)

    def _show_mic_error_dialog(self, detail: str) -> None:
        from PySide6.QtWidgets import QMessageBox
        box = QMessageBox(self)
        box.setWindowTitle("Microphone Unavailable")
        box.setIcon(QMessageBox.Icon.Warning)
        box.setText(
            "<b>The microphone could not be opened.</b><br><br>"
            "Windows has blocked access to the microphone for Python.<br><br>"
            "<b>To fix:</b>"
            "<ol>"
            "<li>Open <b>Windows Settings</b></li>"
            "<li>Go to <b>Privacy &amp; security → Microphone</b></li>"
            "<li>Enable <b>\"Let apps access your microphone\"</b></li>"
            "<li>Scroll down and ensure <b>Python</b> is allowed</li>"
            "<li>Restart this application</li>"
            "</ol>"
            "<hr>"
            "<b>Alternatively</b>, run with a recorded audio file:<br>"
            "<code>python -m app.main --audio path/to/sermon.wav</code>"
        )
        box.setDetailedText(detail)
        box.exec()

    # ------------------------------------------------------------------
    @Slot()
    def _on_show(self) -> None:
        items = self._candidate_list.selectedItems()
        if not items and self._candidate_list.count() > 0:
            self._candidate_list.setCurrentRow(0)
            items = self._candidate_list.selectedItems()
        if items and self._current_decision:
            # Map list position → candidate
            row = self._candidate_list.currentRow()
            if row < len(self._current_decision.top_candidates):
                verse_text = self._current_decision.top_candidates[row].text
                self._projection.show_verse(verse_text)
                self._projection.show()

    @Slot()
    def _on_reject(self) -> None:
        self._candidate_list.clearSelection()
        self._projection.hide()

    @Slot()
    def _on_about(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.about(
            self,
            "About — Kikuyu Sermon Scripture Detection",
            "<h3>Kikuyu Sermon Scripture Detection System</h3>"
            "<p><b>Version:</b> 1.0 (Desktop Edition)</p>"
            "<p>A real-time scripture detection and projection system for Kikuyu church sermons.</p>"
            "<hr/>"
            "<p><b>Biblica License &amp; Attribution:</b><br/>"
            "The Kikuyu text is the <i>Biblica Open Kikuyu Holy Word of God</i>, "
            "copyright &copy; 2013 Biblica, Inc., released under "
            "<b>Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)</b>.<br/>"
            "Source: ebible.org</p>",
        )

    # ------------------------------------------------------------------
    def keyPressEvent(self, event) -> None:  # noqa: ANN001
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._on_show()
        elif event.key() == Qt.Key.Key_Escape:
            self._projection.hide()
        elif event.key() == Qt.Key.Key_Delete:
            self._on_reject()
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:  # noqa: ANN001
        self._projection.close()
        super().closeEvent(event)
