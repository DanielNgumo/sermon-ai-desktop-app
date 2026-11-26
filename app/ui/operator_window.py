"""
app.ui.operator_window — Main operator control window (PySide6 / Qt).
"""
from __future__ import annotations

import queue

from PySide6.QtCore import Qt, QThread, Signal, Slot
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QPushButton,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from app.decide.engine import Decision, Tier
from app.store.db import Database
from app.ui.projection_window import ProjectionWindow


class OperatorWindow(QMainWindow):
    def __init__(self, cfg: dict, db: Database, parent=None) -> None:
        super().__init__(parent)
        self._cfg = cfg
        self._db = db
        self._projection = ProjectionWindow(cfg=cfg)
        self._setup_ui()

    # ------------------------------------------------------------------
    def _setup_ui(self) -> None:
        self.setWindowTitle("Kikuyu Scripture — Operator")
        self.resize(900, 600)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # Transcript area
        self._transcript_label = QLabel("Transcript will appear here…")
        self._transcript_label.setWordWrap(True)
        layout.addWidget(QLabel("<b>Live transcript</b>"))
        layout.addWidget(self._transcript_label)

        # Candidate list
        layout.addWidget(QLabel("<b>Candidates</b>"))
        self._candidate_list = QListWidget()
        layout.addWidget(self._candidate_list)

        # Action buttons
        btn_row = QHBoxLayout()
        self._btn_show = QPushButton("✔ Show (Enter)")
        self._btn_reject = QPushButton("✘ Reject")
        self._btn_next = QPushButton("Next ›")
        btn_row.addWidget(self._btn_show)
        btn_row.addWidget(self._btn_reject)
        btn_row.addWidget(self._btn_next)
        layout.addLayout(btn_row)

        # Mode selector
        ctrl_row = QHBoxLayout()
        ctrl_row.addWidget(QLabel("Mode:"))
        self._mode_combo = QComboBox()
        self._mode_combo.addItems(["Assisted", "Auto"])
        ctrl_row.addWidget(self._mode_combo)
        ctrl_row.addStretch()
        layout.addLayout(ctrl_row)

        # Connections
        self._btn_show.clicked.connect(self._on_show)
        self._btn_reject.clicked.connect(self._on_reject)

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("Ready — microphone not started")

    # ------------------------------------------------------------------
    @Slot()
    def _on_show(self) -> None:
        items = self._candidate_list.selectedItems()
        if items:
            self._projection.show_verse(items[0].text())
            self._projection.show()

    @Slot()
    def _on_reject(self) -> None:
        self._candidate_list.clearSelection()

    # ------------------------------------------------------------------
    def display_decision(self, decision: Decision, transcript: str) -> None:
        """Called (via Qt signal) whenever the pipeline emits a new decision."""
        self._transcript_label.setText(transcript)
        self._candidate_list.clear()
        for c in decision.top_candidates:
            self._candidate_list.addItem(
                f"[{c.score:.0f}] {c.text}"
            )
        mode = self._mode_combo.currentText()
        if mode == "Auto" and decision.tier == Tier.HIGH and decision.top_candidates:
            self._projection.show_verse(decision.top_candidates[0].text)
            self._projection.show()

    def keyPressEvent(self, event) -> None:  # noqa: ANN001
        if event.key() == Qt.Key.Key_Return:
            self._on_show()
        elif event.key() == Qt.Key.Key_Escape:
            self._projection.hide()
        super().keyPressEvent(event)
