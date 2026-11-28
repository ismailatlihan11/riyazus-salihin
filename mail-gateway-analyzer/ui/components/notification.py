"""Transient status banner. Success is shown only after the caller confirms it."""

from __future__ import annotations

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel

from ui.styles import COLORS


class NotificationWidget(QFrame):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setVisible(False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        self.label = QLabel()
        self.label.setWordWrap(True)
        layout.addWidget(self.label)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, message: str, level: str = "info") -> None:
        colors = {
            "info": COLORS["accent"],
            "success": COLORS["success"],
            "warning": COLORS["medium"],
            "error": COLORS["critical"],
        }
        color = colors.get(level, COLORS["accent"])
        self.setStyleSheet(
            "QFrame {"
            f"background: #172337; border: 1px solid {color}; border-left: 4px solid {color};"
            "border-radius: 8px;"
            "}"
        )
        prefix = {"info": "Bilgi", "success": "Tamam", "warning": "Uyarı", "error": "Hata"}.get(level, "Bilgi")
        self.label.setText(f"{prefix}: {message}")
        self.setVisible(True)
        self.raise_()
        self._timer.start(6000)

    def reposition(self) -> None:
        if not self.parent():
            return
        parent = self.parent()
        width = min(520, parent.width() - 48)
        self.setGeometry(parent.width() - width - 24, parent.height() - 72, width, 52)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
