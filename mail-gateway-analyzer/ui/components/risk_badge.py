"""Risk pill with both color and a text label."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from analysis.normalize import display_value
from ui.styles import RISK_COLORS


class RiskBadge(QLabel):
    def __init__(self, level: str | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_level(level)

    def set_level(self, level: str | None) -> None:
        text = display_value(level) if level else "Veri mevcut değil"
        color = RISK_COLORS.get(text, RISK_COLORS.get(level or "", "#94A3B8"))
        self.setText(text)
        self.setStyleSheet(
            "QLabel {"
            f"color: {color}; background: {color}22; border: 1px solid {color}66;"
            "border-radius: 9px; padding: 2px 8px; font-size: 12px; font-weight: 600;"
            "}"
        )
