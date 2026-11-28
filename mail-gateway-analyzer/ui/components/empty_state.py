"""Shown when the active dataset has no rows."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget


class EmptyState(QWidget):
    action = Signal()

    def __init__(self, message: str = "Henüz analiz edilmiş log bulunmuyor.", button: str = "Log Dosyası Yükle", parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(12)
        title = QLabel(message)
        title.setObjectName("SectionTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setWordWrap(True)
        note = QLabel("DDEI 5.1 MTA dışa aktarımlarını içe aktarın. İstatistikler yalnızca içe aktarılan kayıtlardan hesaplanır.")
        note.setObjectName("Muted")
        note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        note.setWordWrap(True)
        self.button = QPushButton(button)
        self.button.setObjectName("Primary")
        self.button.clicked.connect(self.action.emit)
        layout.addWidget(title)
        layout.addWidget(note)
        layout.addWidget(self.button, alignment=Qt.AlignmentFlag.AlignCenter)
