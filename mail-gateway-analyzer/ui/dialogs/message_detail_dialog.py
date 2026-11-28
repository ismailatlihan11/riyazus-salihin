"""Investigation window opened from any message table."""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QVBoxLayout

from analysis.service import AnalyticsService
from ui.components.message_detail import MessageDetailWidget


class MessageDetailDialog(QDialog):
    def __init__(self, service: AnalyticsService, row_id: int, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("İleti incelemesi")
        self.resize(980, 720)
        self.setMinimumSize(760, 560)
        layout = QVBoxLayout(self)
        self.detail = MessageDetailWidget()
        layout.addWidget(self.detail)
        row = service.message_detail(row_id)
        if row:
            self.detail.set_message(row)
        else:
            self.setWindowTitle("Kayıt bulunamadı")
