"""Footer pager for SQL-backed tables."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget


class PaginationWidget(QWidget):
    page_changed = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.prev = QPushButton("Önceki")
        self.next = QPushButton("Sonraki")
        self.label = QLabel("0 kayıt")
        self.label.setObjectName("Secondary")
        self.prev.clicked.connect(self._prev)
        self.next.clicked.connect(self._next)
        layout.addWidget(self.label, 1)
        layout.addWidget(self.prev)
        layout.addWidget(self.next)
        self._page = 1
        self._pages = 1

    def set_state(self, total: int, page: int, page_size: int) -> None:
        self._page = max(1, page)
        self._pages = max(1, (total + page_size - 1) // page_size) if total else 1
        start = 0 if total == 0 else (self._page - 1) * page_size + 1
        end = min(total, self._page * page_size)
        self.label.setText(f"{start}–{end} / {total} kayıt · sayfa {self._page}/{self._pages}")
        self.prev.setEnabled(self._page > 1)
        self.next.setEnabled(self._page < self._pages)

    def _prev(self) -> None:
        if self._page > 1:
            self.page_changed.emit(self._page - 1)

    def _next(self) -> None:
        if self._page < self._pages:
            self.page_changed.emit(self._page + 1)
