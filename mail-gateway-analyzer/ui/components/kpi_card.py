"""Compact metric card used on dashboards."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from ui.icons import icon


class KPICard(QFrame):
    def __init__(self, title: str, icon_name: str = "mail", parent=None, *, compact: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setProperty("tone", "default")
        self.setMinimumHeight(78 if compact else 132)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)
        top = QHBoxLayout()
        self._icon = QLabel()
        self._icon.setPixmap(icon(icon_name, "#52A7F8").pixmap(18, 18))
        self._title = QLabel(title)
        self._title.setObjectName("Secondary")
        self._title.setWordWrap(True)
        top.addWidget(self._icon)
        top.addWidget(self._title, 1)
        self._value = QLabel("0")
        self._value.setObjectName("KpiValue")
        if compact:
            self._value.setStyleSheet("font-size: 22px; font-weight: 600;")
        self._delta = QLabel("")
        self._delta.setObjectName("Caption")
        self._caption = QLabel("")
        self._caption.setObjectName("Caption")
        self._caption.setWordWrap(True)
        layout.addLayout(top)
        layout.addWidget(self._value)
        layout.addWidget(self._delta)
        layout.addWidget(self._caption)
        layout.addStretch(1)

    def set_metric(self, value, caption: str = "", delta: str | None = None, tone: str = "default") -> None:
        self._value.setText(str(value))
        self._caption.setText(caption)
        self._delta.setText(delta or "")
        self.setProperty("tone", tone)
        self.style().unpolish(self)
        self.style().polish(self)

    def set_icon_color(self, color: str, name: str) -> None:
        self._icon.setPixmap(icon(name, color).pixmap(18, 18))
        self._icon.setAlignment(Qt.AlignmentFlag.AlignVCenter)
