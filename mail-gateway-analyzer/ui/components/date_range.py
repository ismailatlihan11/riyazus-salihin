"""Preset and custom date range used by analysis pages."""

from __future__ import annotations

from datetime import datetime, timedelta

from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import QDateEdit, QHBoxLayout, QPushButton, QWidget


class DateRangePicker(QWidget):
    changed = Signal(dict)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self._buttons: dict[str, QPushButton] = {}
        for key, label in (
            ("all", "Tüm veriler"),
            ("today", "Bugün"),
            ("yesterday", "Dün"),
            ("7", "Son 7 gün"),
            ("30", "Son 30 gün"),
            ("custom", "Özel"),
        ):
            button = QPushButton(label)
            button.setCheckable(True)
            button.clicked.connect(lambda _checked, name=key: self._select(name))
            self._buttons[key] = button
            layout.addWidget(button)
        self.start = QDateEdit()
        self.end = QDateEdit()
        for editor in (self.start, self.end):
            editor.setCalendarPopup(True)
            editor.setDisplayFormat("yyyy-MM-dd")
            editor.setDate(QDate.currentDate())
            editor.dateChanged.connect(lambda _value: self._select("custom"))
        layout.addWidget(self.start)
        layout.addWidget(self.end)
        self._select("all")

    def filters(self) -> dict:
        active = next(key for key, button in self._buttons.items() if button.isChecked())
        today = datetime.now().date()
        if active == "all":
            return {}
        if active == "today":
            day = today
            return {"date_from": day.isoformat(), "date_to": day.isoformat()}
        if active == "yesterday":
            day = today - timedelta(days=1)
            return {"date_from": day.isoformat(), "date_to": day.isoformat()}
        if active in {"7", "30"}:
            days = int(active)
            return {"date_from": (today - timedelta(days=days - 1)).isoformat(), "date_to": today.isoformat()}
        return {
            "date_from": self.start.date().toString("yyyy-MM-dd"),
            "date_to": self.end.date().toString("yyyy-MM-dd"),
        }

    def _select(self, name: str) -> None:
        for key, button in self._buttons.items():
            button.setChecked(key == name)
        self.changed.emit(self.filters())
