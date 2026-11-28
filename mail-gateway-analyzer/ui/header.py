"""Persistent page header with dataset context."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ui.icons import icon


class HeaderWidget(QFrame):
    settings_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Header")
        self.setFixedHeight(84)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(22, 10, 18, 10)
        text = QVBoxLayout()
        text.setSpacing(2)
        self.title = QLabel("Güvenlik Dashboard")
        self.title.setObjectName("PageTitle")
        self.crumb = QLabel("Mail Gateway Analyzer  /  Dashboard")
        self.crumb.setObjectName("Muted")
        text.addWidget(self.title)
        text.addWidget(self.crumb)
        layout.addLayout(text, 1)
        self.meta = QLabel("Veri kümesi yok")
        self.meta.setObjectName("Secondary")
        self.meta.setWordWrap(True)
        self.meta.setMaximumWidth(460)
        self.meta.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.meta)
        settings = QPushButton("Ayarlar")
        settings.setIcon(icon("settings", "#A5B4C7"))
        settings.clicked.connect(self.settings_requested.emit)
        layout.addWidget(settings)

    def set_page(self, title: str, crumb: str) -> None:
        self.title.setText(title)
        self.crumb.setText(crumb)

    def set_dataset(self, session: dict | None, period: str) -> None:
        if not session:
            self.meta.setText(f"Analiz tarihi: {period}\nSon içe aktarma: yok   ·   DDEI 5.1   ·   MTA   ·   Çevrimdışı")
            return
        start = (session.get("period_start") or "Veri mevcut değil")[:16]
        end = (session.get("period_end") or "Veri mevcut değil")[:16]
        self.meta.setText(
            f"{period}\n{start} — {end}  ·  DDEI 5.1  ·  MTA  ·  Çevrimdışı"
        )
