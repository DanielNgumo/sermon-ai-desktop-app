"""
app.ui.operator_window — Main operator control window (PySide6 / Qt).
Receives Decision objects from the MatchWorker via Qt signals and
lets the operator approve or reject each verse candidate.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QColor, QGuiApplication, QPalette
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
from app.match.matcher import VerseCandidate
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
        self._book_names: dict[int, str] = {}
        try:
            if hasattr(self._db, "book_names"):
                self._book_names = self._db.book_names("kik")
        except Exception:
            self._book_names = {}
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

        # ── Audience Display & Mode Controls ───────────────────────────
        ctrl_row = QHBoxLayout()
        ctrl_row.addWidget(QLabel("Mode:"))
        self._mode_combo = QComboBox()
        self._mode_combo.addItems(["Assisted", "Auto"])
        mode = self._cfg.get("app", {}).get("mode", "assisted")
        self._mode_combo.setCurrentText(mode.capitalize())
        ctrl_row.addWidget(self._mode_combo)

        ctrl_row.addSpacing(16)
        ctrl_row.addWidget(QLabel("Audience Output:"))
        self._screen_combo = QComboBox()
        self._populate_screens()
        self._screen_combo.currentIndexChanged.connect(self._on_screen_changed)
        ctrl_row.addWidget(self._screen_combo)

        ctrl_row.addSpacing(16)
        self._proj_status_badge = QLabel("PROJECTION: BLANK")
        self._proj_status_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._proj_status_badge.setStyleSheet(
            "background:#313244; color:#a6adc8; border-radius:4px; padding:3px 8px; font-weight:bold;"
        )
        ctrl_row.addWidget(self._proj_status_badge)

        ctrl_row.addStretch()

        self._btn_about = QPushButton("About / License")
        self._btn_about.clicked.connect(self._on_about)
        ctrl_row.addWidget(self._btn_about)
        root.addLayout(ctrl_row)

        # Connections
        self._btn_show.clicked.connect(self._on_show)
        self._btn_reject.clicked.connect(self._on_reject)
        self._btn_hide.clicked.connect(self._on_hide_projection)
        self._candidate_list.itemDoubleClicked.connect(lambda _: self._on_show())

        # Auto-update display list when external monitor/TV is plugged or unplugged
        qapp_inst = QGuiApplication.instance()
        if qapp_inst:
            qapp_inst.screenAdded.connect(lambda _: self._populate_screens())
            qapp_inst.screenRemoved.connect(lambda _: self._populate_screens())

        sb = QStatusBar()
        self.setStatusBar(sb)
        sb.showMessage("Pipeline starting…")

    # ------------------------------------------------------------------
    def _populate_screens(self) -> None:
        screens = QGuiApplication.screens()
        cur_idx = self._screen_combo.currentIndex() if hasattr(self, "_screen_combo") and self._screen_combo.count() > 0 else -1
        self._screen_combo.blockSignals(True)
        self._screen_combo.clear()

        for i, s in enumerate(screens):
            geom = s.geometry()
            is_prim = (s == QGuiApplication.primaryScreen())
            role = "Primary (Operator)" if is_prim else "Extended (Projector/TV)"
            self._screen_combo.addItem(f"Display {i+1}: {s.name()} ({geom.width()}x{geom.height()}) — {role}")

        # Default to screen 1 (extended TV / projector) if available
        default_idx = 1 if len(screens) > 1 else 0
        target_idx = default_idx if cur_idx < 0 or cur_idx >= len(screens) else cur_idx
        self._screen_combo.setCurrentIndex(target_idx)
        self._projection.set_target_screen(target_idx)
        self._screen_combo.blockSignals(False)

    def _on_screen_changed(self, index: int) -> None:
        self._projection.set_target_screen(index)
        if self._projection.is_live:
            self._projection.project_to_target_screen()

    def _project_candidate(self, cand: VerseCandidate) -> None:
        book_name = self._book_names.get(cand.book_id, f"Book {cand.book_id}")
        ref_str = f"{book_name} {cand.chapter}:{cand.verse}"
        self._projection.show_verse(cand.text, reference=ref_str)
        self._projection.project_to_target_screen()
        self._update_projection_badge(is_live=True, ref=ref_str)

    def _update_projection_badge(self, is_live: bool, ref: str = "") -> None:
        if is_live:
            self._proj_status_badge.setText(f"● LIVE ON DISPLAY: {ref.upper()}")
            self._proj_status_badge.setStyleSheet(
                "background:#a6e3a1; color:#1e1e2e; border-radius:4px; padding:3px 8px; font-weight:bold;"
            )
            self.statusBar().showMessage(f"Projecting {ref} to audience display")
        else:
            self._proj_status_badge.setText("PROJECTION: BLANK")
            self._proj_status_badge.setStyleSheet(
                "background:#313244; color:#a6adc8; border-radius:4px; padding:3px 8px; font-weight:bold;"
            )
            self.statusBar().showMessage("Audience projection screen blanked")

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
            book_name = self._book_names.get(c.book_id, f"Book {c.book_id}")
            ref = f"{book_name} {c.chapter}:{c.verse}"
            item = QListWidgetItem(f"[{c.score:.0f}]  {ref}  —  {c.text[:80]}")
            self._candidate_list.addItem(item)

        # Auto mode: automatically project matching verses immediately to the audience screen
        if (
            self._mode_combo.currentText() == "Auto"
            and decision.tier in (Tier.HIGH, Tier.MEDIUM)
            and decision.top_candidates
        ):
            self._project_candidate(decision.top_candidates[0])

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
                cand = self._current_decision.top_candidates[row]
                self._project_candidate(cand)

    @Slot()
    def _on_reject(self) -> None:
        self._candidate_list.clearSelection()
        self._projection.hide()
        self._update_projection_badge(is_live=False)

    @Slot()
    def _on_hide_projection(self) -> None:
        self._projection.hide()
        self._update_projection_badge(is_live=False)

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
            self._on_hide_projection()
        elif event.key() == Qt.Key.Key_Delete:
            self._on_reject()
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:  # noqa: ANN001
        self._projection.close()
        super().closeEvent(event)
