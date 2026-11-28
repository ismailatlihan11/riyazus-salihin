"""Log import screen hosting the wizard."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel

from ui.dialogs.import_wizard import ImportWizard
from ui.pages.base import Page


class ImportPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        title = QLabel("Log içe aktarma")
        title.setObjectName("SectionTitle")
        note = QLabel("Message tracking, detected messages ve quarantine dosyaları aynı oturumda ilişkilendirilir. Büyük dosyalar arayüzü kilitlemez.")
        note.setObjectName("Secondary")
        note.setWordWrap(True)
        self.wizard = ImportWizard(ctx)
        self.body.addWidget(title)
        self.body.addWidget(note)
        self.body.addWidget(self.wizard, 1)
