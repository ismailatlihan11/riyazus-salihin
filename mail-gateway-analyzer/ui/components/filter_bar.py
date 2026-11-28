"""Horizontal container for filters sitting above a table."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout


class FilterBar(QFrame):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(10, 8, 10, 8)
        self.layout.setSpacing(8)

    def add(self, widget) -> None:
        self.layout.addWidget(widget)

    def add_stretch(self) -> None:
        self.layout.addStretch(1)
