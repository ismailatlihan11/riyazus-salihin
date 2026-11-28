"""Shared application services and UI signals."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from analysis.service import AnalyticsService
from core.database import Database
from core.settings import SettingsStore


class AppContext(QObject):
    data_changed = Signal()
    notice = Signal(str, str)
    navigate = Signal(str)
    open_message = Signal(int)
    open_user = Signal(str)

    def __init__(self, db: Database, settings: SettingsStore, service: AnalyticsService) -> None:
        super().__init__()
        self.db = db
        self.settings = settings
        self.service = service

    def info(self, message: str) -> None:
        self.notice.emit(message, "info")

    def success(self, message: str) -> None:
        self.notice.emit(message, "success")

    def warning(self, message: str) -> None:
        self.notice.emit(message, "warning")

    def error(self, message: str) -> None:
        self.notice.emit(message, "error")
