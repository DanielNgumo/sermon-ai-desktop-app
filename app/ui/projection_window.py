"""
app.ui.projection_window — Full-screen verse display for the projector output.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class ProjectionWindow(QWidget):
    def __init__(self, cfg: dict, parent=None) -> None:
        super().__init__(parent)
        ui_cfg = cfg.get("ui", {})
        self._setup_ui(ui_cfg)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)

    def _setup_ui(self, ui_cfg: dict) -> None:
        bg = ui_cfg.get("projection_bg", "#000000")
        fg = ui_cfg.get("projection_fg", "#FFFFFF")
        font_size = ui_cfg.get("font_size_verse", 36)
        font_family = ui_cfg.get("font_family", "Arial")

        self.setStyleSheet(f"background-color: {bg}; color: {fg};")
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._verse_label = QLabel("")
        self._verse_label.setWordWrap(True)
        self._verse_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = QFont(font_family, font_size)
        self._verse_label.setFont(font)
        self._verse_label.setStyleSheet(f"color: {fg};")
        layout.addWidget(self._verse_label)

    def show_verse(self, text: str) -> None:
        self._verse_label.setText(text)

    def clear(self) -> None:
        self._verse_label.clear()
