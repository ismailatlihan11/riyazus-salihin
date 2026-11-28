"""Delivery outcome pill. Confirmed delivery and unknown delivery differ."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from analysis.normalize import OUTCOME_LABELS, display_value
from ui.styles import STATUS_COLORS


class StatusBadge(QLabel):
    def __init__(self, outcome: str | None = None, label: str | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_outcome(outcome, label)

    def set_outcome(self, outcome: str | None, label: str | None = None) -> None:
        text = label or OUTCOME_LABELS.get(outcome or "", display_value(outcome))
        color = STATUS_COLORS.get(outcome or "", "#94A3B8")
        self.setText(text)
        self.setStyleSheet(
            "QLabel {"
            f"color: {color}; background: {color}22; border: 1px solid {color}66;"
            "border-radius: 9px; padding: 2px 8px; font-size: 12px;"
            "}"
        )
