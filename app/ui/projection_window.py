"""
app.ui.projection_window — Audience verse display for projector or extended TV output.
Shows only the formatted scripture reference and text, cleanly isolated from operator controls.
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QGuiApplication, QKeyEvent
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class ProjectionWindow(QWidget):
    """
    Audience verse display intended for the extended monitor, TV, or projector.
    Displays the scripture citation header and verse text with church-grade typography.
    """

    def __init__(self, cfg: dict, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._cfg = cfg
        self._target_screen_index = 1  # Default to secondary extended display
        self._is_live = False
        self._current_ref = ""
        self._current_text = ""
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self._setup_ui()

    def _setup_ui(self) -> None:
        ui_cfg = self._cfg.get("ui", {})
        bg = ui_cfg.get("projection_bg", "#000000")
        fg = ui_cfg.get("projection_fg", "#FFFFFF")
        font_size = ui_cfg.get("font_size_verse", 36)
        font_family = ui_cfg.get("font_family", "Arial")

        self.setWindowTitle("Audience Display — Kikuyu Scripture")
        self.setStyleSheet(f"background-color: {bg}; color: {fg};")

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setContentsMargins(80, 50, 80, 50)
        layout.setSpacing(20)

        # Reference Header (e.g. JOHANA 3:16)
        self._ref_label = QLabel("")
        self._ref_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ref_font = QFont(font_family, int(font_size * 0.8))
        ref_font.setBold(True)
        self._ref_label.setFont(ref_font)
        self._ref_label.setStyleSheet("color: #f9e2af; font-weight: bold; margin-bottom: 10px;")
        layout.addWidget(self._ref_label)

        # Verse body text
        self._verse_label = QLabel("")
        self._verse_label.setWordWrap(True)
        self._verse_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        verse_font = QFont(font_family, font_size)
        self._verse_label.setFont(verse_font)
        self._verse_label.setStyleSheet(f"color: {fg};")
        layout.addWidget(self._verse_label)

    def show_verse(self, text: str, reference: str = "") -> None:
        """Update verse content. Backward compatible with 1-arg calls."""
        self._current_ref = reference
        self._current_text = text
        if reference:
            self._ref_label.setText(reference.upper())
            self._ref_label.show()
        else:
            self._ref_label.clear()
            self._ref_label.hide()
        self._verse_label.setText(text)
        self._is_live = True

    def set_target_screen(self, screen_index: int) -> None:
        self._target_screen_index = screen_index

    def project_to_target_screen(self, screen_index: Optional[int] = None) -> None:
        """Position on target monitor and make visible."""
        idx = screen_index if screen_index is not None else self._target_screen_index
        screens = QGuiApplication.screens()

        if len(screens) > 1 and 0 < idx < len(screens):
            # Target extended display (TV / Projector) in full screen
            target_screen = screens[idx]
            self.setScreen(target_screen)
            geom = target_screen.geometry()
            self.move(geom.left(), geom.top())
            self.resize(geom.width(), geom.height())
            self.showFullScreen()
            self.raise_()
        else:
            # Single-screen / primary screen fallback (e.g. laptop preview)
            if self.isFullScreen():
                self.showNormal()
            if screens:
                self.setScreen(screens[0])
            self.resize(800, 500)
            self.show()
            self.raise_()

    def clear(self) -> None:
        self._ref_label.clear()
        self._verse_label.clear()
        self._is_live = False

    def hide(self) -> None:
        self._is_live = False
        super().hide()

    @property
    def is_live(self) -> bool:
        return self._is_live and self.isVisible()

    @property
    def current_reference(self) -> str:
        return self._current_ref

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: ANN001
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
        super().keyPressEvent(event)

