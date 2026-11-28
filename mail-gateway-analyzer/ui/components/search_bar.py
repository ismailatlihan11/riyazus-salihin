"""Search field that emits the current query."""

from __future__ import annotations

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QWidget

from ui.icons import icon


class SearchBar(QWidget):
    changed = Signal(str)

    def __init__(self, placeholder: str = "Ara", parent=None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.field = QLineEdit()
        self.field.setPlaceholderText(placeholder)
        self.field.addAction(icon("search", "#71839B"), QLineEdit.ActionPosition.LeadingPosition)
        self.field.setClearButtonEnabled(True)
        self.field.returnPressed.connect(self._emit)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._emit)
        self.field.textChanged.connect(lambda _text: self._timer.start())
        layout.addWidget(self.field)

    def text(self) -> str:
        return self.field.text().strip()

    def _emit(self) -> None:
        self.changed.emit(self.text())
