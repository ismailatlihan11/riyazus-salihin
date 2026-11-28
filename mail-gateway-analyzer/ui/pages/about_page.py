"""Product information. The application does not call external services."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

from core.paths import APP_VERSION
from ui.pages.base import Page


class AboutPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        frame = QFrame()
        frame.setObjectName("Panel")
        layout = QVBoxLayout(frame)
        title = QLabel("Mail Gateway Analyzer")
        title.setObjectName("PageTitle")
        body = QLabel(
            f"Sürüm {APP_VERSION}\n"
            "Made by Ismail\n\n"
            "Trend Micro Deep Discovery Email Inspector 5.1\n"
            "Dağıtım modu: MTA\n\n"
            "Bu uygulama Windows masaüstünde çevrimdışı çalışır. "
            "Loglar yalnızca bu bilgisayardaki SQLite veritabanına yazılır. "
            "Bulut analitiği, uzak API ve çevrimiçi yazı tipi kullanılmaz.\n\n"
            "İstatistikler içe aktarılan DDEI kayıtlarından hesaplanır. "
            "Eksik alanlar sıfır yerine \"Veri mevcut değil\" olarak gösterilir."
        )
        body.setWordWrap(True)
        body.setObjectName("Secondary")
        layout.addWidget(title)
        layout.addWidget(body)
        self.body.addWidget(frame)
        self.body.addStretch(1)
